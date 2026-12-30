#!/usr/bin/env python3
"""OPO Omni Local Device Bridge (v1.0) — Zero-dependency loopback daemon (127.0.0.1).

Connects the Omni web UI safely to your OWN Android/Termux phone, Linux, macOS,
or Windows machine using the exact adapter design from OPO Drive's
`skynet_bridges.py`, `browser_dom_engine.py`, `tools_engine_v0.7.0.py`, and
`hud_server.py`.

SECURITY DEFAULTS (STRICT):
- Binds strictly to 127.0.0.1 (never exposed to the internet).
- Requires a per-session Bearer token printed at startup (constant-time check).
- Defaults to DRY-RUN mode; live commands / device actions require BOTH
  CLI `--trust` AND explicit per-request `"confirmed": true` from the UI.
- Shell commands additionally require `--allow-exec` and reject Tier-1
  destructive patterns unconditionally.
- Device bridge actions use argument lists (shell=False) — no shell injection.

Usage:
  python3 opo_local_bridge.py                      # Safe dry-run probe mode
  python3 opo_local_bridge.py --trust              # Allow confirmed device/URL ops
  python3 opo_local_bridge.py --trust --allow-exec # Also allow confirmed shell cmds
"""

from __future__ import annotations

import argparse
import hmac
import http.server
import json
import os
import platform as _platform
import secrets
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional

TIER1_BLOCKED = (
    "rm -rf /",
    "mkfs.",
    "dd if=",
    ":(){ :|:& };:",
    "format c:",
    "del /f /s /q c:\\",
    "shutdown ",
    "reboot",
)

ALLOWED_ORIGINS = {
    "http://localhost:8090",
    "http://127.0.0.1:8090",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "https://opo-omni-portal-383767842377.us-east1.run.app",
    "https://opo-omni-portal-yorv2s3jdq-ue.a.run.app",
}


def detect_platform() -> str:
    sys_name = _platform.system().lower()
    if "darwin" in sys_name:
        return "macos"
    if "windows" in sys_name:
        return "windows"
    if shutil.which("termux-info") or shutil.which("termux-open-url"):
        return "android_termux"
    return "linux"


def probe_all() -> Dict[str, Any]:
    bins = {
        "android_termux": ["adb", "scrcpy", "termux-open", "termux-open-url", "termux-speech-to-text", "termux-tts-speak"],
        "linux": ["xdotool", "scrot", "import", "grim", "xdg-open"],
        "macos": ["osascript", "screencapture", "open"],
        "windows": ["powershell", "pwsh"],
    }
    res: Dict[str, Any] = {}
    for plat, names in bins.items():
        avail = {n: bool(shutil.which(n)) for n in names}
        res[plat] = {"available_binaries": avail, "live_ready": any(avail.values())}
    return {"ok": True, "active_platform": detect_platform(), "bridges": res}


