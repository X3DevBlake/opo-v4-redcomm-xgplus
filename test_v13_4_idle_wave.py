"""Offline unit tests for OPO v1.3.4 Gemini-Studio-style idle aurora shimmer wave."""

from __future__ import annotations

import unittest
from html.parser import HTMLParser
from pathlib import Path

import opo_cli
from ui_events import IDLE_WAVE_FRAMES, NeuralExpressionUI, strip_ansi


class _SimpleHTMLCheck(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag: str, attrs) -> None:
        self.tags.append(tag)


class TestIdleWaveV134(unittest.TestCase):
    def test_version_is_134(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in opo_cli.VERSION.split(".")), (1, 3, 4))

    def test_six_plus_distinct_frames_and_52col_fit(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        frames = [ui.render_idle_prompt_wave(frame=i, width=52) for i in range(IDLE_WAVE_FRAMES)]
        self.assertGreaterEqual(len(set(frames)), 6)
        for ftxt in frames:
            lines = [strip_ansi(ln) for ln in ftxt.splitlines()]
            self.assertEqual(len(lines), 2)
            for ln in lines:
                self.assertEqual(len(ln), 52, f"Expected exact 52-col wave line, got {len(ln)}: {ln!r}")

    def test_truecolor_ansi_gradient_and_no_color_fallback(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        wave = ui.render_idle_prompt_wave(frame=2, width=52)
        self.assertIn("\033[38;2;", wave)
        self.assertTrue(any(ch in strip_ansi(wave) for ch in ("·", "∙", "•", "✦")))
        self.assertTrue(any(ch in strip_ansi(wave) for ch in ("▔", "─")))

        ui_nc = NeuralExpressionUI(mode="neural", env={"NO_COLOR": "1"})
        wave_nc = ui_nc.render_idle_prompt_wave(frame=2, width=52)
        self.assertNotIn("\033[", wave_nc)
        self.assertEqual(len(wave_nc.splitlines()), 2)

    def test_hud_html_structure_and_aurora_strip(self) -> None:
        hud = Path("assets/thinking_hud.html").read_text(encoding="utf-8")
        parser = _SimpleHTMLCheck()
        parser.feed(hud)
        for required_tag in ("html", "head", "body", "style", "svg"):
            self.assertIn(required_tag, parser.tags)
        self.assertIn("aurora-strip", hud)
        self.assertIn("auroraFlow", hud)
        self.assertIn("#ff6b6b", hud)
        self.assertIn("#48dbfb", hud)


if __name__ == "__main__":
    unittest.main()
