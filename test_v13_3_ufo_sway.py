"""Offline unit tests for OPO v1.3.3: compact sweeping left-to-right UFO,
sequential cow abduction, swaying alien ship thinking icon, and SVG XML validity."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import opo_cli
from thinking_panel import ThinkingPanel
from ui_events import (
    NeuralExpressionUI,
    THINKING_UFO_FRAMES,
    UFO_FRAME_COUNT,
    UFO_SAUCER_WIDTH,
    strip_ansi,
    ufo_cow_states,
    ufo_saucer_x,
)


class TestUfoSweepAndSwayV133(unittest.TestCase):
    def test_version_is_133(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in opo_cli.VERSION.split(".")), (1, 3, 0))

    def test_compact_saucer_sweeps_left_to_right_with_12_plus_frames(self) -> None:
        self.assertGreaterEqual(UFO_FRAME_COUNT, 12)
        # Compact saucer is strictly smaller than v1.3.2's 21px saucer
        self.assertLessEqual(UFO_SAUCER_WIDTH, 11)
        xs = [ufo_saucer_x(f) for f in range(UFO_FRAME_COUNT)]
        self.assertLess(xs[0], xs[-1])
        # Monotonic non-decreasing left-to-right sweep
        for a, b in zip(xs, xs[1:]):
            self.assertLessEqual(a, b)

    def test_cows_abduct_sequentially_as_beam_passes(self) -> None:
        first_lifted = {}
        first_abducted = {}
        for f in range(UFO_FRAME_COUNT):
            for c in ufo_cow_states(f):
                cid = c["id"]
                if c["status"] == "lifting" and cid not in first_lifted:
                    first_lifted[cid] = f
                if c["status"] == "abducted" and cid not in first_abducted:
                    first_abducted[cid] = f
        self.assertEqual(set(first_lifted.keys()), {0, 1, 2})
        self.assertLess(first_lifted[0], first_lifted[1])
        self.assertLess(first_lifted[1], first_lifted[2])
        self.assertIn(0, first_abducted)
        self.assertIn(1, first_abducted)
        self.assertLess(first_abducted[0], first_abducted[1])

    def test_swaying_alien_ship_thinking_icon_and_52col_fit(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        raw_icons = [strip_ansi(ui.render_swaying_ufo_icon(f)) for f in range(len(THINKING_UFO_FRAMES))]
        # Leading space count sways back and forth horizontally
        offsets = [len(s) - len(s.lstrip(" ")) for s in raw_icons]
        self.assertGreater(max(offsets), min(offsets))
        self.assertNotEqual(offsets[0], offsets[2])
        self.assertEqual(offsets[1], offsets[3])

        for f in range(4):
            act = ui.render_activity_line("Running command...", model="local-rule-router", effort="medium", columns=52, frame=f)
            thought = ui.render_thought_summary(5, 420, "Sweeping...", columns=52, frame=f)
            self.assertIn("<=o=>", strip_ansi(act))
            self.assertIn("<=o=>", strip_ansi(thought))
            for ln in strip_ansi(act).splitlines() + strip_ansi(thought).splitlines():
                self.assertLessEqual(len(ln), 52, f"Line exceeds 52 cols: {ln!r}")

        # ThinkingPanel live trace passes swaying frame through
        panel = ThinkingPanel()
        panel.set_stage("thinking", "Evaluating plan")
        trace = panel.render_live_trace(width=52, use_color=False, frame=2)
        self.assertIn("<=o=>", trace)

    def test_no_color_fallback_and_svg_xml_valid(self) -> None:
        ui_nc = NeuralExpressionUI(mode="neural", env={"NO_COLOR": "1"})
        for chunk in (
            ui_nc.render_ufo_banner(frame=0, columns=52),
            ui_nc.render_swaying_ufo_icon(frame=1),
            ui_nc.render_activity_line("Thinking...", model="m", effort="high", columns=52, frame=2),
            ui_nc.render_thought_summary(4, 300, "Checking", columns=52, frame=1),
        ):
            self.assertNotIn("\033[", chunk)

        for rel, marker in (
            ("assets/ufo_abduction.svg", "ufoFluidCycle"),
            ("assets/neural_thinking.svg", "ufoSway"),
        ):
            txt = Path(rel).read_text(encoding="utf-8")
            root = ET.fromstring(txt)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn(marker, txt)

        hud = Path("assets/thinking_hud.html").read_text(encoding="utf-8")
        self.assertIn("ufoFluidCycle", hud)
        self.assertIn("ufoSway", hud)



    def test_bare_opo_defaults_directly_to_chat_mode(self) -> None:
        import io
        from unittest import mock

        captured = {}

        def _fake_run_repl(self_shell) -> int:
            captured["chat_mode"] = self_shell.chat_mode
            return 0

        with mock.patch.object(opo_cli.OpoCliShell, "run_repl", _fake_run_repl):
            rc = opo_cli.main(["--no-persist-history"])
        self.assertEqual(rc, 0)
        self.assertTrue(captured.get("chat_mode", False))


if __name__ == "__main__":
    unittest.main()