def build_device_command(plat: str, action: str, params: Dict[str, Any]) -> List[str]:
    p = (plat or detect_platform()).lower()
    if p in ("android", "termux"):
        p = "android_termux"
    elif p in ("darwin", "osx"):
        p = "macos"
    elif p in ("win32", "win"):
        p = "windows"

    if p == "android_termux":
        if action == "tap":
            return ["adb", "shell", "input", "tap", str(int(params.get("x", 0))), str(int(params.get("y", 0)))]
        if action == "swipe":
            return ["adb", "shell", "input", "swipe",
                    str(int(params.get("x1", 0))), str(int(params.get("y1", 0))),
                    str(int(params.get("x2", 100))), str(int(params.get("y2", 100))),
                    str(int(params.get("duration_ms", 250)))]
        if action == "text":
            return ["adb", "shell", "input", "text", str(params.get("text", "")).replace(" ", "%s")]
        if action == "keyevent":
            return ["adb", "shell", "input", "keyevent", str(params.get("key", "KEYCODE_HOME"))]
        if action == "screencap":
            return ["adb", "exec-out", "screencap", "-p"]
        if action == "launch_app":
            comp = str(params.get("component") or params.get("app") or "").strip()
            if not comp:
                raise ValueError("launch_app requires 'component' or 'app'")
            return ["adb", "shell", "am", "start", "-n", comp]
        if action == "open_url":
            url = str(params.get("url", "")).strip()
            if not url.startswith(("http://", "https://")):
                raise ValueError("open_url requires http(s) URL")
            return ["termux-open-url", url]
        if action == "tts":
            return ["termux-tts-speak", str(params.get("text", ""))[:400]]
        raise ValueError(f"Unsupported android_termux action: {action}")

    if p == "linux":
        if action == "click":
            return ["xdotool", "mousemove", str(int(params.get("x", 0))), str(int(params.get("y", 0))), "click", "1"]
        if action == "type":
            return ["xdotool", "type", "--clearmodifiers", str(params.get("text", ""))]
        if action == "key":
            return ["xdotool", "key", str(params.get("key", "Return"))]
        if action == "focus_window":
            title = str(params.get("title", "")).strip()
            if not title:
                raise ValueError("focus_window requires 'title'")
            return ["xdotool", "search", "--name", title, "windowactivate"]
        if action == "screenshot":
            out_path = str(params.get("output_path", "opo_screen.png"))
            tool = next((t for t in ("scrot", "grim", "import") if shutil.which(t)), "scrot")
            return ["import", "-window", "root", out_path] if tool == "import" else [tool, out_path]
        if action == "open_url":
            url = str(params.get("url", "")).strip()
            if not url.startswith(("http://", "https://")):
                raise ValueError("open_url requires http(s) URL")
            return ["xdg-open", url]
        raise ValueError(f"Unsupported linux action: {action}")

    if p == "macos":
        if action == "click":
            x, y = int(params.get("x", 0)), int(params.get("y", 0))
            return ["osascript", "-e", f'tell application "System Events" to click at {{{x}, {y}}}']
        if action == "type":
            txt = str(params.get("text", "")).replace('"', '\\"')
            return ["osascript", "-e", f'tell application "System Events" to keystroke "{txt}"']
        if action == "screenshot":
            return ["screencapture", "-x", str(params.get("output_path", "opo_screen.png"))]
        if action in ("open_app", "open_url"):
            target = str(params.get("app") or params.get("url") or "").strip()
            if not target:
                raise ValueError(f"{action} requires target")
            return ["open", "-a", target] if action == "open_app" else ["open", target]
        raise ValueError(f"Unsupported macos action: {action}")

    if p == "windows":
        ps = "powershell" if shutil.which("powershell") else "pwsh"
        if action in ("open_app", "open_url"):
            target = str(params.get("app") or params.get("url") or "").strip().replace("'", "''")
            if not target:
                raise ValueError(f"{action} requires target")
            return [ps, "-NoProfile", "-Command", f"Start-Process '{target}'"]
        raise ValueError(f"Unsupported windows action: {action}")

    raise ValueError(f"Unknown platform: {plat}")


