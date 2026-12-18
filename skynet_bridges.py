"""Modular live device and vision bridges for OPO Skynet (v1.1.0).

Pure-Python stdlib-first adapters for:
- Android / Termux (adb, termux-open, termux-open-url, termux-speech-to-text,
  termux-tts-speak, scrcpy detection)
- Linux Desktop (xdotool, scrot / import / grim, xdg-open)
- macOS Desktop (osascript System Events, screencapture, open -a)
- Windows Desktop (PowerShell app launcher & screen-capture wrapper)

Every live execution path is strictly gated behind workspace trust
(`/permissions trust`) AND explicit confirmation, with automatic dry-run
fallback whenever native OS binaries are absent or unapproved.
"""

from __future__ import annotations

import platform as _platform
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


WhichFn = Callable[[str], Optional[str]]
RunnerFn = Callable[..., subprocess.CompletedProcess]


def _default_which(name: str) -> Optional[str]:
    return shutil.which(name)


def _default_runner(cmd: List[str], **kwargs: Any) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=15, **kwargs)


def _detect_platform() -> str:
    sys_name = _platform.system().lower()
    if "darwin" in sys_name:
        return "macos"
    if "windows" in sys_name:
        return "windows"
    if shutil.which("termux-info") or shutil.which("termux-open-url"):
        return "android_termux"
    return "linux"


@dataclass
class BridgeProbeResult:
    platform: str
    available_binaries: Dict[str, bool] = field(default_factory=dict)
    live_ready: bool = False
    screen_capture_tool: Optional[str] = None
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "platform": self.platform,
            "available_binaries": dict(self.available_binaries),
            "live_ready": self.live_ready,
            "screen_capture_tool": self.screen_capture_tool,
            "notes": self.notes,
        }


class BaseDeviceBridge:
    platform_name = "generic"

    def __init__(
        self,
        which_fn: WhichFn = _default_which,
        runner_fn: RunnerFn = _default_runner,
    ) -> None:
        self._which = which_fn
        self._runner = runner_fn

    def probe(self) -> BridgeProbeResult:
        raise NotImplementedError

    def build_command(self, action: str, params: Dict[str, Any]) -> List[str]:
        raise NotImplementedError

    def execute(
        self,
        action: str,
        params: Optional[Dict[str, Any]] = None,
        *,
        trusted: bool = False,
        confirmed: bool = False,
        dry_run: bool = True,
    ) -> Dict[str, Any]:
        params = params or {}
        try:
            cmd = self.build_command(action, params)
        except ValueError as exc:
            return {
                "ok": False,
                "platform": self.platform_name,
                "action": action,
                "error": str(exc),
                "mode": "rejected",
                "executed": False,
            }

        probe_info = self.probe()
        bin_present = bool(cmd and self._which(cmd[0]))

        # Strict safety gate: live execution requires trust, confirmation, dry_run=False, and installed binary
        if dry_run or not trusted or not confirmed or not bin_present:
            reason = "dry_run_requested"
            if not dry_run:
                if not trusted:
                    reason = "blocked_untrusted_workspace"
                elif not confirmed:
                    reason = "blocked_confirmation_required"
                elif not bin_present:
                    reason = f"fallback_binary_missing:{cmd[0] if cmd else 'none'}"
            return {
                "ok": dry_run or reason.startswith("fallback_"),
                "platform": self.platform_name,
                "action": action,
                "command": cmd,
                "command_preview": cmd,
                "mode": "dry_run",
                "executed": False,
                "reason": reason,
                "live_ready": probe_info.live_ready,
            }

        try:
            proc = self._runner(cmd)
            ok = proc.returncode == 0
            return {
                "ok": ok,
                "platform": self.platform_name,
                "action": action,
                "command": cmd,
                "mode": "live",
                "executed": True,
                "returncode": proc.returncode,
                "stdout": (proc.stdout or "").strip(),
                "stderr": (proc.stderr or "").strip(),
            }
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            return {
                "ok": False,
                "platform": self.platform_name,
                "action": action,
                "command": cmd,
                "mode": "live",
                "executed": False,
                "error": str(exc),
            }


