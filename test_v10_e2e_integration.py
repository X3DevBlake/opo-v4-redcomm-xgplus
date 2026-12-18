"""Offline end-to-end integration test for the full OPO v1.0.0 stack."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

from benchmarks_runner import BenchmarksRunner
from bft_quorum import run_bft_benchmark
from dev_loop import run_dev_loop
from functions_engine import FunctionSpec, FunctionsEngine
from git_ops import git_checkpoint, git_commit, git_diff
from hud_server import LiveHudServer
import opo_cli
from opo_cli import OpoCliShell
from optical_kvcache import run_kvcache_benchmark
from qkd_hybrid import run_qkd_benchmark
from rsi_runner import RsiSandboxRunner
from skynet_engine import SkynetEngine
from swarm_engine import SwarmEngine
from thinking_panel import ThinkingPanel


class TestOpoV10EndToEnd(unittest.TestCase):
    def test_full_stack_offline_pipeline(self) -> None:
        self.assertTrue(opo_cli.VERSION.startswith("1."))
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)

            # 1) CLI chat + status
            buf = io.StringIO()
            shell = OpoCliShell(
                workspace_root=ws,
                stdout=buf,
                stdin=io.StringIO(""),
                persist_history=False,
                json_mode=True,
                env={},
            )
            shell.execute_line("chat Hello OPO v1.0.0")
            chat_res = json.loads(buf.getvalue())
            self.assertTrue(chat_res.get("ok", True))

            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("status")
            st = json.loads(buf.getvalue())
            self.assertTrue(st["version"].startswith("1."))
            self.assertEqual(st["modules"]["bft_quorum"], "verified_offline")
            self.assertEqual(st["modules"]["optical_kvcache"], "verified_offline")

            # 2) Native function calling validation & dispatch
            reg = FunctionsEngine(is_trusted=lambda: True)
            reg.register(
                FunctionSpec(
                    name="echo_tag",
                    description="Echo tag",
                    parameters={
                        "type": "object",
                        "properties": {"tag": {"type": "string"}},
                        "required": ["tag"],
                    },
                    handler=lambda args: {"ok": True, "echo": args["tag"]},
                )
            )
            f_out = reg.dispatch_one({"name": "echo_tag", "arguments": {"tag": "v1.0.0"}})
            self.assertTrue(f_out["ok"])

            # 3) Swarm dependency-wave handoff
            swarm = SwarmEngine()
            swarm.spawn_agent("planner", "Plan step")
            swarm.spawn_agent("verifier", "Verify step")
            swarm.enqueue_task("t1", "planner", "plan")
            swarm.enqueue_task("t2", "verifier", "verify", depends_on=["t1"])
            sw_res = swarm.run_all(
                executor_fn=lambda worker, task, deps: {
                    "ok": True,
                    "worker": worker.name,
                    "task": task.task_id,
                },
            )
            self.assertTrue(sw_res["ok"])
            self.assertEqual(sw_res["completed_count"], 2)

            # 4) Dev loop edit-test-rollback + git checkpoint/diff
            subprocess.run(["git", "init"], cwd=str(ws), capture_output=True, check=True)
            subprocess.run(["git", "config", "user.email", "opo@example.local"], cwd=str(ws), capture_output=True, check=True)
            subprocess.run(["git", "config", "user.name", "OPO Test"], cwd=str(ws), capture_output=True, check=True)
            target = ws / "mod.py"
            target.write_text("VAL = 1\n", encoding="utf-8")
            self.assertTrue(git_commit(ws, "e2e init")["ok"])
            self.assertTrue(git_checkpoint(ws, "e2e-base")["ok"])

            loop_res = run_dev_loop(
                workspace_root=ws,
                target_files=[target],
                test_command=[sys.executable, "-B", "-c", "import mod; assert mod.VAL == 2"],
                fix_fn=lambda it, out, tb: (target.write_text("VAL = 2\n", encoding="utf-8") or True),
                max_iters=2,
            )
            self.assertTrue(loop_res["passed"])
            self.assertTrue(git_diff(ws)["ok"])

            # 5) ThinkingPanel + LiveHudServer SSE endpoint
            panel = ThinkingPanel(effort="max", boost=True)
            panel.set_stage("verifying", "Running v1.0.0 E2E")
            panel.add_step("Verify subsystems", status="done")
            panel.log_action("e2e", "full_stack", outcome="ok", duration_ms=1.0)
            srv = LiveHudServer(get_state=panel.to_state_dict, render_html=panel.build_hud_html, port=0)
            url = srv.start()
            try:
                with urllib.request.urlopen(url + "state", timeout=3) as resp:
                    hud_state = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(hud_state["stage"], "verifying")
                    self.assertTrue(hud_state["boost"])
            finally:
                srv.stop()

            # 6) Skynet dry-run + 2-tier safety + double-Esc kill switch
            sk = SkynetEngine(log_path=ws / "sk.json", memory_path=ws / "sk_mem.json", zero_retention=True)
            self.assertTrue(sk.execute_action("click", {"x": 5, "y": 5}, dry_run=True)["ok"])
            self.assertFalse(sk.execute_action("type", {"text": "rm -rf /"}, dry_run=True)["ok"])
            sk.register_escape_press(timestamp=1.0)
            self.assertTrue(sk.register_escape_press(timestamp=1.4)["stopped"])

            # 7) Core verified_offline subsystem benchmarks + BenchmarksRunner + RSI zero-regression gate
            qkd_b = run_qkd_benchmark(frames=20)
            self.assertEqual(qkd_b["frames_verified"], 20)
            bft_b = run_bft_benchmark(rounds=6, n_nodes=4, f_faults=1)
            self.assertTrue(bft_b["safety_ok"])
            kv_b = run_kvcache_benchmark(num_pages=12, page_size_mb=16.0)
            self.assertTrue(kv_b["all_budgets_ok"])

            br = BenchmarksRunner(leaderboard_path=ws / "leaderboard.json")
            smoke = br.run_all_smoke(backend="offline", model="local-rule-router", effort="medium")
            self.assertTrue(smoke["ok"])
            self.assertGreaterEqual(smoke["pass_rate"], 0.8)

            rsi = RsiSandboxRunner(promote_dir=ws / "rsi_promoted")
            report = rsi.evaluate_and_promote(
                candidate_name="e2e-skill",
                candidate_content=(
                    "---\n"
                    "name: e2e-skill\n"
                    "description: Verified end-to-end integration skill for OPO v1.0.0 offline release checks.\n"
                    "---\n"
                    "# E2E Integration Skill\n\n"
                    "Run offline verification across CLI, functions, swarm, dev loop, git ops, HUD SSE, Skynet, QKD, BFT, KV-cache, and benchmarks.\n"
                ),
                baseline_content="---\nname: e2e-skill\ndescription: Base\n---\n# Body\n\nBase.\n",
                promote_on_pass=True,
            )
            self.assertTrue(report.promoted)


if __name__ == "__main__":
    unittest.main()
