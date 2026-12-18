"""
Pre/Post Execution Hooks & Browser DevTools MCP Bridge Config Engine (v0.3.0)

Zero-dependency stdlib module:
- Manages hooks.json (pre_tool / post_tool / on_session_start hooks)
- Disabled and permission-gated by default so nothing runs unexpectedly
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_BROWSER_MCP = {
    "name": "browser-devtools",
    "command": "npx",
    "args": ["-y", "@modelcontextprotocol/server-puppeteer"],
    "enabled": False,
    "requires_permission": True,
    "note": "Requires Node.js and explicit /permissions trust before enabling.",
}


class HooksEngine:
    """Safe config manager and runner for pre/post execution hooks."""

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = Path(config_path) if config_path else Path.cwd() / "hooks.json"

    def load(self) -> Dict[str, List[Dict[str, Any]]]:
        if not self.config_path.is_file():
            return {"pre_tool": [], "post_tool": [], "on_session_start": []}
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {
                    "pre_tool": list(data.get("pre_tool", [])),
                    "post_tool": list(data.get("post_tool", [])),
                    "on_session_start": list(data.get("on_session_start", [])),
                }
        except (OSError, json.JSONDecodeError):
            pass
        return {"pre_tool": [], "post_tool": [], "on_session_start": []}

    def save(self, data: Dict[str, List[Dict[str, Any]]]) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def add_hook(self, phase: str, name: str, command: str, enabled: bool = False) -> Dict[str, Any]:
        if phase not in ("pre_tool", "post_tool", "on_session_start"):
            raise ValueError(f"Unsupported hook phase: {phase}")
        data = self.load()
        entry = {"name": name, "command": command, "enabled": bool(enabled), "requires_permission": True}
        data[phase].append(entry)
        self.save(data)
        return entry

    def run_phase(self, phase: str, trusted: bool = False) -> List[Dict[str, Any]]:
        """Run enabled hooks for a phase ONLY when workspace is trusted."""
        results: List[Dict[str, Any]] = []
        if not trusted:
            return results
        for hook in self.load().get(phase, []):
            if not hook.get("enabled"):
                continue
            try:
                proc = subprocess.run(
                    hook["command"],
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                results.append(
                    {
                        "name": hook.get("name"),
                        "returncode": proc.returncode,
                        "output": (proc.stdout or proc.stderr or "").strip()[:300],
                    }
                )
            except Exception as exc:
                results.append({"name": hook.get("name"), "returncode": -1, "output": str(exc)})
        return results