class AndroidTermuxBridge(BaseDeviceBridge):
    platform_name = "android_termux"

    def probe(self) -> BridgeProbeResult:
        bins = {
            name: bool(self._which(name))
            for name in (
                "adb",
                "scrcpy",
                "termux-open",
                "termux-open-url",
                "termux-speech-to-text",
                "termux-tts-speak",
            )
        }
        cap = "adb" if bins["adb"] else None
        live_ready = bins["adb"] or bins["termux-open"] or bins["termux-open-url"]
        return BridgeProbeResult(
            platform=self.platform_name,
            available_binaries=bins,
            live_ready=live_ready,
            screen_capture_tool=cap,
            notes="Uses adb for tap/swipe/screencap/am start and Termux-API for open/voice.",
        )

    def build_command(self, action: str, params: Dict[str, Any]) -> List[str]:
        if action == "tap":
            return ["adb", "shell", "input", "tap", str(int(params.get("x", 0))), str(int(params.get("y", 0)))]
        if action == "swipe":
            return [
                "adb",
                "shell",
                "input",
                "swipe",
                str(int(params.get("x1", 0))),
                str(int(params.get("y1", 0))),
                str(int(params.get("x2", 100))),
                str(int(params.get("y2", 100))),
                str(int(params.get("duration_ms", 250))),
            ]
        if action == "text":
            safe = str(params.get("text", "")).replace(" ", "%s")
            return ["adb", "shell", "input", "text", safe]
        if action == "keyevent":
            return ["adb", "shell", "input", "keyevent", str(params.get("key", "KEYCODE_HOME"))]
        if action == "screencap":
            out_path = str(params.get("output_path", "/sdcard/opo_screencap.png"))
            return ["adb", "exec-out", "screencap", "-p", out_path]
        if action == "launch_app":
            component = str(params.get("component") or params.get("app") or "")
            if not component:
                raise ValueError("launch_app requires 'component' or 'app'")
            return ["adb", "shell", "am", "start", "-n", component]
        if action == "open_url":
            url = str(params.get("url", ""))
            if not url:
                raise ValueError("open_url requires 'url'")
            return ["termux-open-url", url]
        if action == "open_file":
            path = str(params.get("path", ""))
            if not path:
                raise ValueError("open_file requires 'path'")
            return ["termux-open", path]
        if action == "stt":
            return ["termux-speech-to-text"]
        if action == "tts":
            return ["termux-tts-speak", str(params.get("text", ""))]
        if action == "scrcpy":
            return ["scrcpy"]
        raise ValueError(f"Unsupported android_termux bridge action: {action}")


class LinuxDesktopBridge(BaseDeviceBridge):
    platform_name = "linux"

    def _pick_capture_tool(self) -> Optional[str]:
        for tool in ("scrot", "import", "grim"):
            if self._which(tool):
                return tool
        return None

    def probe(self) -> BridgeProbeResult:
        bins = {
            name: bool(self._which(name))
            for name in ("xdotool", "scrot", "import", "grim", "xdg-open")
        }
        cap = self._pick_capture_tool()
        return BridgeProbeResult(
            platform=self.platform_name,
            available_binaries=bins,
            live_ready=bins["xdotool"] or bool(cap) or bins["xdg-open"],
            screen_capture_tool=cap,
            notes="Uses xdotool for input/focus, scrot/import/grim for capture, xdg-open for URLs/files.",
        )

    def build_command(self, action: str, params: Dict[str, Any]) -> List[str]:
        if action == "click":
            return ["xdotool", "mousemove", str(int(params.get("x", 0))), str(int(params.get("y", 0))), "click", "1"]
        if action == "type":
            return ["xdotool", "type", "--clearmodifiers", str(params.get("text", ""))]
        if action == "key":
            return ["xdotool", "key", str(params.get("key", "Return"))]
        if action == "focus_window":
            title = str(params.get("title", ""))
            if not title:
                raise ValueError("focus_window requires 'title'")
            return ["xdotool", "search", "--name", title, "windowactivate"]
        if action == "screenshot":
            out_path = str(params.get("output_path", "opo_screen.png"))
            tool = self._pick_capture_tool() or "scrot"
            if tool == "import":
                return ["import", "-window", "root", out_path]
            if tool == "grim":
                return ["grim", out_path]
            return ["scrot", out_path]
        if action == "open_url" or action == "open_file":
            target = str(params.get("url") or params.get("path") or "")
            if not target:
                raise ValueError(f"{action} requires 'url' or 'path'")
            return ["xdg-open", target]
        raise ValueError(f"Unsupported linux bridge action: {action}")


class MacOSDesktopBridge(BaseDeviceBridge):
    platform_name = "macos"

    def probe(self) -> BridgeProbeResult:
        bins = {name: bool(self._which(name)) for name in ("osascript", "screencapture", "open")}
        cap = "screencapture" if bins["screencapture"] else None
        return BridgeProbeResult(
            platform=self.platform_name,
            available_binaries=bins,
            live_ready=bins["osascript"] or bins["screencapture"] or bins["open"],
            screen_capture_tool=cap,
            notes="Uses osascript System Events for click/keystroke/focus, screencapture, and open -a.",
        )

    def build_command(self, action: str, params: Dict[str, Any]) -> List[str]:
        if action == "click":
            x, y = int(params.get("x", 0)), int(params.get("y", 0))
            return ["osascript", "-e", f'tell application "System Events" to click at {{{x}, {y}}}']
        if action == "type":
            text = str(params.get("text", "")).replace('"', '\\"')
            return ["osascript", "-e", f'tell application "System Events" to keystroke "{text}"']
        if action == "focus_window":
            app = str(params.get("app") or params.get("title") or "")
            if not app:
                raise ValueError("focus_window requires 'app' or 'title'")
            return ["osascript", "-e", f'tell application "{app}" to activate']
        if action == "screenshot":
            out_path = str(params.get("output_path", "opo_screen.png"))
            return ["screencapture", "-x", out_path]
        if action == "open_app":
            app = str(params.get("app", ""))
            if not app:
                raise ValueError("open_app requires 'app'")
            return ["open", "-a", app]
        if action == "open_url" or action == "open_file":
            target = str(params.get("url") or params.get("path") or "")
            if not target:
                raise ValueError(f"{action} requires 'url' or 'path'")
            return ["open", target]
        raise ValueError(f"Unsupported macos bridge action: {action}")


