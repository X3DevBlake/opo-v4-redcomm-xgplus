"""Offline unit tests for OPO v1.3.0 exact Antigravity CLI 1.5.32 visual parity,
interactive SlashPicker, 3 sub-views (/agents, /artifact, /usage), and new command aliases."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

import opo_cli
from opo_cli import OpoCliShell, SLASH_COMMANDS
from slash_picker import AGENT_MODES, SlashPicker, cycle_agent_mode
from ui_events import NeuralExpressionUI, strip_ansi


class TestAntigravityParityV13(unittest.TestCase):
    def test_truecolor_emblem_header_notice_and_hairline_composer(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        hdr = ui.render_header_card(
            version="1.3.0",
            backend="offline",
            model="local-rule-router",
            effort="medium",
            columns=52,
            cwd="/home/user/proj",
        )
        # Truecolor 24-bit half-block emblem present, no heavy box border, no emails
        self.assertIn("\033[38;2;", hdr)
        self.assertTrue(any(ch in hdr for ch in ("▀", "▄", "█")))
        self.assertIn("OPO CLI v1.3.0", strip_ansi(hdr))
        self.assertIn("local / env-configured", strip_ansi(hdr))
        self.assertNotIn("╭", hdr)
        self.assertNotIn("@", strip_ansi(hdr))

        notice = ui.render_notice_card(agent_mode="Auto", columns=52)
        self.assertIn("│", notice)
        self.assertIn("Auto is now the default agent mode", strip_ansi(notice))
        self.assertIn("Shift+Tab", strip_ansi(notice))
        self.assertIn("esc to dismiss", strip_ansi(notice))

        comp = ui.render_composer_frame(
            chat_mode=True,
            model="local-rule-router",
            effort="medium",
            columns=52,
            include_footer=True,
        )
        comp_lines = [strip_ansi(ln) for ln in comp.splitlines()]
        self.assertEqual(len(comp_lines[0]), 52)
        self.assertTrue(comp_lines[1].startswith("> "))
        self.assertIn("? for shortcuts", comp_lines[3])
        self.assertIn("local-rule-router · medium", comp_lines[3])

    def test_no_color_clean_fallback(self) -> None:
        ui = NeuralExpressionUI(mode="neural", env={"NO_COLOR": "1"})
        hdr = ui.render_header_card("1.3.0", "offline", "local-rule-router", "medium", columns=52)
        notice = ui.render_notice_card("Auto", columns=52)
        comp = ui.render_composer_frame(True, "local-rule-router", "medium", columns=52)
        for chunk in (hdr, notice, comp):
            self.assertNotIn("\033[", chunk)

    def test_slash_picker_filter_scroll_window_and_mode_cycle(self) -> None:
        picker = SlashPicker(SLASH_COMMANDS, window_size=5)
        rendered_top = strip_ansi(picker.render_dropdown(model="local-rule-router", effort="medium", columns=52))
        self.assertIn("↓ ", rendered_top)
        self.assertIn("more", rendered_top)
        self.assertIn("↑/↓ Navigate · enter Select · tab Complete", rendered_top)
        self.assertIn("esc to cancel", rendered_top)
        self.assertIn("local-rule-router · medium", rendered_top)

        picker.move(8)
        rendered_mid = strip_ansi(picker.render_dropdown(model="local-rule-router", effort="medium", columns=52))
        self.assertIn("↑ ", rendered_mid)
        self.assertIn("more", rendered_mid)

        matches = picker.filter("grill")
        self.assertTrue(any("/grill-me" in c for c, _d in matches))
        self.assertEqual(picker.autocomplete(), "/grill-me")

        # Shift+Tab agent mode cycle
        cur = "Auto"
        seen = [cur]
        for _ in range(len(AGENT_MODES)):
            cur = cycle_agent_mode(cur)
            seen.append(cur)
        self.assertEqual(seen, ["Auto", "Plan", "Ask", "Skynet", "Auto"])

    def test_three_interactive_subviews_and_new_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "demo_hud.html").write_text("<h1>HUD</h1>", encoding="utf-8")
            buf = io.StringIO()
            shell = OpoCliShell(
                workspace_root=ws,
                stdout=buf,
                stdin=io.StringIO(""),
                persist_history=False,
                json_mode=False,
                env={"NO_COLOR": "1", "TERM_COLUMNS": "52"},
            )
            # 1) /agents panel
            shell.execute_line("/agents")
            out_agents = strip_ansi(buf.getvalue())
            self.assertIn("Create New Agents", out_agents)
            self.assertIn("Available Agents", out_agents)
            self.assertIn("default", out_agents)
            self.assertIn("k Kill Active Subagent", " ".join(out_agents.split()))

            # 2) /artifact panel
            buf.truncate(0); buf.seek(0)
            shell.execute_line("/artifact")
            out_art = strip_ansi(buf.getvalue())
            self.assertIn("Artifacts", out_art)
            self.assertIn("demo_hud.html", out_art)
            self.assertIn("p preview", out_art)

            # 3) /usage / /quota panel
            buf.truncate(0); buf.seek(0)
            shell.execute_line("/usage")
            out_quota = strip_ansi(buf.getvalue())
            self.assertIn("L Models & Quota", out_quota)
            self.assertIn("Session Token Budget Remaining", out_quota)
            self.assertIn("esc Close", out_quota)

            # 4) JSON verification of /schedule, /grill-me, and key aliases
            buf2 = io.StringIO()
            j_shell = OpoCliShell(
                workspace_root=ws,
                stdout=buf2,
                stdin=io.StringIO(""),
                persist_history=False,
                json_mode=True,
                env={},
            )
            self.assertGreaterEqual(tuple(int(x) for x in opo_cli.VERSION.split(".")), (1, 3, 0))
            for cmd in ("/schedule", "/grill-me test plan", "/add-dir .", "/changelog", "/keybindings", "/projects", "/tasks", "/thinking", "/upgrade", "/quota", "/artifact"):
                buf2.truncate(0); buf2.seek(0)
                j_shell.execute_line(cmd)
                data = json.loads(buf2.getvalue())
                self.assertTrue(data.get("ok", True), f"Command failed: {cmd} -> {data}")


if __name__ == "__main__":
    unittest.main()
