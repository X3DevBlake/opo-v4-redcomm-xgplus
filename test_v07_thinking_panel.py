"""Offline unit tests for Animated SVG Thinking Vector & Antigravity-Style Reasoning Panel (v0.7.0)."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from opo_cli import OpoCliShell
from thinking_panel import COGNITIVE_STATES, ThinkingPanel


class TestThinkingPanelAndSvg(unittest.TestCase):
    def test_stage_plan_and_completed_actions(self) -> None:
        panel = ThinkingPanel(effort="high", boost=True)
        panel.set_stage("planning", "Breaking task into steps")
        s1 = panel.add_step("Read config")
        s2 = panel.add_step("Run offline tests")
        s3 = panel.add_step("Package archive")

        self.assertTrue(panel.set_step_status(s1["id"], "done"))
        self.assertTrue(panel.set_step_status(s2["id"], "active"))
        self.assertTrue(panel.set_step_status(s3["id"], "failed"))
        self.assertFalse(panel.set_step_status(99, "done"))

        panel.log_action("read_file", "pyproject.toml", outcome="ok", duration_ms=1.4)
        panel.log_action("exec", "unittest", outcome="ok", duration_ms=685.2)

        state = panel.to_state_dict()
        self.assertEqual(state["stage"], "planning")
        self.assertEqual(state["effort"], "high")
        self.assertTrue(state["boost"])
        self.assertEqual([s["status"] for s in state["plan"]], ["done", "active", "failed"])
        self.assertEqual(len(state["actions"]), 2)
        self.assertIn("verifying", COGNITIVE_STATES)

        with self.assertRaises(ValueError):
            panel.set_stage("invalid_stage")

    def test_svg_and_hud_html_generation(self) -> None:
        svg_path = Path(__file__).resolve().parent / "assets" / "neural_thinking.svg"
        self.assertTrue(svg_path.is_file())
        svg_txt = svg_path.read_text(encoding="utf-8")
        for state in COGNITIVE_STATES:
            self.assertIn(f".state-{state}", svg_txt)

        panel = ThinkingPanel(effort="max", boost=True)
        panel.set_stage("verifying", "Running benchmark checks")
        panel.add_step("Verify tests", status="done")
        panel.log_action("tool", "benchmarks_runner", outcome="ok", duration_ms=12.5)

        with tempfile.TemporaryDirectory() as tmp:
            hud_path = panel.write_hud_html(Path(tmp) / "thinking_hud.html", svg_path=svg_path)
            html_txt = hud_path.read_text(encoding="utf-8")
            self.assertIn('data-state="verifying"', html_txt)
            self.assertIn("state-verifying", html_txt)
            self.assertIn("BOOST", html_txt)
            self.assertIn("Verify tests", html_txt)
            self.assertIn("benchmarks_runner", html_txt)
            self.assertIn('id="opo-reasoning-state"', html_txt)

    def test_terminal_narrow_width_and_no_color(self) -> None:
        panel = ThinkingPanel(effort="medium", boost=False)
        panel.set_stage("coding", "Implementing reasoning panel with long description text for wrapping")
        panel.add_step("Step with a very long title to test narrow Termux width truncation", status="active")
        panel.log_action("write_file", "thinking_panel.py", outcome="ok", duration_ms=2.3)

        plain = panel.render_terminal(width=40, use_color=False)
        self.assertNotIn("\033[", plain)
        for line in plain.splitlines():
            self.assertLessEqual(len(line), 40)

        colored = panel.render_terminal(width=80, use_color=True)
        self.assertIn("\033[", colored)
        trace = panel.render_trace(width=50, use_color=False)
        self.assertIn("thinking_panel.py", trace)

    def test_cli_plan_trace_and_hud_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            buf = io.StringIO()
            shell = OpoCliShell(
                workspace_root=ws,
                stdout=buf,
                stdin=io.StringIO(""),
                persist_history=False,
                json_mode=True,
                env={"NO_COLOR": "1"},
            )

            def _run(cmd: str) -> dict:
                buf.truncate(0)
                buf.seek(0)
                shell.execute_line(cmd)
                return json.loads(buf.getvalue())

            add_res = _run("/plan add Build animated SVG vector")
            self.assertTrue(add_res["ok"])
            self.assertEqual(len(add_res["plan"]), 1)

            done_res = _run("/plan done 1")
            self.assertTrue(done_res["ok"])
            self.assertEqual(done_res["plan"][0]["status"], "done")

            trace_res = _run("/trace")
            self.assertTrue(trace_res["ok"])
            self.assertIn("actions", trace_res)

            hud_res = _run("/hud dry-run")
            self.assertTrue(hud_res["ok"])
            self.assertTrue(Path(hud_res["hud_path"]).is_file())


if __name__ == "__main__":
    unittest.main()
