#!/usr/bin/env python3
"""Unified Local Omni Control Daemon (v2.0) — strictly 127.0.0.1 loopback.

Powers the Omni Web Portal, Flutter Desktop/Android App, and CLI with:
  GET  /health             - daemon health, security flags & active platform
  GET  /probe              - OS device control binaries & bridge readiness
  GET  /models             - Gemini 4 / Gemma 4 / Ollama / configured providers
  GET  /connectors         - built-in connectors (API, MCP 2026-07-28, CLI, ADB)
  GET  /plugins            - validated plugin.json manifests in omni_runtime/plugins
  POST /computer-use/step  - safety-gated Gemini 4 Computer Use step executor
  POST /device             - safe cross-OS device action (dry-run by default)
  POST /exec               - Tier-1 blocked shell exec (--trust --allow-exec)
  POST /chat               - routes to configured live LLM API or offline fallback

SECURITY DEFAULTS:
- Binds strictly to 127.0.0.1 (never 0.0.0.0).
- Per-session Bearer token verified with hmac.compare_digest.
- Default DRY-RUN; live device/CU requires --trust + confirmed=true.
- Live shell execution additionally requires --allow-exec.
"""

from __future__ import annotations

import argparse
import hmac
import http.server
import json
import os
import secrets
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from omni_runtime import __version__
from omni_runtime.computer_use import (
    ComputerUseAction,
    detect_host_platform,
    execute_computer_use_step,
)
from omni_runtime.connectors import discover_plugins, list_builtin_connectors, probe_ollama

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

GEMINI_MODELS = [
    {"id": "gemini-4-neon", "tier": "frontier", "context": "1M", "computer_use": True},
    {"id": "gemini-4-carbon", "tier": "frontier", "context": "1M", "computer_use": True},
    {"id": "gemini-4-hydrogen", "tier": "fast", "context": "1M", "computer_use": True},
    {"id": "gemini-4-argon", "tier": "efficient", "context": "1M", "computer_use": True},
    {"id": "gemini-3.5-flash-lite", "tier": "low_cost", "context": "1M", "computer_use": False},
    {"id": "gemma-4-31b-it", "tier": "open_weights", "context": "128K+", "computer_use": False},
    {"id": "gemma-4-26b-a4b-it", "tier": "open_weights_moe", "context": "128K+", "computer_use": False},
]


def _is_tier1_blocked(command: str) -> bool:
    low = command.lower()
    return any(pat in low for pat in TIER1_BLOCKED)