class WindowsDesktopBridge(BaseDeviceBridge):
    platform_name = "windows"

    def _ps_bin(self) -> str:
        return "powershell" if self._which("powershell") else ("pwsh" if self._which("pwsh") else "powershell")

    def probe(self) -> BridgeProbeResult:
        bins = {name: bool(self._which(name)) for name in ("powershell", "pwsh")}
        live = bins["powershell"] or bins["pwsh"]
        cap = self._ps_bin() if live else None
        return BridgeProbeResult(
            platform=self.platform_name,
            available_binaries=bins,
            live_ready=live,
            screen_capture_tool=cap,
            notes="Uses PowerShell Start-Process launcher and System.Drawing screen-capture wrapper.",
        )

    def build_command(self, action: str, params: Dict[str, Any]) -> List[str]:
        ps = self._ps_bin()
        if action == "open_app" or action == "open_url" or action == "open_file":
            target = str(params.get("app") or params.get("url") or params.get("path") or "")
            if not target:
                raise ValueError(f"{action} requires 'app', 'url', or 'path'")
            escaped = target.replace("'", "''")
            return [ps, "-NoProfile", "-Command", f"Start-Process '{escaped}'"]
        if action == "screenshot":
            out_path = str(params.get("output_path", "opo_screen.png")).replace("'", "''")
            script = (
                "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
                "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
                "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height; "
                "$g=[System.Drawing.Graphics]::FromImage($bmp); "
                "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size); "
                f"$bmp.Save('{out_path}'); $g.Dispose(); $bmp.Dispose()"
            )
            return [ps, "-NoProfile", "-Command", script]
        if action == "type":
            text = str(params.get("text", "")).replace("'", "''")
            script = f"Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait('{text}')"
            return [ps, "-NoProfile", "-Command", script]
        raise ValueError(f"Unsupported windows bridge action: {action}")


class SkynetBridgeManager:
    """Registry and gated dispatcher across all four Skynet device bridges."""

    def __init__(
        self,
        which_fn: WhichFn = _default_which,
        runner_fn: RunnerFn = _default_runner,
    ) -> None:
        self._bridges: Dict[str, BaseDeviceBridge] = {
            "android_termux": AndroidTermuxBridge(which_fn=which_fn, runner_fn=runner_fn),
            "linux": LinuxDesktopBridge(which_fn=which_fn, runner_fn=runner_fn),
            "macos": MacOSDesktopBridge(which_fn=which_fn, runner_fn=runner_fn),
            "windows": WindowsDesktopBridge(which_fn=which_fn, runner_fn=runner_fn),
        }

    def get_bridge(self, platform: Optional[str] = None) -> BaseDeviceBridge:
        key = (platform or _detect_platform()).lower()
        if key in ("android", "termux"):
            key = "android_termux"
        elif key in ("darwin", "osx"):
            key = "macos"
        elif key in ("win32", "win"):
            key = "windows"
        if key not in self._bridges:
            raise ValueError(f"Unknown bridge platform: {platform}")
        return self._bridges[key]

    def probe_bridges(self) -> Dict[str, Any]:
        active = _detect_platform()
        results = {name: bridge.probe().to_dict() for name, bridge in self._bridges.items()}
        return {
            "ok": True,
            "active_platform": active,
            "bridges": results,
        }

    def dispatch(
        self,
        action: str,
        params: Optional[Dict[str, Any]] = None,
        *,
        platform: Optional[str] = None,
        trusted: bool = False,
        confirmed: bool = False,
        dry_run: bool = True,
    ) -> Dict[str, Any]:
        bridge = self.get_bridge(platform)
        return bridge.execute(
            action,
            params,
            trusted=trusted,
            confirmed=confirmed,
            dry_run=dry_run,
        )


def probe_bridges(which_fn: WhichFn = _default_which) -> Dict[str, Any]:
    """Convenience helper to probe all 4 Skynet live device bridges."""
    return SkynetBridgeManager(which_fn=which_fn).probe_bridges()
