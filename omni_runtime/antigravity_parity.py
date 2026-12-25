"""Google Antigravity Capability Parity Matrix & Orchestrator Router for OPO/Omni.

Maps Google Antigravity platform features to exact local OPO/Omni modules,
honestly tagging runtime requirements (`local_ready`, `requires_api_key`,
`requires_gpu_cluster`, or `trust_gated`).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class AntigravityCapability:
    id: str
    feature: str
    opo_module: str
    status: str  # local_ready | trust_gated | requires_api_key | requires_gpu_cluster
    thinking_levels: bool
    notes: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


ANTIGRAVITY_CAPABILITY_MATRIX: List[AntigravityCapability] = [
    AntigravityCapability(
        id="agy-models",
        feature="Frontier Reasoning & Thinking Levels (Low / Medium / High / Extra)",
        opo_module="omni_router.py + omni_runtime/daemon.py (/models, /chat)",
        status="requires_api_key",
        thinking_levels=True,
        notes="Routes to gemini-4-neon, gemini-4-carbon, gemini-4-hydrogen, gemini-4-argon, or local Gemma 4 / Ollama.",
    ),
    AntigravityCapability(
        id="agy-orchestrator",
        feature="Orchestrator Mode (Planner + Fast Executor Pairing)",
        opo_module="omni_runtime/antigravity_parity.py (plan_then_execute)",
        status="local_ready",
        thinking_levels=True,
        notes="Pairs a frontier planner (e.g., gemini-4-neon) with a fast executor (e.g., gemini-4-hydrogen or local adapter).",
    ),
    AntigravityCapability(
        id="agy-skills",
        feature="Modular SKILL.md Knowledge & Workflow Loading",
        opo_module="skills_loader.py",
        status="local_ready",
        thinking_levels=False,
        notes="Loads YAML-frontmatter SKILL.md packages on demand; 5 built-in OPO skills verified in RSI v0.65.",
    ),
    AntigravityCapability(
        id="agy-rules",
        feature="Always-On Rules & Policy Guardrails (CNSA 2.0, Tier-1 Blocklist)",
        opo_module="omni_runtime/daemon.py + training/license_policy.py",
        status="local_ready",
        thinking_levels=False,
        notes="Blocks destructive root shell patterns unconditionally and enforces open-license allowlist.",
    ),
    AntigravityCapability(
        id="agy-hooks",
        feature="Lifecycle Hooks (pre/post tool execution)",
        opo_module="hooks_engine.py",
        status="local_ready",
        thinking_levels=False,
        notes="Intercepts tool calls for logging, policy enforcement, and confirmation prompts.",
    ),
    AntigravityCapability(
        id="agy-mcp",
        feature="Model Context Protocol (MCP 2026-07-28 + Legacy Fallback)",
        opo_module="mcp_client.py + omni_runtime/connectors.py",
        status="trust_gated",
        thinking_levels=False,
        notes="Stateless _meta & server/discover probe; stdio spawn strictly gated behind --trust.",
    ),
    AntigravityCapability(
        id="agy-plugins",
        feature="Validated Plugin Manifests & External Connectors",
        opo_module="omni_runtime/connectors.py + omni_runtime/plugins/",
        status="local_ready",
        thinking_levels=False,
        notes="Validates plugin.json schema and permission scopes (GitHub, Drive, Browser, ADB, Ollama, APIs).",
    ),
    AntigravityCapability(
        id="agy-swarm",
        feature="Subagents & Multi-Agent Swarm Delegation",
        opo_module="swarm_engine.py",
        status="local_ready",
        thinking_levels=True,
        notes="Parallel role-scoped worker orchestration with structured result aggregation.",
    ),
    AntigravityCapability(
        id="agy-browser",
        feature="Browser Automation & DOM Inspection",
        opo_module="browser_dom_engine.py + omni_runtime/computer_use.py",
        status="trust_gated",
        thinking_levels=False,
        notes="Zero-dep HTML summary fallback + optional Playwright live Chromium control.",
    ),
    AntigravityCapability(
        id="agy-computer-use",
        feature="Visual Computer Use (Screenshot -> Intent -> Safety Gate -> Act)",
        opo_module="omni_runtime/computer_use.py + skynet_bridges.py",
        status="trust_gated",
        thinking_levels=True,
        notes="Supports Android ADB/Termux, Linux xdotool/scrot, macOS osascript/screencapture, Windows PowerShell.",
    ),
    AntigravityCapability(
        id="agy-permissions",
        feature="Explicit Permissions, Dry-Run Defaults & Trust Sandbox",
        opo_module="omni_runtime/daemon.py (--trust / --allow-exec)",
        status="local_ready",
        thinking_levels=False,
        notes="Loopback 127.0.0.1 only, CSPRNG Bearer token, default dry_run=True, mandatory confirmation for live ops.",
    ),
    AntigravityCapability(
        id="agy-artifacts",
        feature="Persistent Artifacts, Step Checklists & RAG Memory",
        opo_module="rag_index.py + dev_loop.py + apps/omni_app/",
        status="local_ready",
        thinking_levels=False,
        notes="Local TF-IDF RAG, file/report generation, and step tracking in CLI, Web, and Flutter apps.",
    ),
    AntigravityCapability(
        id="agy-base-weights",
        feature="Training Frontier Base Weights From Scratch",
        opo_module="training/train_qlora.py + training/train_dpo_grpo.py",
        status="requires_gpu_cluster",
        thinking_levels=False,
        notes="From-scratch Gemini 4 Neon base pretraining is out of scope for laptops/T4x2; use QLoRA/DPO on open weights + frontier routing.",
    ),
]


def get_parity_summary() -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    for cap in ANTIGRAVITY_CAPABILITY_MATRIX:
        counts[cap.status] = counts.get(cap.status, 0) + 1
    return {
        "total_capabilities": len(ANTIGRAVITY_CAPABILITY_MATRIX),
        "by_status": counts,
        "capabilities": [c.to_dict() for c in ANTIGRAVITY_CAPABILITY_MATRIX],
    }


def plan_then_execute_spec(
    task: str,
    *,
    planner_model: str = "gemini-4-neon",
    executor_model: str = "gemini-4-hydrogen",
    effort: str = "high",
) -> Dict[str, Any]:
    """Generate an Antigravity Orchestrator-style planner/executor routing plan."""
    clean_effort = effort.lower() if effort.lower() in ("low", "medium", "high", "extra") else "high"
    return {
        "mode": "orchestrator",
        "task": task,
        "planner": {"model": planner_model, "effort": clean_effort, "role": "architecture_and_verification"},
        "executor": {"model": executor_model, "effort": "medium", "role": "fast_tool_execution"},
        "safety_gate": {"loopback_only": True, "dry_run_default": True, "tier1_blocked": True},
        "steps": [
            {"id": "plan", "owner": "planner", "action": "Decompose task into verified steps & select tools/connectors"},
            {"id": "execute", "owner": "executor", "action": "Run approved read/dry-run/tool calls under hook supervision"},
            {"id": "verify", "owner": "planner", "action": "Audit outputs, run offline tests, report honest status"},
        ],
    }