def route_chat(prompt: str, model: Optional[str] = None) -> Dict[str, Any]:
    """Send prompt to live Gemini 4 API / Ollama when configured, else honest offline reply."""
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    target_model = (model or os.environ.get("GEMINI_MODEL") or "gemini-4-hydrogen").strip()

    if gemini_key and (target_model.startswith("gemini-") or target_model.startswith("gemma-")):
        url = f"https://generativelanguage.googleapis.com/v1beta/interactions"
        body = json.dumps(
            {
                "model": target_model,
                "input": prompt,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": gemini_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return {"ok": True, "provider": "gemini", "model": target_model, "raw": data}
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:500]
            return {"ok": False, "provider": "gemini", "model": target_model, "error": f"HTTP {exc.code}: {err_body}"}
        except Exception as exc:
            return {"ok": False, "provider": "gemini", "model": target_model, "error": str(exc)}

    ollama_models = probe_ollama()
    if ollama_models:
        host = (os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").rstrip("/")
        omodel = model if (model in ollama_models) else ollama_models[0]
        body = json.dumps({"model": omodel, "prompt": prompt, "stream": False}).encode("utf-8")
        req = urllib.request.Request(f"{host}/api/generate", data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return {"ok": True, "provider": "ollama", "model": omodel, "reply": data.get("response", "")}
        except Exception as exc:
            return {"ok": False, "provider": "ollama", "model": omodel, "error": str(exc)}

    return {
        "ok": True,
        "provider": "offline",
        "model": "omni-offline-harness",
        "reply": (
            f"Omni daemon received: '{prompt[:200]}'. No live API key (GEMINI_API_KEY) "
            "or local Ollama model is active yet — set GEMINI_API_KEY for Gemini 4 "
            "(gemini-4-neon / gemini-4-hydrogen) or run `ollama serve` with fine-tuned weights."
        ),
    }


def make_handler(
    *,
    token: str,
    trusted: bool,
    allow_exec: bool,
    plugins_dir: Path,
):
    class OmniDaemonHandler(http.server.BaseHTTPRequestHandler):
        def _cors(self) -> None:
            origin = self.headers.get("Origin", "")
            if origin in ALLOWED_ORIGINS or origin.startswith("http://127.0.0.1") or origin.startswith("http://localhost"):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

        def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
            raw = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(code)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _check_auth(self) -> bool:
            auth = self.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                return False
            supplied = auth[7:].strip()
            return hmac.compare_digest(supplied, token)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 2_000_000:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path in ("/", "/health"):
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "service": "omni-control-daemon",
                        "version": __version__,
                        "platform": detect_host_platform(),
                        "trusted": trusted,
                        "allow_exec": allow_exec,
                        "bind": "127.0.0.1",
                    },
                )
                return
            if not self._check_auth():
                self._send_json(401, {"ok": False, "error": "unauthorized"})
                return
            if path == "/probe":
                bins = ["adb", "scrcpy", "termux-open-url", "xdotool", "scrot", "grim", "import", "xdg-open", "osascript", "screencapture", "open", "powershell", "pwsh", "gh", "gdrive", "playwright"]
                self._send_json(200, {"ok": True, "platform": detect_host_platform(), "binaries": {b: bool(__import__("shutil").which(b)) for b in bins}})
            elif path == "/models":
                self._send_json(200, {"ok": True, "gemini_and_gemma": GEMINI_MODELS, "ollama_local": probe_ollama()})
            elif path == "/connectors":
                self._send_json(200, {"ok": True, "connectors": list_builtin_connectors()})
            elif path == "/plugins":
                self._send_json(200, {"ok": True, "plugins": discover_plugins(plugins_dir)})
            else:
                self._send_json(404, {"ok": False, "error": "not_found", "path": path})

        def do_POST(self) -> None:  # noqa: N802
            if not self._check_auth():
                self._send_json(401, {"ok": False, "error": "unauthorized"})
                return
            path = self.path.split("?", 1)[0]
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": f"invalid_json: {exc}"})
                return

            if path == "/computer-use/step":
                cu = ComputerUseAction(
                    action=str(body.get("action", "")),
                    args=dict(body.get("args") or {}),
                    intent=str(body.get("intent", "")),
                    safety_decision=str(body.get("safety_decision", "allowed")),
                )
                res = execute_computer_use_step(
                    cu,
                    plat=body.get("platform"),
                    width=int(body.get("width", 1440)),
                    height=int(body.get("height", 900)),
                    trusted=trusted,
                    confirmed=bool(body.get("confirmed", False)),
                    dry_run=bool(body.get("dry_run", True)),
                    capture_after=bool(body.get("capture_after", False)),
                )
                self._send_json(200 if res.get("ok") else 403, res)
                return

            if path == "/device":
                act = str(body.get("action", "click_at"))
                alias = {"tap": "click_at", "click": "click_at", "type": "type_text_at", "key": "key_combination", "open_url": "navigate", "screenshot": "take_screenshot", "screencap": "take_screenshot"}
                cu = ComputerUseAction(
                    action=alias.get(act, act),
                    args=dict(body.get("params") or body.get("args") or {}),
                    intent=str(body.get("intent", f"device:{act}")),
                    safety_decision="allowed" if body.get("confirmed") else "require_confirmation",
                )
                res = execute_computer_use_step(
                    cu,
                    plat=body.get("platform"),
                    width=int(body.get("width", 1440)),
                    height=int(body.get("height", 900)),
                    trusted=trusted,
                    confirmed=bool(body.get("confirmed", False)),
                    dry_run=bool(body.get("dry_run", True)),
                )
                self._send_json(200 if res.get("ok") else 403, res)
                return

            if path == "/exec":
                cmd = str(body.get("command", "")).strip()
                if not cmd:
                    self._send_json(400, {"ok": False, "error": "missing command"})
                    return
                if _is_tier1_blocked(cmd):
                    self._send_json(403, {"ok": False, "mode": "blocked_tier1", "error": "Blocked by Tier-1 destructive safety policy."})
                    return
                dry = bool(body.get("dry_run", True))
                conf = bool(body.get("confirmed", False))
                if dry or not trusted or not allow_exec or not conf:
                    self._send_json(
                        200 if dry else 403,
                        {
                            "ok": dry,
                            "mode": "dry_run" if dry else "blocked",
                            "executed": False,
                            "command": cmd,
                            "requires": {"trusted": trusted, "allow_exec": allow_exec, "confirmed": conf},
                        },
                    )
                    return
                proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
                self._send_json(
                    200,
                    {
                        "ok": proc.returncode == 0,
                        "mode": "live",
                        "executed": True,
                        "returncode": proc.returncode,
                        "stdout": (proc.stdout or "")[:8000],
                        "stderr": (proc.stderr or "")[:4000],
                    },
                )
                return

            if path == "/chat":
                prompt = str(body.get("prompt", "")).strip()
                if not prompt:
                    self._send_json(400, {"ok": False, "error": "missing prompt"})
                    return
                self._send_json(200, route_chat(prompt, body.get("model")))
                return

            self._send_json(404, {"ok": False, "error": "not_found", "path": path})

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    return OmniDaemonHandler


def start_daemon(
    *,
    port: int = 8787,
    trusted: bool = False,
    allow_exec: bool = False,
    token: Optional[str] = None,
    plugins_dir: Optional[Path] = None,
) -> http.server.ThreadingHTTPServer:
    session_token = token or secrets.token_urlsafe(24)
    pdir = plugins_dir or (Path(__file__).resolve().parent / "plugins")
    handler = make_handler(token=session_token, trusted=trusted, allow_exec=allow_exec, plugins_dir=pdir)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.omni_token = session_token  # type: ignore[attr-defined]
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Omni Control Daemon (127.0.0.1 loopback).")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--trust", action="store_true", help="Allow confirmed live device & Computer Use actions.")
    parser.add_argument("--allow-exec", action="store_true", help="Allow confirmed non-Tier-1 shell commands.")
    parser.add_argument("--token", default=None, help="Optional explicit session Bearer token (default: random).")
    args = parser.parse_args()

    srv = start_daemon(port=args.port, trusted=args.trust, allow_exec=args.allow_exec, token=args.token)
    actual_port = srv.server_address[1]
    print(f"Omni Control Daemon v{__version__} listening on http://127.0.0.1:{actual_port}")
    print(f"Platform: {detect_host_platform()} | trusted={args.trust} | allow_exec={args.allow_exec}")
    print(f"Session Bearer Token: {srv.omni_token}")  # type: ignore[attr-defined]
    print("Keep this terminal open; stop anytime with Ctrl+C.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Omni Control Daemon.")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
