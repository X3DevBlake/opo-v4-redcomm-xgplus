"""
Agentic Tool-Calling Engine (v0.3.0)

Provides structured tool definitions and safe execution for Omni:
- OPO subsystems: status, failover, benchmarks, qkd, bft, kvcache
- Local utilities: list_skills, search_rag, read_file (workspace-scoped, size-capped)
- Safe shell command runner (strictly gated behind /permissions trust)
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from datasets_manifest import DatasetCatalog
from rag_index import LocalRagIndex
from skills_loader import discover_skills

MAX_READ_BYTES = 16_384
SAFE_CMD_ALLOWLIST = ("python3 --version", "python --version", "git status", "git diff --stat")


class ToolsEngine:
    """Safe tool registry and dispatcher for Omni agentic tool-calling."""

    def __init__(
        self,
        workspace_root: Path,
        subsystem_runner: Callable[[str], Dict[str, Any]],
        rag: LocalRagIndex,
        skills_dirs: Optional[List[Path]] = None,
        is_trusted: Callable[[], bool] = lambda: False,
    ):
        self.workspace_root = Path(workspace_root).resolve()
        self.subsystem_runner = subsystem_runner
        self.rag = rag
        self.skills_dirs = list(skills_dirs or [])
        self.is_trusted = is_trusted

    def tool_schemas(self) -> List[Dict[str, str]]:
        return [
            {"name": "status", "desc": "Inspect OPO stack version, platform, backend, and module stages"},
            {"name": "failover", "desc": "Run RedComm XG+ SCION+NTN+MPQUIC failover simulation"},
            {"name": "benchmarks", "desc": "Run deterministic benchmark suite and check <50ms p99 budget"},
            {"name": "qkd", "desc": "Inspect Hybrid ML-KEM-1024 + QKD module interface"},
            {"name": "bft", "desc": "Run T1420 BFT quorum fault-injection benchmark (verified_offline)"},
            {"name": "kvcache", "desc": "Run Optical KV-Cache 400G-FR4 + 1x2 MEMS routing benchmark (verified_offline)"},
            {"name": "list_skills", "desc": "Discover installed SKILL.md skills"},
            {"name": "search_rag", "desc": "Search local OPO specs, changelogs, and skills via TF-IDF"},
            {"name": "read_file", "desc": "Read a workspace-local text file (size-capped, read-only)"},
            {"name": "search_datasets", "desc": "Search provenance-verified open datasets, benchmarks, and LoRA recipes"},
            {"name": "core_telemetry", "desc": "Inspect OPO-CORE-01 unified service health and subsystem telemetry"},
            {"name": "run_safe_command", "desc": "Run an allowlisted command (requires /permissions trust)"},
        ]

    def execute(self, tool_name: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        params = args or {}
        if tool_name in ("status", "failover", "benchmarks", "qkd", "bft", "kvcache", "datasets", "core"):
            return self.subsystem_runner(tool_name)

        if tool_name == "list_skills":
            skills = discover_skills(extra_dirs=self.skills_dirs, include_home=True)
            return {
                "ok": True,
                "title": "Discovered SKILL.md Skills",
                "count": len(skills),
                "skills": [{"name": s.name, "description": s.description, "source": s.source} for s in skills],
            }

        if tool_name == "search_datasets":
            cat = DatasetCatalog(include_builtin=True)
            cat.load_from_workspace(self.workspace_root)
            q = str(params.get("query", "")).strip()
            category = params.get("category")
            limit = int(params.get("limit", 10))
            return {
                "ok": True,
                "title": "Verified Open Datasets & RAG Catalog",
                "audit": cat.audit_summary(),
                "items": cat.search(query=q, category=category, limit=limit),
            }

        if tool_name == "core_telemetry":
            return self.subsystem_runner("core")

        if tool_name == "search_rag":
            query = str(params.get("query", "")).strip()
            hits = self.rag.search(query, top_k=int(params.get("top_k", 3)))
            return {"ok": True, "title": "Local RAG Search Results", "query": query, "hits": hits}

        if tool_name == "read_file":
            rel = str(params.get("path", "")).strip()
            if not rel:
                return {"ok": False, "error": "missing path parameter"}
            target = (self.workspace_root / rel).resolve()
            if self.workspace_root not in target.parents and target != self.workspace_root:
                return {"ok": False, "error": "path_outside_workspace_blocked"}
            if not target.is_file():
                return {"ok": False, "error": f"file_not_found: {rel}"}
            content = target.read_bytes()[:MAX_READ_BYTES].decode("utf-8", errors="replace")
            return {"ok": True, "title": f"Read {rel}", "path": rel, "content": content}

        if tool_name == "run_safe_command":
            cmd = str(params.get("command", "")).strip()
            if not self.is_trusted():
                return {
                    "ok": False,
                    "error": "permission_denied: run '/permissions trust' to allow safe command execution",
                }
            if cmd not in SAFE_CMD_ALLOWLIST:
                return {
                    "ok": False,
                    "error": f"command_not_allowlisted: allowed={list(SAFE_CMD_ALLOWLIST)}",
                }
            proc = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                cwd=str(self.workspace_root),
                timeout=8,
                check=False,
            )
            return {
                "ok": proc.returncode == 0,
                "title": f"Command: {cmd}",
                "returncode": proc.returncode,
                "output": (proc.stdout or proc.stderr or "").strip()[:1000],
            }

        return {"ok": False, "error": f"unknown_tool: {tool_name}"}


    def run_terminal_command(
        self,
        command: str,
        exec_enabled: bool = False,
        approved: bool = False,
        timeout: int = 15,
    ) -> Dict[str, Any]:
        """
        Execute an arbitrary terminal command ONLY when explicitly approved:
        requires workspace trust AND (exec_enabled OR per-command approved=True).
        Default stays strictly safe/blocked.
        """
        cmd = str(command or "").strip()
        if not cmd:
            return {"ok": False, "error": "empty_command"}
        if not self.is_trusted():
            return {"ok": False, "error": "workspace_not_trusted", "note": "Run /permissions trust first."}
        if not (exec_enabled or approved):
            return {
                "ok": False,
                "error": "exec_permission_required",
                "note": "Enable /permissions exec or confirm this command explicitly.",
            }
        try:
            proc = subprocess.run(
                cmd,
                shell=True,
                cwd=str(self.workspace_root),
                capture_output=True,
                text=True,
                timeout=max(1, min(int(timeout), 60)),
                check=False,
            )
            return {
                "ok": proc.returncode == 0,
                "command": cmd,
                "returncode": proc.returncode,
                "stdout": (proc.stdout or "")[:8192],
                "stderr": (proc.stderr or "")[:4096],
                "timed_out": False,
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "command": cmd, "returncode": -1, "stdout": "", "stderr": "timeout", "timed_out": True}
        except Exception as exc:
            return {"ok": False, "command": cmd, "returncode": -1, "stdout": "", "stderr": str(exc), "timed_out": False}