def make_handler(token: str, trusted: bool, allow_exec: bool, extra_origins: set[str]):
    allowed = ALLOWED_ORIGINS | extra_origins

    class BridgeHandler(http.server.BaseHTTPRequestHandler):
        def _cors(self) -> None:
            origin = self.headers.get("Origin", "")
            if origin in allowed:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

        def _json(self, code: int, payload: Dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self._cors()
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _authed(self) -> bool:
            auth = self.headers.get("Authorization", "")
            prefix = "Bearer "
            if not auth.startswith(prefix):
                return False
            return hmac.compare_digest(auth[len(prefix):].strip(), token)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._json(200, {
                    "ok": True,
                    "service": "opo_local_bridge",
                    "version": "1.0.0",
                    "trusted": trusted,
                    "allow_exec": allow_exec,
                    "platform": detect_platform(),
                })
                return
            if not self._authed():
                self._json(401, {"ok": False, "error": "unauthorized: invalid or missing Bearer token"})
                return
            if self.path == "/probe":
                data = probe_all()
                data.update({"trusted": trusted, "allow_exec": allow_exec})
                self._json(200, data)
                return
            self._json(404, {"ok": False, "error": "not_found"})

        def do_POST(self) -> None:  # noqa: N802
            if not self._authed():
                self._json(401, {"ok": False, "error": "unauthorized: invalid or missing Bearer token"})
                return
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length > 65536:
                self._json(413, {"ok": False, "error": "payload_too_large"})
                return
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            except json.JSONDecodeError as exc:
                self._json(400, {"ok": False, "error": f"invalid_json: {exc}"})
                return

            if self.path == "/device":
                plat = str(body.get("platform") or detect_platform())
                action = str(body.get("action") or "").strip()
                params = body.get("params") or {}
                dry_run = bool(body.get("dry_run", True))
                confirmed = bool(body.get("confirmed", False))
                try:
                    cmd = build_device_command(plat, action, params)
                except ValueError as exc:
                    self._json(400, {"ok": False, "error": str(exc)})
                    return
                bin_present = bool(cmd and shutil.which(cmd[0]))
                if dry_run or not trusted or not confirmed or not bin_present:
                    reason = (
                        "dry_run_requested" if dry_run
                        else "blocked_untrusted_bridge (start with --trust)" if not trusted
                        else "blocked_confirmation_required" if not confirmed
                        else f"binary_missing:{cmd[0]}"
                    )
                    self._json(200, {"ok": True, "mode": "dry_run", "executed": False, "reason": reason, "command_preview": cmd})
                    return
                try:
                    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, shell=False)
                    self._json(200, {
                        "ok": proc.returncode == 0,
                        "mode": "live",
                        "executed": True,
                        "returncode": proc.returncode,
                        "stdout": (proc.stdout or "")[:4096],
                        "stderr": (proc.stderr or "")[:2048],
                    })
                except Exception as exc:
                    self._json(500, {"ok": False, "error": str(exc)})
                return

            if self.path == "/exec":
                cmd = str(body.get("command") or "").strip()
                confirmed = bool(body.get("confirmed", False))
                dry_run = bool(body.get("dry_run", True))
                low = cmd.lower()
                if not cmd:
                    self._json(400, {"ok": False, "error": "empty_command"})
                    return
                if any(pat in low for pat in TIER1_BLOCKED):
                    self._json(403, {"ok": False, "error": "skynet_tier1_blocked"})
                    return
                if dry_run or not trusted or not allow_exec or not confirmed:
                    reason = (
                        "dry_run_requested" if dry_run
                        else "blocked_untrusted_bridge (start with --trust --allow-exec)" if not (trusted and allow_exec)
                        else "blocked_confirmation_required"
                    )
                    self._json(200, {"ok": True, "mode": "dry_run", "executed": False, "reason": reason, "command_preview": cmd})
                    return
                try:
                    proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=20, cwd=os.getcwd())
                    self._json(200, {
                        "ok": proc.returncode == 0,
                        "mode": "live",
                        "executed": True,
                        "returncode": proc.returncode,
                        "stdout": (proc.stdout or "")[:8192],
                        "stderr": (proc.stderr or "")[:4096],
                    })
                except subprocess.TimeoutExpired:
                    self._json(504, {"ok": False, "error": "command_timed_out"})
                except Exception as exc:
                    self._json(500, {"ok": False, "error": str(exc)})
                return

            self._json(404, {"ok": False, "error": "not_found"})

        def log_message(self, fmt: str, *args: Any) -> None:
            sys.stderr.write(f"[opo-bridge] {fmt % args}\n")

    return BridgeHandler


def main() -> None:
    ap = argparse.ArgumentParser(description="OPO Omni Local Loopback Device Bridge (127.0.0.1)")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--trust", action="store_true", help="Enable confirmed device actions (URLs, ADB, xdotool, osascript)")
    ap.add_argument("--allow-exec", action="store_true", help="Also enable confirmed shell commands (requires --trust)")
    ap.add_argument("--token", default="", help="Optional fixed Bearer token (default: random per run)")
    ap.add_argument("--allow-origin", action="append", default=[], help="Extra allowed web Origin")
    args = ap.parse_args()

    token = args.token.strip() or secrets.token_urlsafe(24)
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", args.port),
        make_handler(token, args.trust, args.trust and args.allow_exec, set(args.allow_origin)),
    )
    print(f"OPO Local Bridge v1.0 listening on http://127.0.0.1:{args.port}")
    print(f"Platform: {detect_platform()} | trusted={args.trust} | allow_exec={args.trust and args.allow_exec}")
    print(f"Bridge Token: {token}")
    print("Paste the URL and token into Omni -> Settings & API -> Local Device Bridge.")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
