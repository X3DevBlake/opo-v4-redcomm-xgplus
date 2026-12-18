"""Offline unit tests for OPO v1.3.4 fluid 2D UFO abduction cycle:
hover/swoop x+y motion, beam-on-only abduction, fly-away/return, and herd respawn."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from ui_events import NeuralExpressionUI, UFO_CYCLE_FRAMES, strip_ansi, ufo_frame_state


class TestFluidUfoCycleV134(unittest.TestCase):
    def test_smooth_2d_motion_both_x_reversals_and_y(self) -> None:
        states = [ufo_frame_state(f) for f in range(UFO_CYCLE_FRAMES)]
        xs = [s["x"] for s in states]
        ys = [s["y"] for s in states]
        # Both horizontal reversals (left/right) and vertical bob/swoop occur
        self.assertGreater(max(xs) - min(xs), 40.0)
        self.assertGreater(max(ys) - min(ys), 3)
        deltas = [b - a for a, b in zip(xs, xs[1:])]
        self.assertTrue(any(d > 0 for d in deltas))
        self.assertTrue(any(d < 0 for d in deltas))

    def test_beam_on_only_during_abduction_phase(self) -> None:
        seen_phases = set()
        for f in range(UFO_CYCLE_FRAMES):
            st = ufo_frame_state(f)
            seen_phases.add(st["phase"])
            if st["phase"] == "abduct":
                self.assertTrue(st["beam_on"], f"Beam must be ON during abduct (frame {f})")
            else:
                self.assertFalse(st["beam_on"], f"Beam must be OFF during {st['phase']} (frame {f})")
        self.assertEqual(seen_phases, {"approach", "abduct", "fly_away", "return", "respawn"})

    def test_herd_respawn_after_all_cows_cleared(self) -> None:
        # At frame 46 (after cow 2 abducted), all 3 cows are abducted
        end_wave0 = ufo_frame_state(44)
        self.assertTrue(all(c["status"] == "abducted" for c in end_wave0["cow_states"]))
        # Frame 47 is respawn phase: fresh herd on ground
        respawn = ufo_frame_state(47)
        self.assertEqual(respawn["phase"], "respawn")
        self.assertTrue(all(c["status"] == "ground" for c in respawn["cow_states"]))
        # Frame 48 begins herd_wave == 1 with all cows reset to ground
        wave1 = ufo_frame_state(48)
        self.assertEqual(wave1["herd_wave"], 1)
        self.assertTrue(all(c["status"] == "ground" for c in wave1["cow_states"]))

    def test_banner_renders_beam_off_vs_beam_on_cleanly(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        approach_txt = ui.render_ufo_banner(frame=1, columns=52)
        abduct_txt = ui.render_ufo_banner(frame=6, columns=52)
        # Pale-yellow/white beam RGB appears in abduct frame, absent in approach frame
        self.assertNotIn("232;238;178", approach_txt)
        self.assertIn("232;238;178", abduct_txt)
        for txt in (approach_txt, abduct_txt):
            for ln in [strip_ansi(x) for x in txt.splitlines()]:
                self.assertLessEqual(len(ln), 52)

    def test_svg_xml_valid_with_fluid_cycle_and_beam_toggle(self) -> None:
        svg_txt = Path("assets/ufo_abduction.svg").read_text(encoding="utf-8")
        root = ET.fromstring(svg_txt)
        self.assertTrue(root.tag.endswith("svg"))
        for token in ("ufoFluidCycle", "beamOnlyAbduct", "herdCow1", "herdCow2", "herdCow3"):
            self.assertIn(token, svg_txt)


if __name__ == "__main__":
    unittest.main()
