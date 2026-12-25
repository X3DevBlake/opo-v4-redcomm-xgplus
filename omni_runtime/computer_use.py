"""Gemini 4 Computer Use Loop Engine (Interactions API compatible).

Implements the safety-gated step loop:
  1. Receive model action (`function_call`), reasoning `intent`, and `safety_decision`
     (`allowed`, `require_confirmation`, or `blocked`).
  2. Scale normalized 0..1000 coordinates to target viewport pixel coordinates.
  3. Enforce strict safety gate:
     - `blocked` -> halt unconditionally (`mode="blocked"`).
     - `require_confirmation` -> refuse unless `confirmed=True`.
     - live execution requires `trusted=True`, `confirmed=True`, and `dry_run=False`.
  4. Dispatch via existing OS bridge binaries (`shell=False`) and capture post-action screenshot.
"""

from __future__ import annotations

import base64
import platform as _platform
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SUPPORTED_CU_ACTIONS = frozenset(
    {
        "click_at",
        "type_text_at",
        "key_combination",
        "scroll_document",
        "drag_and_drop",
        "navigate",
        "go_back",
        "wait_5_seconds",
        "take_screenshot",
    }
)


def detect_host_platform() -> str:
    sys_name = _platform.system().lower()
    if "darwin" in sys_name:
        return "macos"
    if "windows" in sys_name:
        return "windows"
    if shutil.which("termux-info") or shutil.which("termux-open-url"):
        return "android_termux"
    return "linux"


def scale_normalized_coords(
    x_norm: float,
    y_norm: float,
    width: int = 1440,
    height: int = 900,
) -> Tuple[int, int]:
    """Scale Gemini normalized [0..1000] coordinates to viewport pixel coordinates."""
    xc = max(0.0, min(1000.0, float(x_norm)))
    yc = max(0.0, min(1000.0, float(y_norm)))
    px = int(round((xc / 1000.0) * max(1, int(width))))
    py = int(round((yc / 1000.0) * max(1, int(height))))
    return px, py


@dataclass
class ComputerUseAction:
    action: str
    args: Dict[str, Any] = field(default_factory=dict)
    intent: str = ""
    safety_decision: str = "allowed"  # allowed | require_confirmation | blocked


