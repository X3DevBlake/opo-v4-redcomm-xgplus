"""Unified Connector & Plugin Registry for Omni (MCP 2026-07-28 + Built-in Connectors).

Loads JSON plugin manifests (`plugin.json`), validates required fields and
permission scopes, and reports live availability of built-in connectors
without auto-spawning untrusted processes.
"""

from __future__ import annotations

import json
import os
import shutil
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List


VALID_PERMISSIONS = frozenset(
    {
        "read_files",
        "write_files",
        "network_outbound",
        "device_control",
        "browser_dom",
        "shell_exec",
        "mcp_stdio",
        "model_inference",
    }
)


@dataclass
class ConnectorInfo:
    id: str
    name: str
    kind: str  # builtin_api | builtin_cli | mcp | browser | local_llm
    available: bool
    requires_trust: bool
    status: str
    capabilities: List[str] = field(default_factory=list)
    config_hint: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def probe_ollama(host: str | None = None, timeout: float = 0.8) -> List[str]:
    base = (host or os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").rstrip("/")
    try:
        req = urllib.request.Request(f"{base}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return []
            payload = json.loads(resp.read().decode("utf-8"))
            return [str(m.get("name")) for m in (payload.get("models") or []) if m.get("name")]
    except Exception:
        return []


def list_builtin_connectors() -> List[Dict[str, Any]]:
    gemini_set = bool(os.environ.get("GEMINI_API_KEY"))
    openai_set = bool(os.environ.get("OPENAI_API_KEY"))
    anthropic_set = bool(os.environ.get("ANTHROPIC_API_KEY"))
    nvidia_set = bool(os.environ.get("NVIDIA_API_KEY"))
    ollama_models = probe_ollama()
    gh_ok = bool(shutil.which("gh"))
    gdrive_ok = bool(shutil.which("gdrive"))
    adb_ok = bool(shutil.which("adb"))
    pw_ok = bool(shutil.which("playwright"))

    connectors = [
        ConnectorInfo(
            id="gemini-4-api",
            name="Gemini 4 API (Neon / Carbon / Hydrogen / Argon)",
            kind="builtin_api",
            available=gemini_set,
            requires_trust=False,
            status="configured" if gemini_set else "needs_api_key",
            capabilities=["chat", "tool_calling", "multimodal", "computer_use", "1m_context"],
            config_hint="Set GEMINI_API_KEY (recommended model: gemini-4-neon or gemini-4-hydrogen).",
        ),
        ConnectorInfo(
            id="openai-compatible",
            name="OpenAI / OpenRouter / Groq / NVIDIA NIM",
            kind="builtin_api",
            available=openai_set or nvidia_set,
            requires_trust=False,
            status="configured" if (openai_set or nvidia_set) else "needs_api_key",
            capabilities=["chat", "tool_calling"],
            config_hint="Set OPENAI_API_KEY (+ OPENAI_BASE_URL) or NVIDIA_API_KEY.",
        ),
        ConnectorInfo(
            id="anthropic-api",
            name="Anthropic Claude API",
            kind="builtin_api",
            available=anthropic_set,
            requires_trust=False,
            status="configured" if anthropic_set else "needs_api_key",
            capabilities=["chat", "tool_calling"],
            config_hint="Set ANTHROPIC_API_KEY.",
        ),
        ConnectorInfo(
            id="ollama-local",
            name="Ollama Local / Fine-Tuned Weights",
            kind="local_llm",
            available=bool(ollama_models),
            requires_trust=False,
            status=f"online ({len(ollama_models)} models)" if ollama_models else "offline",
            capabilities=["local_chat", "gguf_lora_weights", "offline_inference"],
            config_hint="Run `ollama serve` on 127.0.0.1:11434 and load Gemma 4 or Qwen2.5-Coder.",
        ),
        ConnectorInfo(
            id="mcp-2026-07-28",
            name="MCP 2026-07-28 Client (stdio + legacy fallback)",
            kind="mcp",
            available=True,
            requires_trust=True,
            status="trust_gated_ready",
            capabilities=["server/discover", "tools/list", "tools/call", "stateless_meta"],
            config_hint="Start daemon with --trust before attaching external stdio MCP servers.",
        ),
        ConnectorInfo(
            id="github-cli",
            name="GitHub Connector (gh CLI)",
            kind="builtin_cli",
            available=gh_ok,
            requires_trust=True,
            status="binary_ready" if gh_ok else "install_gh",
            capabilities=["repos", "prs", "issues", "actions"],
            config_hint="Install GitHub CLI (`gh`) and sign in locally.",
        ),
        ConnectorInfo(
            id="google-drive-cli",
            name="Google Drive Connector (read-only default)",
            kind="builtin_cli",
            available=gdrive_ok,
            requires_trust=True,
            status="binary_ready" if gdrive_ok else "optional_cli",
            capabilities=["list", "search", "download", "sync"],
            config_hint="Connect Google Drive CLI/plugin for live Drive sync.",
        ),
        ConnectorInfo(
            id="browser-dom-cdp",
            name="Browser DOM / Playwright Computer Use",
            kind="browser",
            available=pw_ok,
            requires_trust=True,
            status="playwright_ready" if pw_ok else "stdlib_fallback",
            capabilities=["open_url", "dom_inspect", "click_at", "screenshot"],
            config_hint="Install `pip install playwright && playwright install chromium` for full live DOM control.",
        ),
        ConnectorInfo(
            id="android-adb-termux",
            name="Android ADB & Termux Bridge",
            kind="builtin_cli",
            available=adb_ok or bool(shutil.which("termux-open-url")),
            requires_trust=True,
            status="ready" if (adb_ok or shutil.which("termux-open-url")) else "binary_missing",
            capabilities=["tap", "swipe", "text", "keyevent", "screencap", "open_url", "tts"],
            config_hint="Install `adb` on desktop or Termux:API on Android.",
        ),
    ]
    return [c.to_dict() for c in connectors]


def validate_plugin_manifest(manifest: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if not isinstance(manifest, dict):
        return ["manifest must be a JSON object"]
    for key in ("id", "name", "version", "description"):
        if not isinstance(manifest.get(key), str) or not str(manifest.get(key)).strip():
            errors.append(f"missing or empty required string field: {key}")
    perms = manifest.get("permissions", [])
    if not isinstance(perms, list):
        errors.append("permissions must be a list of strings")
    else:
        bad = [p for p in perms if p not in VALID_PERMISSIONS]
        if bad:
            errors.append(f"unknown permissions: {bad}")
    return errors


def discover_plugins(plugins_dir: Path) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    if not plugins_dir.is_dir():
        return results
    for manifest_path in sorted(plugins_dir.glob("*/plugin.json")):
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            results.append({"path": str(manifest_path), "valid": False, "errors": [str(exc)]})
            continue
        errors = validate_plugin_manifest(raw)
        results.append(
            {
                "path": str(manifest_path),
                "valid": len(errors) == 0,
                "errors": errors,
                "manifest": raw,
            }
        )
    return results
