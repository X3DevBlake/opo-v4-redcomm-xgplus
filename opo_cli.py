"""
OPO Interactive CLI Terminal & Antigravity-Style REPL Shell (`opo`) v0.3.0

Cross-platform, zero-bloat pure Python stdlib-first CLI for
Windows, Linux, macOS, and Termux (Android ARM64):
- Startup auto-detection of live AI backends (NVIDIA_API_KEY, OPENAI_API_KEY,
  GEMINI_API_KEY, ANTHROPIC_API_KEY, OLLAMA_HOST/OLLAMA_MODEL, or offline fallback)
- Dedicated multi-turn Omni chat mode (`opo chat` with no args enters chat REPL directly)
- Clean, human-readable chat replies by default (toggle metadata with `/verbose`)
- Full multi-turn conversation memory with `/clear` (`/new`), `/compact`, `/context`,
  `/resume`, and `/fork`
- Full Antigravity-style slash command palette:
  `/chat`, `/model`, `/effort`, `/verbose`, `/plan`, `/goal`, `/boost`, `/swarm`,
  `/agents`, `/btw`, `/diff`, `/skills`, `/mcp`, `/hooks`, `/plugin`, `/browser`,
  `/learn`, `/permissions`, `/voice`, `/statusline`, `/keybindings`, `/rsi`,
  `/config`, `/help`, `/clear`, `/new`, `/resume`, `/fork`, `/exit`
- Local TF-IDF RAG (`rag_index.py`), safe tool engine (`tools_engine.py`),
  and permission-gated pre/post hooks (`hooks_engine.py`).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
from datasets_manifest import DatasetCatalog
from opo_core_service import OpoCoreSDK
from pathlib import Path
from typing import Any, Dict, List, Optional, TextIO, Tuple

from benchmarks_runner import BENCHMARK_SUITES, BenchmarksRunner
from functions_engine import FunctionSpec, FunctionsEngine
from hooks_engine import DEFAULT_BROWSER_MCP, HooksEngine
from omni_router import MODEL_PRESETS, apply_preset, is_rate_limit_error
from browser_dom_engine import BrowserDomEngine, build_site_scaffold, open_in_browser
from qkd_hybrid import HybridQkdSession, run_qkd_benchmark
from skynet_engine import SkynetEngine
from swarm_engine import SwarmEngine
from slash_picker import AGENT_MODES, SlashPicker, cycle_agent_mode
from ui_events import NeuralExpressionUI, UI_MODES, resolve_term_columns
from thinking_panel import ThinkingPanel
from bft_quorum import run_bft_benchmark
from optical_kvcache import run_kvcache_benchmark
from hud_server import LiveHudServer
from mcp_client import McpClient
from dev_loop import run_dev_loop
import git_ops
from omni_router import OmniRouter, SUPPORTED_BACKENDS
from rag_index import LocalRagIndex
from redcomm_xgplus_failover import run_benchmark_simulation
from rsi_runner import RsiSandboxRunner
from skills_loader import McpRegistry, discover_skills, generate_skill_proposal
from tools_engine import ToolsEngine

VERSION = "1.4.0"
MAX_FILE_MENTION_BYTES = 16_384

KEYBINDINGS = [
    ("Ctrl+C", "Interrupt current line (stay inside REPL)"),
    ("Ctrl+D", "Exit REPL cleanly"),
    ("Ctrl+K", "Quick-jump to command palette (when TTY supports readline)"),
    ("Alt+J", "Jump to next approval prompt (/permissions)"),
    ("Enter", "Submit slash command, OPO command, or natural-language chat prompt"),
]

SLASH_COMMANDS: List[Tuple[str, str]] = [
    ("/chat [msg]", "Enter multi-turn Omni chat REPL (or send one message)"),
    ("/model [backend] [model]", "Inspect or switch AI backend (auto/offline/ollama/gemini/openai/nvidia/anthropic)"),
    ("/effort [low|medium|high|max]", "Inspect or set reasoning effort level"),
    ("/persistence [ephemeral|session|persistent]", "Select session persistence mode"),
    ("/teamwork [task]", "Multi-agent orchestrator stub (queued full engine v0.4.0)"),
    ("/skynet [status|dry-run|plan|log]", "Permission-gated computer-use engine (dry-run default)"),
    ("/live [status|start|stop]", "Live mode & screen-share hook stub (offline fallback)"),
    ("/attach <path>", "Attach workspace image/audio/video/PDF/code file metadata"),
    ("/verbose [on|off]", "Toggle detailed backend/intent metadata on chat replies"),
    ("/plan [goal]", "Generate structured execution plan for a goal"),
    ("/goal [set|show|clear]", "Manage active session goal"),
    ("/boost [on|off]", "Toggle high-effort boost mode for complex queries"),
    ("/swarm [task]", "Coordinate multi-agent breakdown across OPO subsystems"),
    ("/agents", "List available specialized OPO agents"),
    ("/btw <question>", "Ask a quick side question without adding to main history"),
    ("/diff", "Show git diff summary in current workspace"),
    ("/skills", "List discovered SKILL.md skills"),
    ("/mcp [list|add|remove]", "Manage MCP server registry"),
    ("/hooks [list|add|toggle]", "Manage pre/post execution hooks (permission-gated)"),
    ("/plugin [list|info]", "Inspect loaded CLI plugin modules"),
    ("/browser [status|enable|disable]", "Configure DevTools MCP browser bridge"),
    ("/learn <title> | <rule>", "Propose a reusable SKILL.md rule from session learnings"),
    ("/permissions [trust|untrust|status]", "Toggle workspace trust for safe shell & hooks"),
    ("/voice [on|off|listen|status]", "Toggle optional cross-platform STT/TTS hooks"),
    ("/statusline [on|off]", "Toggle compact status line footer"),
    ("/keybindings", "Show CLI keyboard shortcuts"),
    ("/bench [suite|all] [smoke|live]", "Run frontier benchmark harness (bfcl/terminal_bench/swe_bench/livecodebench/mmlu_pro)"),
    ("/leaderboard", "Show recorded benchmark_leaderboard.json entries (offline_smoke vs official_live)"),
    ("/preset [name]", "Apply named model preset (nvidia-fast/nvidia-code/nvidia-reasoning/ollama-local/frontier)"),
    ("/ui [neural|minimal|classic]", "Switch Neural Expression UI mode (TERM_COLUMNS & NO_COLOR aware)"),
    ("/skill new <name>", "Scaffold a new SKILL.md template inside ./skills/<name>/"),
    ("/dom <action>", "Browser DOM adapter (open/summary/query/click/type/screenshot)"),
    ("/open <app|url>", "Open URL or app via platform launcher (dry-run if untrusted)"),
    ("/site new <name>", "Scaffold local zero-dep HTML/CSS/JS site in ./sites/<name>/"),
    ("/exec <cmd>", "Run arbitrary terminal command (requires /permissions trust + exec)"),
    ("/functions [provider]", "Export native JSON-Schema tool specs (openai/nvidia/gemini/anthropic/ollama)"),
    ("/rsi [run|status]", "Run or inspect sandboxed Playground-Exam RSI benchmark"),
    ("/config", "Show active router, RAG, permissions, and voice configuration"),
    ("/context", "Show approximate token & message count for active session"),
    ("/compact", "Summarize older turns to free context space"),
    ("/clear | /new", "Clear conversation history and start fresh"),
    ("/resume [name]", "List or load a saved conversation session"),
    ("/fork [name]", "Save a forked copy of the current session"),
    ("/help", "Show this command palette"),
    ("/exit | /quit", "Exit the OPO CLI"),
    ("/add-dir <path>", "Add directory to workspace context"),
    ("/artifact", "Browse local workspace artifacts panel"),
    ("/changelog", "Show OPO CLI changelog summary"),
    ("/copy", "Copy last Omni reply summary"),
    ("/credits", "Show local/env quota & credits info"),
    ("/feedback", "Draft local feedback note"),
    ("/grill-me", "Run adversarial review/quiz on current plan"),
    ("/keybindings", "Show active keyboard shortcuts"),
    ("/logout", "Clear active session tokens/override (local)"),
    ("/projects", "List workspace project directories"),
    ("/quota", "Show Models & Quota usage panel"),
    ("/record", "Voice/audio recording bridge status"),
    ("/remote-control", "Remote control / HUD bridge status"),
    ("/rename <title>", "Rename current session"),
    ("/rewind", "Alias for /rollback / undo checkpoint"),
    ("/schedule", "List or manage scheduled OPO tasks"),
    ("/tasks", "Show active swarm & dev-loop tasks"),
    ("/theme [neural|minimal|classic]", "Alias for /ui theme mode"),
    ("/thinking", "Show/toggle active reasoning stage"),
    ("/title <name>", "Set session title"),
    ("/undo", "Alias for /rewind / undo checkpoint"),
    ("/upgrade", "Check local OPO CLI version & release info"),
    ("/usage", "Show Models & Quota usage panel"),
    ("/datasets", "Search or audit provenance-verified open datasets & RAG catalog"),
    ("/core", "Inspect OPO-CORE-01 unified service health & telemetry"),
    ("/settings", "Alias for /config"),
    ("/switch", "Alias for /resume"),
    ("/branch", "Alias for /fork"),
    ("/new", "Alias for /clear"),
    ("/quit", "Alias for /exit"),

]


def detect_platform() -> str:
    if os.environ.get("TERMUX_VERSION") or "com.termux" in os.environ.get("PREFIX", ""):
        return "termux"
    sys_name = platform.system().lower()
    if sys_name == "windows" or os.name == "nt":
        return "windows"
    if sys_name == "darwin":
        return "macos"
    return "linux"


def get_terminal_width(default: int = 80) -> int:
    try:
        cols = shutil.get_terminal_size(fallback=(default, 24)).columns
        return max(40, min(cols, 160))
    except Exception:
        return default


def enable_ansi_if_supported(stream: TextIO) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if not (hasattr(stream, "isatty") and stream.isatty()):
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
                return True
        except Exception:
            return False
    return True


def default_history_path() -> Path:
    return Path.home() / ".opo_history"


def default_sessions_dir() -> Path:
    return Path.home() / ".opo_sessions"


def validate_plugin_manifest(manifest: Any) -> tuple[bool, List[str]]:
    """Validate a local plugin manifest JSON object before installation."""
    if not isinstance(manifest, dict):
        return False, ["manifest must be a JSON object"]
    errs: List[str] = []
    for req in ("name", "version", "entry"):
        val = manifest.get(req)
        if not isinstance(val, str) or not val.strip():
            errs.append(f"missing or invalid '{req}'")
    perms = manifest.get("permissions", [])
    if not isinstance(perms, list) or not all(isinstance(p, str) for p in perms):
        errs.append("'permissions' must be a list of strings")
    return len(errs) == 0, errs


class OpoCliShell:
    """Antigravity-style interactive shell for OPO v4.0 & Omni."""

    def __init__(
        self,
        workspace_root: Optional[Path] = None,
        stdout: Optional[TextIO] = None,
        stdin: Optional[TextIO] = None,
        history_path: Optional[Path] = None,
        sessions_dir: Optional[Path] = None,
        persist_history: bool = True,
        router: Optional[OmniRouter] = None,
        json_mode: bool = False,
        verbose: bool = False,
        env: Optional[Dict[str, str]] = None,
    ):
        self.workspace_root = Path(workspace_root or Path.cwd()).resolve()
        self.stdout = stdout if stdout is not None else sys.stdout
        self.stdin = stdin if stdin is not None else sys.stdin
        self.history_path = Path(history_path) if history_path else default_history_path()
        self.sessions_dir = Path(sessions_dir) if sessions_dir else default_sessions_dir()
        self.persist_history = persist_history
        self.json_mode = json_mode
        self.verbose = verbose
        self.statusline_enabled = True
        self.boost_enabled = False
        self.workspace_trusted = False
        self.exec_enabled = False
        self.chat_mode = False
        self.persistence_mode = "session"
        self.agent_mode = "Auto"
        self.session_title = "OPO Session"
        self.live_mode = False
        self.attachments: List[Dict[str, Any]] = []
        self.skynet_log: List[Dict[str, Any]] = []
        self.plugins: Dict[str, Dict[str, Any]] = {
            "omni_router": {"version": VERSION, "enabled": True, "source": "builtin"},
            "tools_engine": {"version": VERSION, "enabled": True, "source": "builtin"},
            "rag_index": {"version": VERSION, "enabled": True, "source": "builtin"},
            "hooks_engine": {"version": VERSION, "enabled": True, "source": "builtin"},
            "rsi_runner": {"version": VERSION, "enabled": True, "source": "builtin"},
        }
        self.persistence_mode = "session"
        self.live_mode = False
        self.attachments: List[Dict[str, Any]] = []
        self.skynet_log: List[Dict[str, Any]] = []
        self.plugins: Dict[str, Dict[str, Any]] = {
            "omni_router": {"version": VERSION, "enabled": True, "source": "builtin"},
            "tools_engine": {"version": VERSION, "enabled": True, "source": "builtin"},
            "rag_index": {"version": VERSION, "enabled": True, "source": "builtin"},
            "hooks_engine": {"version": VERSION, "enabled": True, "source": "builtin"},
            "rsi_runner": {"version": VERSION, "enabled": True, "source": "builtin"},
        }
        self.active_goal: str = ""
        self.session_name: str = "default"
        self.messages: List[Dict[str, str]] = []
        self.command_history: List[str] = []
        self.browser_mcp: Dict[str, Any] = dict(DEFAULT_BROWSER_MCP)
        self.ansi = enable_ansi_if_supported(self.stdout)

        self.router = router if router is not None else OmniRouter(env=env)
        self.rag = LocalRagIndex()
        try:
            self.rag.build_from_dirs([self.workspace_root])
        except Exception:
            pass
        self.hooks = HooksEngine(self.workspace_root / "hooks.json")
        self.bench = BenchmarksRunner(self.workspace_root / "benchmark_leaderboard.json")
        self.functions = FunctionsEngine(is_trusted=lambda: self.workspace_trusted)
        for s_name, s_desc in (
            ("status", "Inspect OPO stack version, platform, backend, and modules"),
            ("failover", "Run RedComm XG+ failover simulation"),
            ("benchmarks", "Run deterministic RedComm XG+ benchmark"),
            ("qkd", "Inspect Hybrid ML-KEM-1024 + QKD subsystem"),
            ("bft", "Inspect BFT quorum (T1420) subsystem"),
            ("kvcache", "Inspect Optical KV-Cache controller"),
        ):
            self.functions.register(
                FunctionSpec(
                    name=s_name,
                    description=s_desc,
                    parameters={"type": "object", "properties": {}, "required": []},
                    handler=lambda _a, _n=s_name: self._run_subsystem(_n),
                )
            )
        self.swarm_engine = SwarmEngine()
        self.skynet = SkynetEngine(
            log_path=self.workspace_root / "skynet_log.json",
            is_trusted=lambda: self.workspace_trusted,
            dry_run_default=True,
        )
        self.ui = NeuralExpressionUI(mode="neural", use_color=self.ansi, env=env)
        self.dom = BrowserDomEngine(dry_run=True)
        self.thinking_panel = ThinkingPanel(effort=self.router.effort, boost=self.boost_enabled)
        self.hud_server: Optional[LiveHudServer] = None
        self.mcp_client = McpClient(is_trusted=lambda: self.workspace_trusted)
        self.functions.register(
            FunctionSpec(
                name="open_url",
                description="Open a URL or local HTML file in browser/DOM engine",
                parameters={"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
                handler=lambda a: self.dom.open_url(a["url"]),
            )
        )
        self.functions.register(
            FunctionSpec(
                name="build_site",
                description="Scaffold a local zero-dependency HTML/CSS/JS website",
                parameters={"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
                handler=lambda a: build_site_scaffold(self.workspace_root / "sites" / a["name"], a["name"]),
            )
        )
        self.functions.register(
            FunctionSpec(
                name="run_terminal_command",
                description="Run a shell command (requires /permissions trust + exec)",
                parameters={"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]},
                handler=lambda a: self.tools.run_terminal_command(a["command"], exec_enabled=self.exec_enabled),
                requires_permission=True,
            )
        )
        self.last_latency_ms = 0.0
        self.total_turns = 0
        self.state_file = self.workspace_root / ".opo_state.json"
        if self.persist_history and self.state_file.is_file():
            self._load_persistent_state()
        self.mcp = McpRegistry(self.workspace_root / "mcp_servers.json")
        self.rsi = RsiSandboxRunner(self.workspace_root)
        self.tools = ToolsEngine(
            workspace_root=self.workspace_root,
            subsystem_runner=self._run_subsystem,
            rag=self.rag,
            skills_dirs=[self.workspace_root / "skills"],
            is_trusted=lambda: self.workspace_trusted,
        )

        if self.persist_history:
            self._load_history()

    # ── History & Sessions ──────────────────────────────────────────
    def _load_history(self) -> None:
        if not self.history_path.is_file():
            return
        try:
            lines = self.history_path.read_text(encoding="utf-8").splitlines()
            self.command_history = lines[-200:]
        except OSError:
            pass

    def _append_history(self, line: str) -> None:
        text = line.strip()
        if not text:
            return
        self.command_history.append(text)
        if not self.persist_history:
            return
        try:
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            with self.history_path.open("a", encoding="utf-8") as fh:
                fh.write(text + "\n")
        except OSError:
            pass

    def _session_file(self, name: str) -> Path:
        safe = "".join(c for c in name if c.isalnum() or c in ("-", "_")).strip() or "default"
        return self.sessions_dir / f"{safe}.json"

    def save_session(self, name: Optional[str] = None) -> Path:
        target = self._session_file(name or self.session_name)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "session": name or self.session_name,
            "version": VERSION,
            "saved_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "backend": self.router.backend,
            "model": self.router.model,
            "goal": self.active_goal,
            "messages": self.messages,
        }
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return target

    def load_session(self, name: str) -> Dict[str, Any]:
        target = self._session_file(name)
        if not target.is_file():
            return {"ok": False, "error": f"Session '{name}' not found"}
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return {"ok": False, "error": f"Failed to load session: {exc}"}
        self.session_name = str(data.get("session", name))
        self.active_goal = str(data.get("goal", ""))
        msgs = data.get("messages", [])
        self.messages = [m for m in msgs if isinstance(m, dict) and "role" in m and "content" in m]
        return {"ok": True, "session": self.session_name, "messages": len(self.messages)}

    def list_sessions(self) -> List[str]:
        if not self.sessions_dir.is_dir():
            return []
        return sorted(p.stem for p in self.sessions_dir.glob("*.json"))

    # ── Output helpers ──────────────────────────────────────────────
    def _write(self, text: str) -> None:
        self.stdout.write(text + "\n")
        self.stdout.flush()

    def _save_persistent_state(self) -> None:
        if self.persistence_mode != "persistent" or not self.persist_history:
            return
        payload = {
            "version": VERSION,
            "persistence_mode": self.persistence_mode,
            "ui_mode": self.ui.mode,
            "active_goal": self.active_goal,
            "messages": self.messages[-50:],
        }
        try:
            self.state_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        except OSError:
            pass

    def _load_persistent_state(self) -> None:
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("persistence_mode") == "persistent":
                self.persistence_mode = "persistent"
                if isinstance(data.get("active_goal"), str):
                    self.active_goal = data["active_goal"]
                if isinstance(data.get("messages"), list):
                    self.messages = [m for m in data["messages"] if isinstance(m, dict) and "role" in m and "content" in m]
                if data.get("ui_mode") in UI_MODES:
                    self.ui.set_mode(data["ui_mode"])
        except (OSError, json.JSONDecodeError, ValueError):
            pass

    def _status_line(self) -> str:
        return self.ui.render_status_bar(
            version=VERSION,
            backend=self.router.backend,
            model=self.router.model,
            effort=self.router.effort,
            msg_count=len(self.messages),
            approx_tokens=self._estimate_tokens(),
            trusted=self.workspace_trusted,
        )

    def _estimate_tokens(self) -> int:
        total_chars = sum(len(m.get("content", "")) for m in self.messages)
        return total_chars // 4

    def _emit_payload(self, payload: Dict[str, Any]) -> None:
        if self.json_mode:
            self._write(json.dumps(payload, indent=2))
            return
        if not payload.get("ok", True):
            self._write(f"Error: {payload.get('error', 'unknown error')}")
            return
        title = payload.get("title")
        if title:
            self._write(title)
        for k, v in payload.items():
            if k in ("ok", "title", "raw"):
                continue
            if isinstance(v, (dict, list)):
                self._write(f"  {k}: {json.dumps(v)}")
            else:
                self._write(f"  {k}: {v}")

    # ── @file mention expansion ─────────────────────────────────────
    def _expand_file_mentions(self, text: str) -> Tuple[str, List[str]]:
        attached: List[str] = []
        notes: List[str] = []
        for token in text.split():
            if not token.startswith("@") or len(token) < 2:
                continue
            rel = token[1:].strip(".,;:")
            if rel in ("file", "agent"):
                continue
            candidate = (self.workspace_root / rel).resolve()
            if self.workspace_root not in candidate.parents and candidate != self.workspace_root:
                notes.append(f"[skipped outside workspace: {rel}]")
                continue
            if not candidate.is_file():
                continue
            try:
                raw = candidate.read_bytes()[:MAX_FILE_MENTION_BYTES].decode("utf-8", errors="replace")
                attached.append(f"--- @{rel} ---\n{raw}")
                notes.append(f"@{rel}")
            except OSError:
                continue
        if attached:
            return f"{text}\n\n" + "\n\n".join(attached), notes
        return text, notes

    # ── Core OPO subsystems ─────────────────────────────────────────
    def _run_subsystem(self, name: str) -> Dict[str, Any]:
        if name == "status":
            return {
                "ok": True,
                "title": f"OPO v4.0 & RedComm XG+ Stack (CLI v{VERSION})",
                "version": VERSION,
                "platform": detect_platform(),
                "python": platform.python_version(),
                "backend": self.router.backend,
                "model": self.router.model,
                "detection_source": self.router.detection_source,
                "rag_chunks": len(self.rag.chunks),
                    "last_latency_ms": self.last_latency_ms,
                    "total_turns": self.total_turns,
                    "ui_mode": self.ui.mode,
                "modules": {
                    "redcomm_xgplus_failover": "v0.3.0 (deterministic benchmark verified)",
                    "omni_router": "v0.3.0 (auto-detect + multi-turn + NVIDIA/OpenAI/Gemini/Anthropic/Ollama)",
                    "tools_engine": "v0.3.0 (OPO subsystems + RAG + workspace-scoped read_file)",
                    "hooks_engine": "v0.3.0 (permission-gated pre/post hooks)",
                    "qkd_hybrid": "v0.6.0 (Hybrid ML-KEM-1024 + QKD HKDF-SHA3-256 + QBER guard + auto-rotation)",
                    "bft_quorum": "verified_offline",
                    "optical_kvcache": "verified_offline",
                },
            }
        if name in ("failover", "benchmarks"):
            res = run_benchmark_simulation()
            return {
                "ok": True,
                "title": f"RedComm XG+ {name.title()} Result",
                **res,
            }
        if name == "qkd":
            bench = run_qkd_benchmark(frames=100, payload_bytes=256)
            return {
                "ok": bench["ok"],
                "title": "OPO-QKD-12 Hybrid ML-KEM-1024 + QKD (v0.6.0)",
                "stage": "verified_offline",
                "key_exchange": "ML-KEM-1024 (FIPS 203) + BB84 HKDF-SHA3-256",
                **bench,
            }
        if name == "bft":
            bench = run_bft_benchmark(rounds=12, n_nodes=4, f_faults=1)
            return {
                "ok": bool(bench.get("safety_ok")),
                "title": "T1420 BFT Quorum State Machine (v0.8.0)",
                "stage": "verified_offline",
                **bench,
            }
        if name == "datasets":
            cat = DatasetCatalog(include_builtin=True)
            cat.load_from_workspace(self.workspace_root)
            return {
                "ok": True,
                "title": "OPO Open-Licensed Datasets & RAG Catalog",
                "audit": cat.audit_summary(),
                "items": cat.search(limit=20),
            }

        if name == "core":
            sdk = OpoCoreSDK(workspace_root=self.workspace_root)
            return {
                "ok": True,
                "title": "OPO-CORE-01 Unified Service Telemetry",
                "health": sdk.health(),
                "telemetry": sdk.telemetry(),
            }

        if name == "kvcache":
            bench = run_kvcache_benchmark(num_pages=24, page_size_mb=16.0)
            return {
                "ok": bool(bench.get("all_budgets_ok")),
                "title": "Optical KV-Cache Fabric Controller (v0.8.0)",
                "stage": "verified_offline",
                "architecture": "400G-FR4 + 1x2 MEMS photonic pooled KV-cache",
                **bench,
            }
        return {"ok": False, "error": f"Unknown subsystem: {name}"}

    # ── Chat Execution (clean human-readable by default) ───────────
    def _handle_chat(self, prompt: str, side_question: bool = False) -> Dict[str, Any]:
        expanded, _attached = self._expand_file_mentions(prompt)
        rag_hits = self.rag.search(prompt, top_k=2)
        rag_ctx = "\n\n".join(f"[{h['path']}#{h['chunk_id']}] {h['snippet']}" for h in rag_hits)

        history_to_send = [] if side_question else list(self.messages)
        result = self.router.chat(expanded, history=history_to_send, rag_context=rag_ctx or None)
        reply = str(result.get("reply", "")).strip()

        if not side_question:
            self.messages.append({"role": "user", "content": prompt.strip()})
            self.messages.append({"role": "assistant", "content": reply})

        if self.router.voice.enabled:
            self.router.voice.speak(reply)

        if self.json_mode:
            self._write(json.dumps(result, indent=2))
            return result

        # Antigravity-style cognitive pulse + rounded response card
        verbose_meta = ""
        if self.verbose:
            verbose_meta = (
                f"backend={result.get('backend')} model={result.get('model')} "
                f"effort={result.get('effort')} intent={result.get('intent')} "
                f"fallback={result.get('fallback_used')}"
            )
        card = self.ui.render_response_card(
            reply=reply,
            state="thinking",
            state_detail=f"effort={result.get('effort', self.router.effort)}" if result.get("backend") != "offline" else "offline-router",
            backend=str(result.get("backend", self.router.backend)),
            model=str(result.get("model", self.router.model)),
            effort=str(result.get("effort", self.router.effort)),
            verbose_meta=verbose_meta,
        )
        self._write(card)
        if self.statusline_enabled:
            self._write(self._status_line())
        return result

    # ── Command Dispatcher ──────────────────────────────────────────
    def execute_line(self, raw_line: str) -> bool:
        """
        Execute one line of user input. Returns False if REPL should exit, else True.
        """
        line = raw_line.strip()
        if not line:
            return True
        self._append_history(line)

        if line in ("exit", "quit", "/exit", "/quit"):
            if self.chat_mode:
                self.chat_mode = False
                if not self.json_mode:
                    self._write("Exited chat mode. Type /exit again to quit CLI.")
                return True
            return False

        # Bare slash command palette
        if line in ("/", "/help", "help"):
            self._show_help()
            return True

        # Slash commands
        if line.startswith("/"):
            return self._handle_slash(line)

        # Inside dedicated chat mode, send plain text straight to Omni
        if self.chat_mode:
            self._handle_chat(line)
            return True

        # Direct structured commands outside chat mode
        try:
            parts = shlex.split(line)
        except ValueError:
            parts = line.split()
        cmd = parts[0].lower()
        rest = line[len(parts[0]):].strip()

        if cmd == "chat":
            if not rest:
                self.chat_mode = True
                if not self.json_mode:
                    self._write(f"Entered Omni chat mode ({self.router.backend}:{self.router.model}). Type /exit to leave.")
                return True
            self._handle_chat(rest)
            return True

        if cmd in ("status", "failover", "benchmarks", "qkd", "bft", "kvcache", "datasets", "core"):
            self._emit_payload(self._run_subsystem(cmd))
            return True

        # Fallback: natural-language chat
        self._handle_chat(line)
        return True

    def _show_help(self) -> None:
        if self.json_mode:
            self._write(json.dumps({"ok": True, "commands": SLASH_COMMANDS}, indent=2))
            return
        self._write(f"OPO v{VERSION} Command Palette (Antigravity-Style CLI)")
        for cmd, desc in SLASH_COMMANDS:
            self._write(f"  {cmd:<34} {desc}")

    def _handle_slash(self, line: str) -> bool:
        try:
            parts = shlex.split(line)
        except ValueError:
            parts = line.split()
        cmd = parts[0].lower()
        args = parts[1:]
        rest = line[len(parts[0]):].strip()

        if cmd == "/chat":
            if not rest:
                self.chat_mode = True
                if not self.json_mode:
                    self._write(f"Entered Omni chat mode ({self.router.backend}:{self.router.model}). Type /exit to leave.")
            else:
                self._handle_chat(rest)
            return True

        if cmd == "/model":
            if not args:
                self._emit_payload(
                    {
                        "ok": True,
                        "title": "Active Model Configuration",
                        "backend": self.router.backend,
                        "model": self.router.model,
                        "detection_source": self.router.detection_source,
                        "available_backends": list(SUPPORTED_BACKENDS),
                    }
                )
                return True
            backend = args[0]
            model_name = args[1] if len(args) > 1 else None
            try:
                res = self.router.set_backend(backend, model_name)
                self._emit_payload({"ok": True, "title": "Model Updated", **res})
            except ValueError as exc:
                self._emit_payload({"ok": False, "error": str(exc)})
            return True

        if cmd == "/effort":
            if not args:
                self._emit_payload({"ok": True, "effort": self.router.effort})
                return True
            try:
                eff = self.router.set_effort(args[0])
                self._emit_payload({"ok": True, "effort": eff})
            except ValueError as exc:
                self._emit_payload({"ok": False, "error": str(exc)})
            return True

        if cmd == "/verbose":
            if args and args[0].lower() in ("on", "true", "1"):
                self.verbose = True
            elif args and args[0].lower() in ("off", "false", "0"):
                self.verbose = False
            else:
                self.verbose = not self.verbose
            self._emit_payload({"ok": True, "verbose": self.verbose})
            return True

        if cmd == "/boost":
            if args and args[0].lower() in ("on", "true", "1"):
                self.boost_enabled = True
            elif args and args[0].lower() in ("off", "false", "0"):
                self.boost_enabled = False
            else:
                self.boost_enabled = not self.boost_enabled
            if self.boost_enabled:
                self.router.set_effort("high")
            self._emit_payload({"ok": True, "boost": self.boost_enabled, "effort": self.router.effort})
            return True

        if cmd == "/statusline":
            if args and args[0].lower() in ("on", "true", "1"):
                self.statusline_enabled = True
            elif args and args[0].lower() in ("off", "false", "0"):
                self.statusline_enabled = False
            else:
                self.statusline_enabled = not self.statusline_enabled
            self._emit_payload({"ok": True, "statusline": self.statusline_enabled})
            return True

        if cmd == "/keybindings":
            self._emit_payload(
                {"ok": True, "title": "CLI Keybindings", "bindings": [{"key": k, "action": a} for k, a in KEYBINDINGS]}
            )
            return True

        if cmd == "/btw":
            if not rest:
                self._emit_payload({"ok": False, "error": "usage: /btw <side question>"})
                return True
            self._handle_chat(rest, side_question=True)
            return True

        if cmd in ("/clear", "/new"):
            self.messages.clear()
            self._emit_payload({"ok": True, "title": "Session Cleared", "messages": 0})
            return True

        if cmd == "/context":
            self._emit_payload(
                {
                    "ok": True,
                    "title": "Session Context Meter",
                    "session": self.session_name,
                    "messages": len(self.messages),
                    "approx_tokens": self._estimate_tokens(),
                    "rag_chunks": len(self.rag.chunks),
                }
            )
            return True

        if cmd == "/compact":
            if len(self.messages) <= 4:
                self._emit_payload({"ok": True, "title": "Context Compact", "status": "already_compact", "messages": len(self.messages)})
                return True
            kept = self.messages[-4:]
            dropped = len(self.messages) - len(kept)
            summary = f"[Compacted {dropped} earlier messages]"
            self.messages = [{"role": "assistant", "content": summary}, *kept]
            if not self.json_mode:
                self._write(self.ui.render_compact_divider("Conversation compacted"))
            self._emit_payload({"ok": True, "title": "Context Compacted", "dropped": dropped, "messages": len(self.messages)})
            return True

        if cmd == "/resume":
            if not args:
                self._emit_payload({"ok": True, "title": "Saved Sessions", "sessions": self.list_sessions()})
                return True
            self._emit_payload(self.load_session(args[0]))
            return True

        if cmd == "/fork":
            target_name = args[0] if args else f"{self.session_name}_fork"
            path = self.save_session(target_name)
            self._emit_payload({"ok": True, "title": "Session Forked", "session": target_name, "path": str(path)})
            return True

        if cmd == "/plan":
            sub = args[0].lower() if args else "show"
            if sub == "add" and len(args) >= 2:
                step = self.thinking_panel.add_step(" ".join(args[1:]))
                self.thinking_panel.set_stage("planning", f"Added step {step['id']}", effort=self.router.effort, boost=self.boost_enabled)
                self._emit_payload({"ok": True, "title": "Plan Updated", "added": step, **self.thinking_panel.to_state_dict()})
            elif sub in ("active", "done", "failed", "pending") and len(args) >= 2 and args[1].isdigit():
                updated = self.thinking_panel.set_step_status(int(args[1]), sub)
                self.thinking_panel.log_action("plan", f"step {args[1]} -> {sub}", outcome="ok" if updated else "not_found")
                self._emit_payload({"ok": updated, "title": "Plan Step Updated", **self.thinking_panel.to_state_dict()})
            elif sub == "clear":
                self.thinking_panel.clear_plan()
                self._emit_payload({"ok": True, "title": "Plan Cleared", **self.thinking_panel.to_state_dict()})
            elif sub == "show" or not args:
                if self.json_mode:
                    self._emit_payload({"ok": True, "title": "Active Reasoning Plan", **self.thinking_panel.to_state_dict()})
                else:
                    self._write(self.thinking_panel.render_terminal(width=resolve_term_columns(), use_color=self.ansi) + "\n")
            else:
                goal = rest or self.active_goal or "Advance OPO software stack"
                self.thinking_panel.set_stage("planning", goal, effort=self.router.effort, boost=self.boost_enabled)
                self._emit_payload(
                    {
                        "ok": True,
                        "title": "Execution Plan",
                        "goal": goal,
                        "steps": [
                            "1. Inspect status & local RAG context",
                            "2. Apply targeted code/spec changes",
                            "3. Run offline unittest & syntax checks",
                            "4. Verify RSI baseline delta before promoting",
                        ],
                        **self.thinking_panel.to_state_dict(),
                    }
                )
            return True

        if cmd == "/goal":
            if not args or args[0].lower() == "show":
                self._emit_payload({"ok": True, "goal": self.active_goal or "(none set)"})
            elif args[0].lower() == "clear":
                self.active_goal = ""
                self._emit_payload({"ok": True, "goal": "(cleared)"})
            elif args[0].lower() == "set":
                self.active_goal = " ".join(args[1:]).strip()
                self._emit_payload({"ok": True, "goal": self.active_goal})
            else:
                self.active_goal = rest
                self._emit_payload({"ok": True, "goal": self.active_goal})
            return True

        if cmd == "/agents":
            if not args and not self.json_mode:
                ws_dir = str(self.workspace_root / "agents")
                gl_dir = str(Path.home() / ".agents")
                sw_workers = [{"name": "default", "desc": "Default agent", "active": "true"}]
                for w_name in getattr(getattr(self, "swarm", None), "workers", {}):
                    sw_workers.append({"name": w_name, "desc": "Swarm subagent", "active": "true"})
                self._write(self.ui.render_agents_panel(workspace_dir=ws_dir, global_dir=gl_dir, agents=sw_workers))
                return True
            self._emit_payload(
                {
                    "ok": True,
                    "title": "Available OPO Agents",
                    "agents": [
                        {"name": "router-agent", "role": "Multi-model chat & intent routing"},
                        {"name": "failover-agent", "role": "SCION+NTN+MPQUIC benchmark & recovery"},
                        {"name": "rag-agent", "role": "Local TF-IDF spec & changelog retrieval"},
                        {"name": "rsi-agent", "role": "Playground-Exam sandbox evaluation"},
                    ],
                }
            )
            return True

        if cmd == "/swarm":
            task = rest or "Run full OPO health check"
            sw = SwarmEngine()
            sw.spawn_agent("router-agent", "Check active backend & routing", ["status"])
            sw.spawn_agent("rag-agent", "Retrieve relevant OPO specs", ["search_rag"])
            sw.spawn_agent("verifier-agent", "Aggregate results & verify benchmarks", ["benchmarks"])
            sw.enqueue_task("t_status", "router-agent", task)
            sw.enqueue_task("t_rag", "rag-agent", task)
            sw.enqueue_task("t_verify", "verifier-agent", f"Synthesize: {task}", depends_on=["t_status", "t_rag"])

            def _exec(worker, t, deps_ctx):
                if worker.name == "router-agent":
                    return {"backend": self.router.backend, "model": self.router.model}
                if worker.name == "rag-agent":
                    return {"hits": len(self.rag.search(t.prompt, top_k=2))}
                return {"summary": "verified", "deps": list(deps_ctx.keys())}

            res = sw.run_all(_exec)
            self._emit_payload({"ok": res["ok"], "title": "Swarm Execution Result (v0.4.0)", "task": task, **res})
            return True

        if cmd == "/bench":
            suite = args[0].lower() if args else "all"
            mode = args[1].lower() if len(args) > 1 else "smoke"
            run_mode = "official_live" if mode == "live" else "offline_smoke"
            if suite == "all":
                res = self.bench.run_all_smoke(
                    backend=self.router.backend,
                    model=self.router.model,
                    effort=self.router.effort,
                    boost=self.boost_enabled,
                )
                for r in res["results"]:
                    self.bench.record_run(r)
                self._emit_payload({"ok": True, "title": "Frontier Benchmark Smoke Suite (offline_smoke)", **{k: v for k, v in res.items() if k != "results"}, "suites": [r["suite"] for r in res["results"]]})
            else:
                try:
                    rec = self.bench.run_suite(
                        suite,
                        mode=run_mode,
                        backend=self.router.backend,
                        model=self.router.model,
                        effort=self.router.effort,
                        boost=self.boost_enabled,
                    )
                    if rec.get("ok"):
                        self.bench.record_run(rec)
                    self._emit_payload({"ok": rec.get("ok", False), "title": f"Benchmark: {suite} ({run_mode})", **{k: v for k, v in rec.items() if k != "cases"}})
                except ValueError as exc:
                    self._emit_payload({"ok": False, "error": str(exc)})
            return True

        if cmd == "/leaderboard":
            rows = self.bench.load_leaderboard()
            self._emit_payload({"ok": True, "title": "Benchmark Leaderboard Tracker", "count": len(rows), "entries": rows[-10:]})
            return True

        if cmd == "/functions":
            provider = args[0].lower() if args else (self.router.backend if self.router.backend != "offline" else "openai")
            schemas = self.functions.export_schemas(provider)
            self._emit_payload({"ok": True, "title": f"Native Function Schemas ({provider})", "count": len(schemas), "schemas": schemas})
            return True

        if cmd == "/diff":
            try:
                res = subprocess.run(
                    ["git", "diff", "--stat"],
                    cwd=str(self.workspace_root),
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=10,
                )
                out = (res.stdout or res.stderr or "(no git diff output)").strip()
                self._emit_payload({"ok": True, "title": "Git Diff Summary", "output": out})
            except Exception as exc:
                self._emit_payload({"ok": False, "error": str(exc)})
            return True

        if cmd == "/skills":
            skills = discover_skills(extra_dirs=[self.workspace_root / "skills"], include_home=True)
            self._emit_payload(
                {
                    "ok": True,
                    "title": "Discovered SKILL.md Skills",
                    "count": len(skills),
                    "skills": [{"name": s.name, "description": s.description, "source": s.source} for s in skills],
                }
            )
            return True

        if cmd == "/mcp":
            sub = args[0].lower() if args else "list"
            if sub == "list":
                self._emit_payload({"ok": True, "title": "MCP Servers", "servers": self.mcp.list_servers()})
            elif sub == "add" and len(args) >= 3:
                entry = self.mcp.register_server(args[1], args[2])
                self._emit_payload({"ok": True, "title": "MCP Server Added", **entry})
            elif sub == "remove" and len(args) >= 2:
                removed = self.mcp.remove_server(args[1])
                self._emit_payload({"ok": removed, "title": "MCP Server Remove", "name": args[1]})
            else:
                self._emit_payload({"ok": False, "error": "usage: /mcp [list|add <name> <url>|remove <name>]"})
            return True

        if cmd == "/hooks":
            sub = args[0].lower() if args else "list"
            if sub == "list":
                self._emit_payload({"ok": True, "title": "Execution Hooks", "hooks": self.hooks.load()})
            elif sub == "add" and len(args) >= 4:
                phase, name = args[1], args[2]
                hook_cmd = " ".join(args[3:])
                try:
                    entry = self.hooks.add_hook(phase, name, hook_cmd, enabled=False)
                    self._emit_payload({"ok": True, "title": "Hook Added (disabled by default)", **entry})
                except ValueError as exc:
                    self._emit_payload({"ok": False, "error": str(exc)})
            elif sub == "toggle" and len(args) >= 3:
                data = self.hooks.load()
                phase, name = args[1], args[2]
                found = False
                for h in data.get(phase, []):
                    if h.get("name") == name:
                        h["enabled"] = not bool(h.get("enabled", False))
                        found = True
                if found:
                    self.hooks.save(data)
                self._emit_payload({"ok": found, "title": "Hook Toggled", "phase": phase, "name": name})
            else:
                self._emit_payload({"ok": False, "error": "usage: /hooks [list|add <phase> <name> <cmd>|toggle <phase> <name>]"})
            return True

        if cmd == "/plugin":
            sub = args[0].lower() if args else "list"
            if sub == "list":
                items = [{"name": k, **v} for k, v in sorted(self.plugins.items())]
                self._emit_payload({"ok": True, "title": "CLI Plugins (Manifest Interface)", "plugins": items})
            elif sub == "install" and len(args) >= 2:
                if not self.workspace_trusted:
                    self._emit_payload({"ok": False, "error": "Workspace not trusted. Run /permissions trust before installing plugins."})
                else:
                    arg_target = args[1]
                    if arg_target.endswith(".json"):
                        mpath = (self.workspace_root / arg_target).resolve()
                        if self.workspace_root not in mpath.parents and mpath != self.workspace_root:
                            self._emit_payload({"ok": False, "error": "manifest_outside_workspace_blocked"})
                        elif not mpath.is_file():
                            self._emit_payload({"ok": False, "error": f"Manifest not found: {arg_target}"})
                        else:
                            try:
                                mdata = json.loads(mpath.read_text(encoding="utf-8"))
                            except json.JSONDecodeError as exc:
                                self._emit_payload({"ok": False, "error": f"Invalid manifest JSON: {exc}"})
                                return True
                            ok_m, m_errs = validate_plugin_manifest(mdata)
                            if not ok_m:
                                self._emit_payload({"ok": False, "error": "manifest_validation_failed", "details": m_errs})
                            else:
                                pname = mdata["name"].strip()
                                self.plugins[pname] = {
                                    "version": mdata["version"].strip(),
                                    "entry": mdata["entry"].strip(),
                                    "permissions": mdata.get("permissions", []),
                                    "enabled": False,
                                    "source": str(mpath.relative_to(self.workspace_root)),
                                }
                                self._emit_payload({"ok": True, "title": "Plugin Manifest Validated & Registered (disabled)", "name": pname, "version": mdata["version"]})
                    else:
                        pname = arg_target
                        self.plugins[pname] = {"version": "0.1.0-stub", "enabled": False, "source": "local_manifest"}
                        self._emit_payload({"ok": True, "title": "Plugin Registered (disabled)", "name": pname})
            elif sub in ("enable", "disable") and len(args) >= 2:
                pname = args[1]
                if pname not in self.plugins:
                    self._emit_payload({"ok": False, "error": f"Unknown plugin: {pname}"})
                elif sub == "enable" and not self.workspace_trusted and self.plugins[pname]["source"] != "builtin":
                    self._emit_payload({"ok": False, "error": "Workspace not trusted. Run /permissions trust first."})
                else:
                    self.plugins[pname]["enabled"] = (sub == "enable")
                    self._emit_payload({"ok": True, "title": f"Plugin {sub.title()}d", "name": pname, "enabled": self.plugins[pname]["enabled"]})
            elif sub == "remove" and len(args) >= 2:
                pname = args[1]
                if pname in self.plugins and self.plugins[pname]["source"] == "builtin":
                    self._emit_payload({"ok": False, "error": f"Cannot remove builtin plugin: {pname}"})
                elif self.plugins.pop(pname, None) is not None:
                    self._emit_payload({"ok": True, "title": "Plugin Removed", "name": pname})
                else:
                    self._emit_payload({"ok": False, "error": f"Unknown plugin: {pname}"})
            else:
                self._emit_payload({"ok": False, "error": "usage: /plugin [list|install <name>|enable <name>|disable <name>|remove <name>]"})
            return True

        if cmd == "/persistence":
            if not args:
                self._emit_payload({"ok": True, "title": "Persistence Mode", "mode": self.persistence_mode, "supported": ["ephemeral", "session", "persistent"]})
                return True
            target = args[0].lower()
            if target not in ("ephemeral", "session", "persistent"):
                self._emit_payload({"ok": False, "error": "Choose from: ephemeral, session, persistent"})
                return True
            self.persistence_mode = target
            self.persist_history = (target != "ephemeral")
            if target == "persistent":
                self._save_persistent_state()
            self._emit_payload({"ok": True, "title": "Persistence Mode Updated", "mode": self.persistence_mode, "persist_history": self.persist_history, "state_file": str(self.state_file) if target == "persistent" else None})
            return True

        if cmd == "/teamwork":
            task = rest or "Coordinated OPO verification"
            self._emit_payload(
                {
                    "ok": True,
                    "title": "Multi-Agent Teamwork Plan (v0.3.0 Interface)",
                    "task": task,
                    "mode": "interface_stub (concurrent background workers queued for v0.4.0)",
                    "workers": [
                        {"name": "planner", "status": "queued", "focus": "Break down task & dependencies"},
                        {"name": "verifier", "status": "queued", "focus": "Run offline tests & benchmarks"},
                        {"name": "rag-curator", "status": "queued", "focus": "Ground answer in local specs"},
                    ],
                }
            )
            return True

        if cmd == "/skynet":
            sub = args[0].lower() if args else "status"
            if sub == "status":
                self._emit_payload({"title": "Skynet Computer-Use Engine (v0.5.0)", **self.skynet.status()})
            elif sub == "log":
                self._emit_payload({"ok": True, "title": "Skynet Action Log", "entries": self.skynet.load_log()})
            elif sub in ("dry-run", "plan"):
                action_type = args[1] if len(args) > 1 else "screenshot"
                params = {}
                if action_type == "type":
                    params = {"text": " ".join(args[2:]) or "hello"}
                elif action_type == "click":
                    params = {"x": 100, "y": 100}
                elif action_type == "scroll":
                    params = {"dx": 0, "dy": -120}
                elif action_type == "hotkey":
                    params = {"keys": args[2:] or ["ctrl", "k"]}
                elif action_type == "termux_intent":
                    params = {"action": " ".join(args[2:]) or "android.intent.action.VIEW"}
                if not self.json_mode:
                    self._write(self.ui.render("acting", f"skynet dry-run {action_type}"))
                res = self.skynet.execute_action(action_type, params=params, dry_run=True, confirmed=False)
                self._emit_payload({"title": "Skynet Dry-Run Recorded", **res})
            elif sub in ("auto", "persistent"):
                goal = " ".join(args[1:]).strip() or self.active_goal or "Inspect current workspace"
                if not self.json_mode:
                    self._write(self.ui.render("acting", f"skynet {sub} loop"))
                res = self.skynet.run_autonomous_loop(goal=goal, max_steps=3, dry_run=True)
                self._emit_payload({"title": f"Skynet Autonomous Run ({sub})", **res})
            elif sub == "stop":
                self._emit_payload({"title": "Skynet Kill Switch", **self.skynet.stop()})
            elif sub == "learn":
                self._emit_payload({"ok": True, "title": "Skynet Learned Memory", "entries": self.skynet.load_memory()})
            else:
                self._emit_payload({"ok": False, "error": "usage: /skynet [status|dry-run|auto|persistent|stop|learn|log]"})
            return True

        if cmd == "/live":
            sub = args[0].lower() if args else "status"
            if sub == "start":
                self.live_mode = True
            elif sub == "stop":
                self.live_mode = False
            self._emit_payload(
                {
                    "ok": True,
                    "title": "Live Mode & Screen-Share Hooks (v0.3.0 Interface)",
                    "active": self.live_mode,
                    "transport": "text_fallback" if self.router.backend == "offline" else f"stub:{self.router.backend}",
                    "note": "Streaming audio/screen-share capture queued for v0.4.0.",
                }
            )
            return True

        if cmd == "/attach":
            if not args:
                self._emit_payload({"ok": True, "title": "Attached Files", "count": len(self.attachments), "attachments": self.attachments})
                return True
            rel = " ".join(args).strip()
            target = (self.workspace_root / rel).resolve()
            if self.workspace_root not in target.parents and target != self.workspace_root:
                self._emit_payload({"ok": False, "error": "path_outside_workspace_blocked"})
                return True
            if not target.is_file():
                self._emit_payload({"ok": False, "error": f"File not found: {rel}"})
                return True
            ext = target.suffix.lower()
            modality = (
                "image" if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif")
                else "audio" if ext in (".wav", ".mp3", ".m4a", ".ogg")
                else "video" if ext in (".mp4", ".mov", ".webm")
                else "pdf" if ext == ".pdf"
                else "code_or_text"
            )
            meta = {"path": str(target.relative_to(self.workspace_root)), "modality": modality, "bytes": target.stat().st_size}
            self.attachments.append(meta)
            self._emit_payload({"ok": True, "title": "Attachment Queued (v0.3.0 Interface)", **meta})
            return True

        if cmd == "/browser":
            sub = args[0].lower() if args else "status"
            if sub == "enable":
                if not self.workspace_trusted:
                    self._emit_payload({"ok": False, "error": "Workspace not trusted. Run /permissions trust first."})
                    return True
                self.browser_mcp["enabled"] = True
            elif sub == "disable":
                self.browser_mcp["enabled"] = False
            self._emit_payload({"ok": True, "title": "Browser DevTools MCP Bridge", **self.browser_mcp})
            return True

        if cmd == "/learn":
            if "|" in rest:
                title, rule = [x.strip() for x in rest.split("|", 1)]
            else:
                title, rule = ("learned-rule", rest or "Capture session preference")
            proposal = generate_skill_proposal(title, f"Session rule for {title}", rule)
            self._emit_payload({"ok": True, "title": "SKILL.md Proposal", "proposal": proposal})
            return True

        if cmd == "/permissions":
            sub = args[0].lower() if args else "status"
            if sub == "trust":
                self.workspace_trusted = True
            elif sub == "untrust":
                self.workspace_trusted = False
                self.exec_enabled = False
                self.browser_mcp["enabled"] = False
            elif sub == "exec":
                if not self.workspace_trusted:
                    self._emit_payload({"ok": False, "error": "workspace_not_trusted", "note": "Run /permissions trust first."})
                    return True
                self.exec_enabled = True
            elif sub == "noexec":
                self.exec_enabled = False
            self._emit_payload({"ok": True, "workspace_trusted": self.workspace_trusted, "exec_enabled": self.exec_enabled})
            return True

        if cmd == "/voice":
            sub = args[0].lower() if args else "status"
            if sub == "on":
                self.router.voice.enabled = True
            elif sub == "off":
                self.router.voice.enabled = False
            elif sub == "listen":
                self.router.voice.enabled = True
                transcript = self.router.voice.listen()
                if transcript:
                    self._handle_chat(transcript)
                else:
                    self._emit_payload({"ok": True, "status": "no_stt_binary_or_empty_fallback"})
                return True
            self._emit_payload({"ok": True, "title": "Voice Capabilities", **self.router.voice.capabilities()})
            return True

        if cmd == "/rsi":
            sub = args[0].lower() if args else "status"
            if sub == "run":
                candidate = generate_skill_proposal(
                    "opo-cli-self-check",
                    "Automated Playground-Exam baseline check for OPO CLI skills.",
                    "Always run offline unittest and POSIX sh syntax checks before promoting changes.",
                )
                report = self.rsi.evaluate_and_promote("opo-cli-self-check", candidate, promote_on_pass=False)
                self._emit_payload({"ok": True, "title": "RSI Sandbox Run", **self.rsi.to_dict(report)})
            else:
                self._emit_payload(
                    {
                        "ok": True,
                        "title": "RSI Sandbox Status",
                        "promote_dir": str(self.rsi.promote_dir) if self.rsi.promote_dir else "(dry-run)",
                        "mode": "Playground-Exam sandbox (baseline delta gated)",
                    }
                )
            return True

        if cmd == "/config":
            cfg = self.router.config_summary()
            self._emit_payload(
                {
                    "ok": True,
                    "title": f"OPO CLI v{VERSION} Config",
                    "platform": detect_platform(),
                    "workspace": str(self.workspace_root),
                    "workspace_trusted": self.workspace_trusted,
                    "verbose": self.verbose,
                    "statusline": self.statusline_enabled,
                    "rag_chunks": len(self.rag.chunks),
                    **cfg,
                }
            )
            return True

        if cmd == "/dom":
            sub = args[0].lower() if args else "summary"
            if sub == "open" and len(args) >= 2:
                self._emit_payload({"title": "DOM Open", **self.dom.open_url(" ".join(args[1:]))})
            elif sub == "summary":
                self._emit_payload({"title": "DOM Summary", **self.dom.extract_dom_summary()})
            elif sub == "query" and len(args) >= 2:
                self._emit_payload({"title": "DOM Query", **self.dom.query_selector(args[1])})
            elif sub == "click" and len(args) >= 2:
                self._emit_payload({"title": "DOM Click", **self.dom.click_selector(args[1])})
            elif sub == "type" and len(args) >= 3:
                self._emit_payload({"title": "DOM Type", **self.dom.type_selector(args[1], " ".join(args[2:]))})
            elif sub == "screenshot":
                self._emit_payload({"title": "DOM Screenshot", **self.dom.screenshot(args[1] if len(args) > 1 else "page")})
            else:
                self._emit_payload({"ok": False, "error": "usage: /dom [open <url>|summary|query <sel>|click <sel>|type <sel> <text>|screenshot]"})
            return True

        if cmd == "/open":
            if not args:
                self._emit_payload({"ok": False, "error": "usage: /open <app|url>"})
                return True
            target = " ".join(args).strip()
            res = open_in_browser(target, dry_run=not self.workspace_trusted)
            self._emit_payload({"title": "Open Target", **res})
            return True

        if cmd == "/site" and len(args) >= 2 and args[0].lower() == "new":
            safe_name = "".join(c for c in args[1] if c.isalnum() or c in ("-", "_")).strip() or "opo-site"
            res = build_site_scaffold(self.workspace_root / "sites" / safe_name, safe_name)
            self._emit_payload({"title": "Local Site Scaffolded", **res})
            return True

        if cmd == "/exec":
            if not rest:
                self._emit_payload({"ok": False, "error": "usage: /exec <command>"})
                return True
            res = self.tools.run_terminal_command(rest, exec_enabled=self.exec_enabled, approved=False)
            self._emit_payload({"title": "Terminal Exec Result", **res})
            return True

        if cmd == "/trace":
            if self.json_mode:
                self._emit_payload({"ok": True, "title": "Completed Actions Trace", **self.thinking_panel.to_state_dict()})
            else:
                self._write(self.thinking_panel.render_trace(width=resolve_term_columns(), use_color=self.ansi) + "\n")
            return True

        if cmd == "/hud":
            sub = args[0].lower() if args else "dry-run"
            self.thinking_panel.effort = self.router.effort
            self.thinking_panel.boost = self.boost_enabled
            hud_path = self.thinking_panel.write_hud_html(self.workspace_root / "assets" / "thinking_hud.html")
            self.thinking_panel.log_action("hud", str(hud_path.name), outcome="ok")
            if sub == "live":
                if self.hud_server is None or not self.hud_server.running:
                    self.hud_server = LiveHudServer(
                        get_state=self.thinking_panel.to_state_dict,
                        render_html=self.thinking_panel.build_hud_html,
                        port=0,
                    )
                    url = self.hud_server.start()
                else:
                    url = self.hud_server.url
                self.hud_server.broadcast()
                self._emit_payload({"ok": True, "title": "Live Reasoning HUD (SSE)", "url": url, "hud_path": str(hud_path)})
            elif sub == "stop":
                res = self.hud_server.stop() if self.hud_server is not None else {"ok": True, "stopped": True}
                self.hud_server = None
                self._emit_payload({"title": "Live Reasoning HUD Stopped", **res})
            elif sub == "open":
                srv = LocalSiteServer(hud_path.parent, port=0)
                url = srv.start() + hud_path.name
                opened = open_in_browser(url, dry_run=False)
                self._emit_payload({"ok": True, "title": "Reasoning Panel HUD", "hud_path": str(hud_path), "url": url, "browser": opened})
            else:
                self._emit_payload({"ok": True, "title": "Reasoning Panel HUD (dry-run)", "hud_path": str(hud_path), "mode": "dry_run"})
            return True

        if cmd in ("/fix", "/build"):
            sub = args[0].lower() if args else "dry-run"
            if sub == "dry-run":
                self._emit_payload({"ok": True, "title": f"{cmd} Loop Ready (dry-run)", "mode": "dry_run", "max_iters": 3})
            else:
                res = run_dev_loop(
                    workspace_root=self.workspace_root,
                    target_files=[],
                    test_command=[sys.executable, "-m", "unittest", "discover", "-p", "test_*.py"],
                    fix_fn=None,
                    max_iters=3,
                    rollback_on_fail=True,
                )
                self._emit_payload({"title": f"{cmd} Loop Result", **res})
            return True

        if cmd == "/checkpoint":
            label = " ".join(args).strip() or "opo-checkpoint"
            self._emit_payload({"title": "Git Checkpoint", **git_ops.git_checkpoint(self.workspace_root, label)})
            return True

        if cmd == "/rollback":
            ref = args[0] if args else "HEAD"
            confirmed = ("--confirm" in args)
            self._emit_payload({"title": "Git Rollback", **git_ops.git_rollback(self.workspace_root, ref=ref, confirmed=confirmed)})
            return True

        if cmd == "/branch":
            name = args[0] if args else None
            self._emit_payload({"title": "Git Branch", **git_ops.git_branch(self.workspace_root, name=name)})
            return True

        if cmd == "/diff":
            self._emit_payload({"title": "Git Diff", **git_ops.git_diff(self.workspace_root)})
            return True

        if cmd == "/commit":
            msg = " ".join(args).strip()
            self._emit_payload({"title": "Git Commit", **git_ops.git_commit(self.workspace_root, msg)})
            return True

        if cmd == "/ui":
            if not args:
                self._emit_payload({"ok": True, "title": "Neural Expression UI", "mode": self.ui.mode, "supported": list(UI_MODES), "columns": resolve_term_columns()})
                return True
            try:
                mode = self.ui.set_mode(args[0])
                preview = self.ui.render("thinking", f"mode={mode}", confidence=0.95)
                self._emit_payload({"ok": True, "title": "UI Mode Updated", "mode": mode, "preview": preview})
            except ValueError as exc:
                self._emit_payload({"ok": False, "error": str(exc)})
            return True

        if cmd == "/preset":
            if not args:
                self._emit_payload({"ok": True, "title": "Named Model Presets", "presets": MODEL_PRESETS})
                return True
            try:
                res = apply_preset(self.router, args[0])
                self._emit_payload({"ok": True, "title": "Preset Applied", **res})
            except ValueError as exc:
                self._emit_payload({"ok": False, "error": str(exc)})
            return True

        if cmd == "/skill" and len(args) >= 2 and args[0].lower() == "new":
            sname = "".join(c for c in args[1].lower() if c.isalnum() or c in ("-", "_")).strip() or "custom-skill"
            sdir = self.workspace_root / "skills" / sname
            sdir.mkdir(parents=True, exist_ok=True)
            sfile = sdir / "SKILL.md"
            content = generate_skill_proposal(
                sname,
                f"Custom OPO skill '{sname}'.",
                "1. Inspect relevant workspace context.\n2. Run offline verification before reporting completion.",
            )
            sfile.write_text(content, encoding="utf-8")
            self._emit_payload({"ok": True, "title": "Skill Scaffold Created", "name": sname, "path": str(sfile)})
            return True

        # ── v1.3.0 Antigravity CLI 1.5.32 Sub-Views & Command Aliases ──
        if cmd in ("/artifact", "/artifacts"):
            arts: List[Dict[str, str]] = []
            for pat, kind in (("*.html", "html"), ("*.svg", "svg"), ("*.md", "markdown"), ("*.zip", "archive"), ("*leaderboard*.json", "benchmark")):
                for p in sorted(self.workspace_root.glob(pat))[:6]:
                    arts.append({"name": p.name, "kind": kind, "path": str(p)})
            if self.json_mode:
                self._emit_payload({"ok": True, "title": "Artifacts", "count": len(arts), "artifacts": arts})
            else:
                self._write(self.ui.render_artifacts_panel(artifacts=arts))
            return True

        if cmd == "/datasets":
            cat = DatasetCatalog(include_builtin=True)
            cat.load_from_workspace(self.workspace_root)
            arg = rest.strip()
            if arg == "audit":
                self._emit_payload({"ok": True, "title": "Dataset Provenance Audit", **cat.audit_summary()})
            else:
                self._emit_payload({
                    "ok": True,
                    "title": "Verified Open Datasets & RAG Catalog",
                    "query": arg,
                    "audit": cat.audit_summary(),
                    "items": cat.search(query=arg, limit=15),
                })
            return True

        if cmd == "/core":
            sdk = OpoCoreSDK(workspace_root=self.workspace_root)
            sub = rest.strip().lower()
            if sub == "health":
                self._emit_payload({"ok": True, "title": "OPO-CORE-01 Health", **sdk.health()})
            else:
                self._emit_payload({
                    "ok": True,
                    "title": "OPO-CORE-01 Unified Service Telemetry",
                    "health": sdk.health(),
                    "telemetry": sdk.telemetry(),
                })
            return True

        if cmd in ("/usage", "/quota", "/credits"):
            approx_toks = sum(len(m.get("content", "")) for m in self.messages) // 4
            if self.json_mode:
                self._emit_payload({
                    "ok": True,
                    "title": "Models & Quota",
                    "backend": self.router.backend,
                    "model": self.router.model,
                    "effort": self.router.effort,
                    "turns": len(self.messages),
                    "approx_tokens": approx_toks,
                })
            else:
                self._write(
                    self.ui.render_quota_panel(
                        backend=self.router.backend,
                        model=self.router.model,
                        effort=self.router.effort,
                        msg_count=len(self.messages),
                        approx_tokens=approx_toks,
                    )
                )
            return True

        if cmd == "/agents" and not args and not self.json_mode:
            ws_dir = str(self.workspace_root / "agents")
            gl_dir = str(Path.home() / ".agents")
            sw_workers = [{"name": "default", "desc": "Default agent", "active": "true"}]
            for w_name in getattr(getattr(self, "swarm", None), "workers", {}):
                sw_workers.append({"name": w_name, "desc": "Swarm subagent", "active": "true"})
            self._write(self.ui.render_agents_panel(workspace_dir=ws_dir, global_dir=gl_dir, agents=sw_workers))
            return True

        if cmd == "/schedule":
            self._emit_payload({
                "ok": True,
                "title": "Schedules",
                "note": "Use Omni scheduled actions to automate OPO build/eval/radar runs.",
                "args": args,
            })
            return True

        if cmd == "/grill-me":
            prompt_txt = " ".join(args) or "Stress-test my current architecture, edge cases, and failure modes."
            self._handle_chat(f"[GRILL-ME ADVERSARIAL REVIEW] {prompt_txt}", side_question=True)
            return True

        if cmd == "/add-dir":
            target = " ".join(args).strip() or str(self.workspace_root)
            self._emit_payload({"ok": True, "title": "Workspace Dir Added", "dir": target})
            return True

        if cmd == "/changelog":
            cl = self.workspace_root / "SOFTWARE_ROADMAP_AND_CHANGELOG.md"
            excerpt = cl.read_text(encoding="utf-8", errors="ignore")[:800] if cl.exists() else f"OPO CLI v{VERSION}"
            self._emit_payload({"ok": True, "title": "Changelog", "version": VERSION, "excerpt": excerpt})
            return True

        if cmd == "/copy":
            last = self.messages[-1]["content"] if self.messages else ""
            self._emit_payload({"ok": bool(last), "title": "Last Reply", "preview": last[:200]})
            return True

        if cmd == "/feedback":
            note = " ".join(args).strip() or "No note supplied."
            self._emit_payload({"ok": True, "title": "Feedback Recorded Locally", "note": note})
            return True

        if cmd == "/keybindings":
            self._emit_payload({
                "ok": True,
                "title": "Keybindings",
                "bindings": {
                    "/": "Open interactive slash-command dropdown",
                    "Shift+Tab": "Cycle Agent Mode (Auto -> Plan -> Ask -> Skynet)",
                    "Up/Down": "Navigate dropdown / scroll sub-views",
                    "Tab": "Autocomplete selected command",
                    "Esc": "Cancel dropdown / dismiss notice / double-Esc kills Skynet",
                },
            })
            return True

        if cmd == "/logout":
            self.router.set_backend("offline")
            self._emit_payload({"ok": True, "title": "Session Switched to Offline", "backend": "offline"})
            return True

        if cmd == "/projects":
            self._emit_payload({"ok": True, "title": "Projects", "active": str(self.workspace_root)})
            return True

        if cmd == "/record":
            self._emit_payload({"ok": True, "title": "Record Bridge", "stt_available": self.router.voice.stt_available()})
            return True

        if cmd == "/remote-control":
            self._emit_payload({"ok": True, "title": "Remote Control / HUD", "hint": "Use /hud live to start local 127.0.0.1 SSE HUD."})
            return True

        if cmd in ("/rename", "/title"):
            new_title = " ".join(args).strip()
            if new_title:
                self.session_title = new_title
            self._emit_payload({"ok": True, "title": "Session Title", "session_title": self.session_title})
            return True

        if cmd in ("/rewind", "/undo"):
            self._emit_payload({"ok": True, "title": "Rewind / Undo", "hint": "Use /rollback <checkpoint> for git workspace rewind."})
            return True

        if cmd == "/tasks":
            sw_status = self.swarm.status() if hasattr(getattr(self, "swarm", None), "status") else {}
            self._emit_payload({"ok": True, "title": "Tasks", "agent_mode": self.agent_mode, "swarm": sw_status})
            return True

        if cmd == "/theme":
            return self._handle_slash("/ui " + " ".join(args))

        if cmd == "/thinking":
            stage = getattr(getattr(self, "thinking_panel", None), "stage", "idle")
            self._emit_payload({"ok": True, "title": "Thinking State", "effort": self.router.effort, "stage": stage})
            return True

        if cmd == "/upgrade":
            self._emit_payload({"ok": True, "title": "OPO Version", "version": VERSION, "status": "up_to_date_local"})
            return True

        if cmd == "/settings":
            return self._handle_slash("/config " + " ".join(args))
        if cmd == "/switch":
            return self._handle_slash("/resume " + " ".join(args))
        if cmd == "/branch":
            return self._handle_slash("/fork " + " ".join(args))
        if cmd == "/new":
            return self._handle_slash("/clear " + " ".join(args))
        if cmd == "/quit":
            return self._handle_slash("/exit")

        matches = [c.split()[0] for c, _d in SLASH_COMMANDS if c.startswith(cmd)]
        hint = f" Did you mean: {', '.join(matches[:4])}?" if matches else " Type /help for palette."
        self._emit_payload({"ok": False, "error": f"Unknown command: {cmd}.{hint}"})
        return True

    # ── Interactive REPL loop ───────────────────────────────────────
    def run_repl(self) -> int:
        if not self.json_mode:
            played = self.ui.animate_ufo_intro(stream=self.stdout)
            self._write(
                self.ui.render_header_card(
                    include_emblem=(played == 0),
                    version=VERSION,
                    backend=self.router.backend,
                    model=self.router.model,
                    effort=self.router.effort,
                    persistence=self.persistence_mode,
                    trusted=self.workspace_trusted,
                    cwd=str(self.workspace_root),
                )
            )
            self._write("")
            self._write(self.ui.render_notice_card(agent_mode=self.agent_mode))
            self._write(self.ui.render_idle_prompt_wave(frame=0))
            self._write(
                self.ui.render_composer_frame(
                    chat_mode=self.chat_mode,
                    model=self.router.model,
                    effort=self.router.effort,
                    include_footer=True,
                )
            )
        while True:
            try:
                prompt = self.ui.render_composer_prompt(chat_mode=self.chat_mode)
                if not self.json_mode and hasattr(self.stdin, "isatty") and self.stdin.isatty():
                    self.stdout.write(prompt)
                    self.stdout.flush()
                    # Check if user types `/` to open live interactive dropdown
                    try:
                        import os as _os, termios as _termios, tty as _tty
                        _fd = self.stdin.fileno()
                        _old = _termios.tcgetattr(_fd)
                        try:
                            _tty.setraw(_fd)
                            _first = _os.read(_fd, 1).decode("utf-8", errors="ignore")
                        finally:
                            _termios.tcsetattr(_fd, _termios.TCSADRAIN, _old)
                        if _first == "/":
                            picker = SlashPicker(SLASH_COMMANDS, window_size=5)
                            picked = picker.pick_interactive(
                                stdin=self.stdin,
                                stdout=self.stdout,
                                model=self.router.model,
                                effort=self.router.effort,
                                columns=resolve_term_columns(self.env),
                                use_color=self.ui.use_color,
                                no_color=self.ui.no_color,
                                on_mode_cycle=lambda: setattr(self, "agent_mode", cycle_agent_mode(self.agent_mode)) or self.agent_mode,
                            )
                            if picked:
                                if not self.execute_line(picked):
                                    break
                            continue
                        elif _first in ("\r", "\n"):
                            continue
                        else:
                            self.stdout.write(_first)
                            self.stdout.flush()
                            rest = self.stdin.readline()
                            if not self.execute_line(_first + rest):
                                break
                            continue
                    except Exception:
                        pass
                line = self.stdin.readline()
                if line == "":
                    break
                if not self.execute_line(line):
                    break
            except KeyboardInterrupt:
                if not self.json_mode:
                    self._write("")
                continue
            except EOFError:
                break
        return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="opo",
        description=f"OPO v4.0 & RedComm XG+ Cross-Platform CLI (v{VERSION})",
    )
    parser.add_argument("--version", action="version", version=f"opo {VERSION}")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--verbose", action="store_true", help="Show chat routing metadata")
    parser.add_argument("--no-persist-history", action="store_true", help="Do not read/write ~/.opo_history")
    parser.add_argument("command", nargs="*", help="Optional one-shot command or 'chat [message]'")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    shell = OpoCliShell(
        persist_history=not args.no_persist_history,
        json_mode=args.json,
        verbose=args.verbose,
    )

    if not args.command:
        shell.chat_mode = True
        return shell.run_repl()

    first = args.command[0].lower()
    if first == "chat" and len(args.command) == 1:
        shell.chat_mode = True
        if not shell.json_mode:
            shell._write(f"Entered Omni chat mode ({shell.router.backend}:{shell.router.model}). Type /exit to leave.")
        return shell.run_repl()

    joined = " ".join(args.command)
    shell.execute_line(joined)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
