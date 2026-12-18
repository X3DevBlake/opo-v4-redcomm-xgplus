"""Offline unit & integration tests for v0.4.0 functions_engine, benchmarks_runner, and swarm_engine."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks_runner import BenchmarksRunner, majority_vote
from functions_engine import FunctionSpec, FunctionsEngine, validate_arguments
from omni_router import thinking_budget_params
from opo_cli import OpoCliShell
from rsi_runner import RsiSandboxRunner
from swarm_engine import SwarmEngine


class TestFunctionsEngine(unittest.TestCase):
    def test_schema_export_all_providers(self) -> None:
        eng = FunctionsEngine()
        eng.register(
            FunctionSpec(
                name="echo",
                description="Echo text",
                parameters={
                    "type": "object",
                    "properties": {"text": {"type": "string"}, "count": {"type": "integer", "minimum": 1}},
                    "required": ["text"],
                },
                handler=lambda a: {"echo": a["text"]},
            )
        )
        self.assertEqual(eng.export_schemas("openai")[0]["type"], "function")
        self.assertEqual(eng.export_schemas("nvidia")[0]["type"], "function")
        self.assertEqual(eng.export_schemas("ollama")[0]["type"], "function")
        self.assertIn("parameters", eng.export_schemas("gemini")[0])
        self.assertIn("input_schema", eng.export_schemas("anthropic")[0])

    def test_strict_validation_and_permission_gate(self) -> None:
        trusted = {"val": False}
        eng = FunctionsEngine(is_trusted=lambda: trusted["val"])
        eng.register(
            FunctionSpec(
                name="privileged",
                description="Needs trust",
                parameters={
                    "type": "object",
                    "properties": {"level": {"type": "integer", "minimum": 1, "maximum": 5}},
                    "required": ["level"],
                },
                handler=lambda a: {"level": a["level"]},
                requires_permission=True,
            )
        )
        ok, errs = validate_arguments(eng.list_specs()[0].parameters, {"level": 10})
        self.assertFalse(ok)
        self.assertTrue(errs)

        denied = eng.dispatch_one({"id": "1", "name": "privileged", "arguments": {"level": 2}})
        self.assertFalse(denied["ok"])
        self.assertEqual(denied["error"], "permission_denied_untrusted_workspace")

        trusted["val"] = True
        allowed = eng.dispatch_one({"id": "2", "name": "privileged", "arguments": {"level": 2}})
        self.assertTrue(allowed["ok"])
        self.assertEqual(allowed["result"]["level"], 2)

    def test_parallel_dispatch_and_retry_recovery(self) -> None:
        eng = FunctionsEngine()
        eng.register(
            FunctionSpec(
                name="double",
                description="Double an integer",
                parameters={
                    "type": "object",
                    "properties": {"n": {"type": "integer"}},
                    "required": ["n"],
                },
                handler=lambda a: {"val": a["n"] * 2},
            )
        )
        results = eng.dispatch_parallel(
            [
                {"id": "a", "name": "double", "arguments": {"n": 3}},
                {"id": "b", "name": "double", "arguments": {"n": 7}},
            ]
        )
        self.assertEqual([r["id"] for r in results], ["a", "b"])
        self.assertEqual([r["result"]["val"] for r in results], [6, 14])

        # Malformed JSON repaired on retry
        recovered = eng.execute_with_retry(
            {"id": "r1", "name": "double", "arguments": "{bad json"},
            repair_fn=lambda call, _err: {**call, "arguments": {"n": 5}},
            max_retries=2,
        )
        self.assertTrue(recovered["ok"])
        self.assertEqual(recovered["attempts"], 2)
        self.assertEqual(recovered["result"]["val"], 10)


class TestBenchmarksRunnerAndRsiGate(unittest.TestCase):
    def test_offline_smoke_all_5_suites_and_leaderboard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lb = Path(tmp) / "benchmark_leaderboard.json"
            runner = BenchmarksRunner(lb)
            res = runner.run_all_smoke(effort="max", boost=True)
            self.assertTrue(res["ok"])
            self.assertEqual(res["run_mode"], "offline_smoke")
            self.assertEqual(res["suites_run"], 5)
            self.assertEqual(res["pass_rate"], 1.0)
            for r in res["results"]:
                runner.record_run(r)
            rows = runner.load_leaderboard()
            self.assertEqual(len(rows), 5)
            self.assertTrue(all(r["run_mode"] == "offline_smoke" for r in rows))

            # official_live without API callback refuses cleanly (never fabricates scores)
            live = runner.run_suite("bfcl", mode="official_live")
            self.assertFalse(live["ok"])
            self.assertEqual(live["run_mode"], "official_live")

    def test_majority_vote_and_rsi_promotion_gate(self) -> None:
        self.assertEqual(majority_vote(["A", "B", "B", "C"]), "B")
        base = {"run_mode": "offline_smoke", "pass_rate": 0.5, "cases": [{"id": "c1", "passed": True}, {"id": "c2", "passed": False}]}
        improved = {"run_mode": "offline_smoke", "pass_rate": 1.0, "cases": [{"id": "c1", "passed": True}, {"id": "c2", "passed": True}]}
        regressed = {"run_mode": "offline_smoke", "pass_rate": 0.5, "cases": [{"id": "c1", "passed": False}, {"id": "c2", "passed": True}]}

        rsi = RsiSandboxRunner()
        g_ok = rsi.evaluate_benchmark_promotion("cand_ok", base, improved)
        self.assertTrue(g_ok["promote"])
        self.assertEqual(g_ok["status"], "promoted")

        g_bad = rsi.evaluate_benchmark_promotion("cand_reg", base, regressed)
        self.assertFalse(g_bad["promote"])
        self.assertEqual(g_bad["status"], "quarantined")
        self.assertIn("c1", g_bad["regressions"])


class TestSwarmAndThinkingParams(unittest.TestCase):
    def test_swarm_dependency_waves(self) -> None:
        sw = SwarmEngine()
        sw.spawn_agent("a1", "Stage 1", ["status"])
        sw.spawn_agent("a2", "Stage 1", ["search_rag"])
        sw.spawn_agent("agg", "Aggregator", ["benchmarks"])
        sw.enqueue_task("t1", "a1", "collect status")
        sw.enqueue_task("t2", "a2", "collect rag")
        sw.enqueue_task("t3", "agg", "combine", depends_on=["t1", "t2"])

        res = sw.run_all(lambda w, t, deps: {"agent": w.name, "deps": sorted(deps.keys())})
        self.assertTrue(res["ok"])
        self.assertEqual(res["completed_count"], 3)
        self.assertEqual(res["blocked_count"], 0)
        self.assertEqual(res["results"]["t3"]["deps"], ["t1", "t2"])

    def test_thinking_budget_mapping(self) -> None:
        self.assertEqual(thinking_budget_params("openai", "max")["reasoning_effort"], "high")
        self.assertEqual(thinking_budget_params("anthropic", "max")["thinking"]["budget_tokens"], 8192)
        self.assertEqual(thinking_budget_params("gemini", "high", boost=True)["thinkingConfig"]["thinkingBudget"], 4096)

    def test_cli_v04_slash_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            shell = OpoCliShell(
                workspace_root=Path(tmp),
                stdout=buf,
                stdin=io.StringIO(""),
                persist_history=False,
                json_mode=True,
                env={},
            )
            for cmd in ("/functions openai", "/bench all smoke", "/leaderboard", "/swarm check stack"):
                buf.truncate(0)
                buf.seek(0)
                shell.execute_line(cmd)
                data = json.loads(buf.getvalue())
                self.assertTrue(data["ok"], f"{cmd} failed: {data}")


if __name__ == "__main__":
    unittest.main()