def build_os_command(
    plat: str,
    cu: ComputerUseAction,
    width: int,
    height: int,
    screenshot_path: Optional[str] = None,
) -> List[str]:
    p = (plat or detect_host_platform()).lower()
    if p in ("android", "termux"):
        p = "android_termux"
    elif p in ("darwin", "osx"):
        p = "macos"
    elif p in ("win32", "win"):
        p = "windows"

    act = cu.action
    a = cu.args
    if act not in SUPPORTED_CU_ACTIONS:
        raise ValueError(f"Unsupported Computer Use action: {act}")

    if act == "take_screenshot":
        out = screenshot_path or str(a.get("output_path") or "omni_cu_screen.png")
        if p == "android_termux":
            return ["adb", "exec-out", "screencap", "-p"]
        if p == "macos":
            return ["screencapture", "-x", out]
        if p == "windows":
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
                "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds;"
                "$bmp=New-Object System.Drawing.Bitmap($b.Width,$b.Height);"
                "$g=[System.Drawing.Graphics]::FromImage($bmp);"
                "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size);"
                f"$bmp.Save('{out.replace(chr(39), chr(39)*2)}');"
            )
            return ["powershell", "-NoProfile", "-Command", ps]
        tool = next((t for t in ("scrot", "grim", "import") if shutil.which(t)), "scrot")
        return ["import", "-window", "root", out] if tool == "import" else [tool, out]

    if act == "navigate":
        url = str(a.get("url", "")).strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError("navigate requires an http(s) URL")
        if p == "android_termux":
            return ["termux-open-url", url]
        if p == "macos":
            return ["open", url]
        if p == "windows":
            return ["cmd", "/c", "start", "", url]
        return ["xdg-open", url]

    if act == "click_at":
        px, py = scale_normalized_coords(a.get("x", 0), a.get("y", 0), width, height)
        if p == "android_termux":
            return ["adb", "shell", "input", "tap", str(px), str(py)]
        if p == "macos":
            return ["osascript", "-e", f'tell application "System Events" to click at {{{px}, {py}}}']
        if p == "windows":
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                f"[System.Windows.Forms.Cursor]::Position=New-Object System.Drawing.Point({px},{py})"
            )
            return ["powershell", "-NoProfile", "-Command", ps]
        return ["xdotool", "mousemove", str(px), str(py), "click", "1"]

    if act == "type_text_at":
        text = str(a.get("text", ""))
        if p == "android_termux":
            return ["adb", "shell", "input", "text", text.replace(" ", "%s")]
        if p == "macos":
            safe = text.replace("\\", "\\\\").replace('"', '\\"')
            return ["osascript", "-e", f'tell application "System Events" to keystroke "{safe}"']
        if p == "windows":
            safe = text.replace("'", "''")
            return ["powershell", "-NoProfile", "-Command", f"$w=New-Object -ComObject WScript.Shell;$w.SendKeys('{safe}')"]
        return ["xdotool", "type", "--clearmodifiers", text]

    if act == "key_combination":
        keys = str(a.get("keys", "Return"))
        if p == "android_termux":
            return ["adb", "shell", "input", "keyevent", keys]
        if p == "macos":
            safe = keys.replace('"', '\\"')
            return ["osascript", "-e", f'tell application "System Events" to key code 36 -- {safe}']
        if p == "windows":
            safe = keys.replace("'", "''")
            return ["powershell", "-NoProfile", "-Command", f"$w=New-Object -ComObject WScript.Shell;$w.SendKeys('{safe}')"]
        return ["xdotool", "key", keys]

    if act == "drag_and_drop":
        x1, y1 = scale_normalized_coords(a.get("x", 0), a.get("y", 0), width, height)
        x2, y2 = scale_normalized_coords(a.get("destination_x", 0), a.get("destination_y", 0), width, height)
        if p == "android_termux":
            return ["adb", "shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), "300"]
        return ["xdotool", "mousemove", str(x1), str(y1), "mousedown", "1", "mousemove", str(x2), str(y2), "mouseup", "1"]

    if act == "scroll_document":
        direction = str(a.get("direction", "down")).lower()
        btn = "5" if direction == "down" else "4"
        if p == "android_termux":
            y1, y2 = (int(height * 0.7), int(height * 0.3)) if direction == "down" else (int(height * 0.3), int(height * 0.7))
            return ["adb", "shell", "input", "swipe", str(width // 2), str(y1), str(width // 2), str(y2), "250"]
        return ["xdotool", "click", "--repeat", "4", btn]

    if act == "go_back":
        if p == "android_termux":
            return ["adb", "shell", "input", "keyevent", "KEYCODE_BACK"]
        return ["xdotool", "key", "Alt+Left"]

    return ["sleep", "5"]


def execute_computer_use_step(
    cu: ComputerUseAction,
    *,
    plat: Optional[str] = None,
    width: int = 1440,
    height: int = 900,
    trusted: bool = False,
    confirmed: bool = False,
    dry_run: bool = True,
    capture_after: bool = False,
) -> Dict[str, Any]:
    """Execute or preview a single Computer Use step with strict safety gates."""
    target_plat = plat or detect_host_platform()
    decision = (cu.safety_decision or "allowed").strip().lower()
    if decision == "blocked":
        return {
            "ok": False,
            "mode": "blocked",
            "executed": False,
            "platform": target_plat,
            "action": cu.action,
            "intent": cu.intent,
            "safety_decision": decision,
            "error": "Halted unconditionally by Computer Use safety_decision=blocked.",
        }

    try:
        cmd = build_os_command(target_plat, cu, width, height)
    except ValueError as exc:
        return {"ok": False, "mode": "rejected", "executed": False, "error": str(exc)}

    coords_scaled = None
    if "x" in cu.args and "y" in cu.args:
        coords_scaled = scale_normalized_coords(cu.args["x"], cu.args["y"], width, height)

    if decision == "require_confirmation" and not confirmed:
        return {
            "ok": True,
            "mode": "awaiting_confirmation",
            "executed": False,
            "platform": target_plat,
            "action": cu.action,
            "intent": cu.intent,
            "safety_decision": decision,
            "scaled_coords": coords_scaled,
            "command_preview": cmd,
        }

    bin_present = bool(cmd and shutil.which(cmd[0]))
    if dry_run or not trusted or not confirmed or not bin_present:
        reason = "dry_run_requested"
        if not dry_run:
            if not trusted:
                reason = "blocked_untrusted_daemon"
            elif not confirmed:
                reason = "blocked_confirmation_required"
            elif not bin_present:
                reason = f"fallback_binary_missing:{cmd[0]}"
        return {
            "ok": dry_run or reason.startswith("fallback_"),
            "mode": "dry_run",
            "executed": False,
            "reason": reason,
            "platform": target_plat,
            "action": cu.action,
            "intent": cu.intent,
            "safety_decision": decision,
            "scaled_coords": coords_scaled,
            "command_preview": cmd,
        }

    proc = subprocess.run(cmd, capture_output=True, timeout=15, shell=False)
    out: Dict[str, Any] = {
        "ok": proc.returncode == 0,
        "mode": "live",
        "executed": True,
        "platform": target_plat,
        "action": cu.action,
        "intent": cu.intent,
        "safety_decision": decision,
        "scaled_coords": coords_scaled,
        "returncode": proc.returncode,
    }
    if cu.action == "take_screenshot" and target_plat == "android_termux" and proc.returncode == 0:
        out["screenshot_b64_png"] = base64.b64encode(proc.stdout).decode("ascii")
    else:
        out["stdout"] = (proc.stdout or b"").decode("utf-8", errors="replace").strip()[:4000]
        out["stderr"] = (proc.stderr or b"").decode("utf-8", errors="replace").strip()[:2000]
    if capture_after and cu.action != "take_screenshot" and proc.returncode == 0:
        tmp_png = Path("/tmp/omni_cu_after.png")
        shot_cmd = build_os_command(target_plat, ComputerUseAction("take_screenshot"), width, height, str(tmp_png))
        if shutil.which(shot_cmd[0]):
            sproc = subprocess.run(shot_cmd, capture_output=True, timeout=15, shell=False)
            if target_plat == "android_termux" and sproc.returncode == 0:
                out["post_screenshot_b64_png"] = base64.b64encode(sproc.stdout).decode("ascii")
            elif tmp_png.is_file():
                out["post_screenshot_b64_png"] = base64.b64encode(tmp_png.read_bytes()).decode("ascii")
                tmp_png.unlink(missing_ok=True)
    return out
