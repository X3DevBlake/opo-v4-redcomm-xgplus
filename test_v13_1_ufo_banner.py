"""Offline unit tests for OPO v1.3.1 Neon Digital-Code OPO emblem,
multi-frame pixel-art UFO cow-abduction banner, and animated SVG asset."""

from __future__ import annotations

import io
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import opo_cli
from ui_events import NeuralExpressionUI, UFO_FRAME_COUNT, UFO_TAGLINE, strip_ansi


class _FakeTTY(io.StringIO):
    def isatty(self) -> bool:
        return True


class TestUfoBannerV131(unittest.TestCase):
    def test_version_is_131(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in opo_cli.VERSION.split(".")), (1, 3, 0))

    def test_multiframe_distinct_and_52col_termux_fit(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        frames = [ui.render_ufo_banner(frame=i, columns=52) for i in range(UFO_FRAME_COUNT)]
        self.assertGreaterEqual(len(set(frames)), 4)
        for frame_txt in frames:
            plain_lines = [strip_ansi(ln) for ln in frame_txt.splitlines()]
            self.assertTrue(any("▀" in ln for ln in plain_lines))
            self.assertIn(UFO_TAGLINE, plain_lines[-1])
            for ln in plain_lines:
                self.assertLessEqual(len(ln), 52, f"Line exceeds 52 cols: {ln!r}")

    def test_coral_magenta_violet_truecolor_codes(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        banner = ui.render_ufo_banner(frame=0, columns=52)
        emblem = ui.render_emblem_banner()
        hdr = ui.render_header_card("1.3.1", "offline", "local-rule-router", "medium", columns=52)
        # Coral tagline + neon magenta header + violet accent ticks
        self.assertIn("\033[38;2;255;107;107m", banner)
        self.assertIn("\033[38;2;224;86;253m", hdr)
        self.assertIn("\033[38;2;140;94;255m", emblem)
        self.assertIn("0xOPO", strip_ansi(emblem))

    def test_no_color_clean_fallback_and_non_tty_skip(self) -> None:
        ui_nc = NeuralExpressionUI(mode="neural", env={"NO_COLOR": "1"})
        banner = ui_nc.render_ufo_banner(frame=0, columns=52)
        emblem = ui_nc.render_emblem_banner()
        self.assertNotIn("\033[", banner)
        self.assertNotIn("\033[", emblem)
        self.assertIn(UFO_TAGLINE, banner)

        # Non-TTY returns 0 immediately (no delay)
        buf = io.StringIO()
        ui_live = NeuralExpressionUI(mode="neural", use_color=True, env={})
        self.assertEqual(ui_live.animate_ufo_intro(stream=buf, frames=4, delay=0.0), 0)
        self.assertEqual(ui_nc.animate_ufo_intro(stream=_FakeTTY(), frames=4, delay=0.0), 0)

        # Interactive TTY plays requested frames
        tty = _FakeTTY()
        played = ui_live.animate_ufo_intro(stream=tty, frames=4, delay=0.0, columns=52)
        self.assertEqual(played, 4)
        self.assertIn(UFO_TAGLINE, strip_ansi(tty.getvalue()))

    def test_ufo_svg_valid_xml_and_embedded_in_hud(self) -> None:
        svg_path = Path("assets/ufo_abduction.svg")
        self.assertTrue(svg_path.exists())
        svg_text = svg_path.read_text(encoding="utf-8")
        root = ET.fromstring(svg_text)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("OPO", svg_text)
        self.assertIn("cow-lift-1", svg_text)
        self.assertIn("#ff6b6b", svg_text)
        self.assertIn("#e056fd", svg_text)

        hud_text = Path("assets/thinking_hud.html").read_text(encoding="utf-8")
        self.assertIn("Beam locked: opo online!", hud_text)
        self.assertIn("cow-lift-1", hud_text)


if __name__ == "__main__":
    unittest.main()
