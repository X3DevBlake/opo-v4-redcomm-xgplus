"""Offline unit & integration tests for v0.5.0 Neural Expression UI, Skynet, Presets, Swarm v0.5, and Skill scaffold."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, Optional

from omni_router import MODEL_PRESETS, OmniRouter, apply_preset, is_rate_limit_error
from opo_cli import OpoCliShell
from skynet_engine import SkynetEngine, validate_skynet_action
from swarm_engine import SwarmEngine
from ui_events import NEURAL_STATES, NeuralExpressionUI


class TestNeuralExpressionUI(unittest.TestCase):
    def test_modes_and_all_states(self) -> None:
        events = []
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        ui.subscribe(lambda ev: events.append(ev.to_dict()))
        for st in NEURAL_STATES:
            out = ui.render(st, detail="testing", confidence=0.88, columns=80)
            self.assertIn("\033[", out)
            self.assertIn("88%", out)
        self.assertEqual(len(events), len(NEURAL_STATES))

        ui.set_mode("minimal")
        m_out = ui.render("thinking", detail="deep")
        self.assertNotIn("\033[", m_out)
        self.assertIn("thinking", m_out)

        ui.set_mode("classic")
        c_out = ui.render("verifying", detail="suite")
        self.assertTrue(c_out.startswith("[VERIFY]"))

    def test_no_color_and_narrow_termux_width(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={"NO_COLOR": "1", "TERM_COLUMNS": "36"})
        out = ui.render("swarming", detail="running very long wave orchestration task name")
        self.assertNotIn("\033[", out)
        self.assertLessEqual(len(out), 36)

        bar = ui.render_status_bar("0.5.0", "nvidia", "meta/llama-3.1-70b-instruct", "max", 4, 210, False, columns=40)
        self.assertLessEqual(len(bar), 40)


class TestSkynetEngine(unittest.TestCase):
    def test_validation_dry_run_and_gates(self) -> None:
        ok, _ = validate_skynet_action("click", {"x": 10, "y": 20})
        self.assertTrue(ok)
        bad, errs = validate_skynet_action("click", {"x": 10})
        self.assertFalse(bad)
        self.assertTrue(errs)

        with tempfile.TemporaryDirectory() as tmp:
            trusted = {"val": False}
            sk = SkynetEngine(log_path=Path(tmp) / "skynet_log.json", is_trusted=lambda: trusted["val"], dry_run_default=True)
            dry = sk.execute_action("type", {"text": "hello"})
            self.assertTrue(dry["ok"])
            self.assertEqual(dry["mode"], "dry_run")
            self.assertFalse(dry["executed"])

            # Live without trust blocked
            blocked1 = sk.execute_action("screenshot", {}, dry_run=False, confirmed=True)
            self.assertFalse(blocked1["ok"])
            self.assertEqual(blocked1["error"], "workspace_not_trusted")

            # Live with trust but without explicit confirmation blocked
            trusted["val"] = True
            blocked2 = sk.execute_action("screenshot", {}, dry_run=False, confirmed=False)
            self.assertFalse(blocked2["ok"])
            self.assertEqual(blocked2["error"], "interactive_confirmation_required")

            # Live with trust + explicit confirmation succeeds and logs
            ok_live = sk.execute_action("termux_intent", {"action": "VIEW"}, dry_run=False, confirmed=True)
            self.assertTrue(ok_live["ok"])
            self.assertEqual(ok_live["mode"], "live_gated")
            self.assertEqual(len(sk.load_log()), 2)


class TestSwarmAndPresetsV05(unittest.TestCase):
    def test_swarm_retry_handoff_and_trace(self) -> None:
        attempts = {"n": 0}
        sw = SwarmEngine(max_retries=1)
        sw.spawn_agent("w1", "Producer", ["status"])
        sw.spawn_agent("w2", "Consumer", ["search_rag"])
        sw.enqueue_task("p1", "w1", "produce")
        sw.enqueue_task("c1", "w2", "consume", depends_on=["p1"])

        def flaky(worker, task, deps):
            if task.task_id == "p1" and attempts["n"] == 0:
                attempts["n"] += 1
                raise RuntimeError("transient blip")
            return {"ok": True, "got": list(deps.keys())}

        res = sw.run_all(flaky)
        self.assertTrue(res["ok"])
        self.assertEqual(res["trace_count"], 2)
        self.assertEqual(sw.status()["tasks"]["p1"]["attempts"], 2)
        self.assertEqual(res["results"]["c1"]["got"], ["p1"])

    def test_swarm_run_with_router(self) -> None:
        def fake_post(url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
            return {"choices": [{"message": {"content": "worker ok"}}]}

        router = OmniRouter(env={"NVIDIA_API_KEY": "test-only-placeholder"}, http_post=fake_post)
        sw = SwarmEngine()
        sw.spawn_agent("coder", "Write code", ["functions"])
        sw.enqueue_task("t1", "coder", "hello")
        res = sw.run_with_router(router)
        self.assertTrue(res["ok"])
        self.assertEqual(res["results"]["t1"]["backend"], "nvidia")

    def test_presets_and_rate_limit_helper(self) -> None:
        router = OmniRouter(env={})
        self.assertIn("nvidia-reasoning", MODEL_PRESETS)
        out = apply_preset(router, "nvidia-reasoning")
        self.assertEqual(out["backend"], "nvidia")
        self.assertEqual(out["effort"], "max")
        self.assertTrue(is_rate_limit_error("HTTP Error 429: Too Many Requests"))
        self.assertFalse(is_rate_limit_error("connection reset"))


class TestCliV05Commands(unittest.TestCase):
    def test_ui_preset_skill_skynet_and_suggestions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            buf = io.StringIO()
            shell = OpoCliShell(
                workspace_root=root,
                stdout=buf,
                stdin=io.StringIO(""),
                persist_history=False,
                json_mode=True,
                env={"NO_COLOR": "1"},
            )
            for cmd in (
                "/ui minimal",
                "/ui classic",
                "/ui neural",
                "/preset nvidia-fast",
                "/skill new opo-demo-skill",
                "/skynet dry-run type hello",
                "/skynet log",
                "/context",
            ):
                buf.truncate(0)
                buf.seek(0)
                shell.execute_line(cmd)
                data = json.loads(buf.getvalue())
                self.assertTrue(data["ok"], f"{cmd} failed: {data}")

            self.assertTrue((root / "skills" / "opo-demo-skill" / "SKILL.md").is_file())

            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("/sky")
            err = json.loads(buf.getvalue())
            self.assertFalse(err["ok"])
            self.assertIn("/skynet", err["error"])


if __name__ == "__main__":
    unittest.main()
