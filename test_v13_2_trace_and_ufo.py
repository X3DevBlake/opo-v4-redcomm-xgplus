"""Offline unit tests for OPO v1.3.2: sharper multi-line neon OPO emblem,
clearer spotted pixel cow UFO abduction, and Antigravity Live Trace UI."""

from __future__ import annotations

import io
import unittest

import opo_cli
from opo_cli import OpoCliShell
from thinking_panel import ThinkingPanel
from ui_events import NeuralExpressionUI, UFO_FRAME_COUNT, strip_ansi


class TestTraceAndUfoV132(unittest.TestCase):
    def test_version_is_132(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in opo_cli.VERSION.split(".")), (1, 3, 0))

    def test_crisp_multiline_neon_opo_emblem(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        emblem = ui.render_emblem_banner()
        plain_lines = [strip_ansi(ln) for ln in emblem.splitlines()]
        self.assertGreaterEqual(len(plain_lines), 5)
        self.assertTrue(any("██████" in ln for ln in plain_lines))
        self.assertNotIn("01 OP0", emblem)
        # Coral -> magenta -> violet truecolor codes present
        self.assertIn("\033[38;2;", emblem)
        for ln in plain_lines:
            self.assertLessEqual(len(ln), 52, f"OPO emblem line too wide: {ln!r}")

    def test_ufo_cow_abduction_six_plus_distinct_frames_and_nocolor(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        frames = [ui.render_ufo_banner(frame=i, columns=52) for i in range(UFO_FRAME_COUNT)]
        self.assertGreaterEqual(len(set(frames)), 6)
        for ftxt in frames:
            for ln in [strip_ansi(x) for x in ftxt.splitlines()]:
                self.assertLessEqual(len(ln), 52, f"UFO line too wide: {ln!r}")

        ui_nc = NeuralExpressionUI(mode="neural", env={"NO_COLOR": "1"})
        nc_frame = ui_nc.render_ufo_banner(frame=0, columns=52)
        self.assertNotIn("\033[", nc_frame)
        # Clear half-block silhouette present even in NO_COLOR fallback
        self.assertTrue(any(ch in nc_frame for ch in ("█", "▀", "▄")))

    def test_live_trace_thought_tools_compact_activity_and_markdown(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        thought = ui.render_thought_summary(12, 661, "Inspecting build configuration targets...", columns=52)
        self.assertIn("▸ Thought for 12s, 661 tokens", strip_ansi(thought))
        self.assertIn("Inspecting build", strip_ansi(thought))

        t_ok = ui.render_tool_call("Read", "~/project/android/AndroidManifest.xml", status="ok", columns=52)
        t_warn = ui.render_tool_call("Edit", "~/project/README.md", status="warn", columns=52)
        t_err = ui.render_tool_call("Bash", "python3 -m unittest discover", status="error", columns=52)
        self.assertIn("\033[92m●\033[0m", t_ok)
        self.assertIn("\033[38;2;245;180;65m●\033[0m", t_warn)
        self.assertIn("\033[91m●\033[0m", t_err)
        self.assertIn("(ctrl+o to expand)", strip_ansi(t_ok))
        for line in (t_ok, t_warn, t_err):
            self.assertLessEqual(len(strip_ansi(line)), 52)

        divider = ui.render_compact_divider("Conversation compacted", columns=52)
        self.assertIn("Conversation compacted", strip_ansi(divider))
        self.assertIn("────", strip_ansi(divider))
        self.assertEqual(len(strip_ansi(divider)), 52)

        act = ui.render_activity_line("Running command...", model="local-rule-router", effort="medium", columns=52)
        act_plain = strip_ansi(act)
        self.assertIn("✳ Running command...", act_plain)
        self.assertIn("esc to cancel", act_plain)
        self.assertIn("local-rule-router · medium", act_plain)

        md = ui.format_response_markdown("1. Summary `opo_cli.py`\nUpdated `ui_events.py` cleanly.")
        self.assertIn("\033[96m", md)
        self.assertIn("\033[38;2;224;86;253m", md)

    def test_no_color_trace_and_thinking_panel_and_compact_cli(self) -> None:
        ui_nc = NeuralExpressionUI(mode="neural", env={"NO_COLOR": "1"})
        chunks = [
            ui_nc.render_thought_summary(5, 359, "Scanning", columns=52),
            ui_nc.render_tool_call("Read", "a.py", status="ok", columns=52),
            ui_nc.render_compact_divider("Conversation compacted", columns=52),
            ui_nc.render_activity_line("Running command...", model="m", effort="high", columns=52),
            ui_nc.format_response_markdown("1. Header `foo.py`"),
        ]
        for ch in chunks:
            self.assertNotIn("\033[", ch)

        panel = ThinkingPanel()
        panel.set_stage("verifying", "Checking 52-col Termux layout")
        panel.log_action("read", "ui_events.py", "ok", 14.2)
        panel.log_action("bash", "python3 -m unittest", "ok", 240.0)
        trace = panel.render_live_trace(width=52, use_color=False)
        self.assertIn("▸ Thought for", trace)
        self.assertIn("● Read(ui_events.py)", trace)
        self.assertIn("● Bash(python3 -m unittest)", trace)

        # CLI /compact emits centered divider in non-JSON mode
        buf = io.StringIO()
        shell = OpoCliShell(stdout=buf, stdin=io.StringIO(""), persist_history=False, json_mode=False, env={"NO_COLOR": "1", "TERM_COLUMNS": "52"})
        shell.messages = [{"role": "user", "content": f"m{i}"} for i in range(6)]
        shell.execute_line("/compact")
        self.assertIn("Conversation compacted", strip_ansi(buf.getvalue()))


if __name__ == "__main__":
    unittest.main()
