"""
Dynamic Swarm & Multi-Agent Orchestrator (v0.5.0)

Pure-Python stdlib-first engine supporting:
- Dynamic worker agent spawning with role prompts & scoped tool permissions
- Parallel task queues with dependency handoffs (`depends_on`) passing structured JSON artifacts
- Live-backend worker execution via OmniRouter (graceful offline fallback intact)
- Transient failure retry (`max_retries`)
- Readable execution trace log (`self.trace`) for `/agents` & `/swarm log`
"""

from __future__ import annotations

import concurrent.futures
import dataclasses
import datetime as dt
import time
from typing import Any, Callable, Dict, List, Optional


@dataclasses.dataclass
class AgentWorker:
    name: str
    role: str
    allowed_tools: List[str]
    status: str = "idle"


@dataclasses.dataclass
class SwarmTask:
    task_id: str
    agent_name: str
    prompt: str
    depends_on: List[str] = dataclasses.field(default_factory=list)
    status: str = "pending"
    result: Optional[Dict[str, Any]] = None
    elapsed_ms: float = 0.0
    attempts: int = 0


class SwarmEngine:
    """Dynamic multi-agent task orchestrator with dependency-ordered waves & audit trace."""

    def __init__(self, max_workers: int = 4, max_retries: int = 1):
        self.max_workers = max(1, min(int(max_workers), 8))
        self.max_retries = max(0, min(int(max_retries), 3))
        self.workers: Dict[str, AgentWorker] = {}
        self.tasks: Dict[str, SwarmTask] = {}
        self.trace: List[Dict[str, Any]] = []

    def spawn_agent(self, name: str, role: str, allowed_tools: Optional[List[str]] = None) -> AgentWorker:
        worker = AgentWorker(
            name=name.strip(),
            role=role.strip(),
            allowed_tools=list(allowed_tools or []),
            status="ready",
        )
        self.workers[worker.name] = worker
        return worker

    def enqueue_task(
        self,
        task_id: str,
        agent_name: str,
        prompt: str,
        depends_on: Optional[List[str]] = None,
    ) -> SwarmTask:
        if agent_name not in self.workers:
            raise ValueError(f"Unknown agent '{agent_name}'. Spawn it first.")
        task = SwarmTask(
            task_id=task_id.strip(),
            agent_name=agent_name.strip(),
            prompt=prompt.strip(),
            depends_on=list(depends_on or []),
        )
        self.tasks[task.task_id] = task
        return task

    def _record_trace(self, task: SwarmTask, status: str, detail: str = "") -> None:
        self.trace.append(
            {
                "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                "task_id": task.task_id,
                "agent": task.agent_name,
                "status": status,
                "attempts": task.attempts,
                "elapsed_ms": task.elapsed_ms,
                "depends_on": list(task.depends_on),
                "detail": detail,
            }
        )

    def run_all(
        self,
        executor_fn: Callable[[AgentWorker, SwarmTask, Dict[str, Any]], Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Execute queued tasks in parallel dependency waves with retry & trace logging."""
        completed: Dict[str, Dict[str, Any]] = {}
        pending = dict(self.tasks)

        while pending:
            ready = [
                t for t in pending.values()
                if all(dep in completed for dep in t.depends_on)
            ]
            if not ready:
                for t in pending.values():
                    t.status = "blocked"
                    self._record_trace(t, "blocked", "unresolved dependency or cycle")
                break

            def _run_one(task: SwarmTask) -> tuple[str, Dict[str, Any], float, bool]:
                worker = self.workers[task.agent_name]
                worker.status = "running"
                task.status = "running"
                t0 = time.perf_counter()
                deps_ctx = {d: completed[d] for d in task.depends_on}
                last_err = ""
                for attempt in range(1, self.max_retries + 2):
                    task.attempts = attempt
                    try:
                        res = executor_fn(worker, task, deps_ctx)
                        elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
                        worker.status = "done"
                        task.status = "done"
                        task.result = res
                        task.elapsed_ms = elapsed
                        self._record_trace(task, "done")
                        return task.task_id, res, elapsed, True
                    except Exception as exc:
                        last_err = str(exc)
                elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
                worker.status = "failed"
                task.status = "failed"
                task.elapsed_ms = elapsed
                err_payload = {"ok": False, "error": last_err}
                task.result = err_payload
                self._record_trace(task, "failed", last_err)
                return task.task_id, err_payload, elapsed, False

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(self.max_workers, len(ready))) as pool:
                for tid, res, _elapsed, _ok in pool.map(_run_one, ready):
                    completed[tid] = res
                    pending.pop(tid, None)

        return {
            "ok": len(pending) == 0 and all(t.status == "done" for t in self.tasks.values()),
            "completed_count": len(completed),
            "blocked_count": len(pending),
            "results": completed,
            "workers": {k: {"role": v.role, "status": v.status, "tools": v.allowed_tools} for k, v in self.workers.items()},
            "trace_count": len(self.trace),
        }

    def run_with_router(self, router: Any) -> Dict[str, Any]:
        """Execute queued tasks through an OmniRouter instance with structured JSON handoffs."""
        def _router_exec(worker: AgentWorker, task: SwarmTask, deps_ctx: Dict[str, Any]) -> Dict[str, Any]:
            handoff_txt = f"\nUpstream handoff: {deps_ctx}" if deps_ctx else ""
            prompt = f"[Role: {worker.role} | Tools: {', '.join(worker.allowed_tools) or 'none'}]\n{task.prompt}{handoff_txt}"
            resp = router.chat(prompt, history=[])
            return {
                "agent": worker.name,
                "backend": resp.get("backend"),
                "model": resp.get("model"),
                "reply": resp.get("reply", ""),
                "handoff_keys": sorted(deps_ctx.keys()),
            }

        return self.run_all(_router_exec)

    def status(self) -> Dict[str, Any]:
        return {
            "workers": {k: {"role": v.role, "status": v.status, "tools": v.allowed_tools} for k, v in self.workers.items()},
            "tasks": {
                k: {
                    "agent": t.agent_name,
                    "status": t.status,
                    "attempts": t.attempts,
                    "depends_on": t.depends_on,
                    "elapsed_ms": t.elapsed_ms,
                }
                for k, t in self.tasks.items()
            },
            "trace": list(self.trace),
        }
