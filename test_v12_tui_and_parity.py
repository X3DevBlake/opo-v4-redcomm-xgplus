"""Offline unit tests for OPO v1.2.0 Antigravity-style TUI, narrow Termux layout,
Nov 2026 frontier/Termux MODEL_PRESETS, and MCP 2026-07-28 server/discover parity."""

from __future__ import annotations

import json
import sys
import textwrap
import unittest
from pathlib import Path

from mcp_client import MCP_PROTOCOL_VERSION, McpClient, build_stateless_meta, make_jsonrpc_request
from omni_router import MODEL_PRESETS
from ui_events import NeuralExpressionUI, strip_ansi, visual_len


class TestAntigravityTuiV12(unittest.TestCase):
    def test_narrow_termux_48_and_52_no_midword_truncation(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        for cols in (48, 52):
            header = ui.render_header_card(
                version="1.2.0",
                backend="offline",
                model="local-rule-router",
                effort="medium",
                persistence="session",
                trusted=False,
                columns=cols,
            )
            self.assertTrue("OPO" in strip_ansi(header))
            self.assertTrue(any(ch in header for ch in ("▀", "▄", "█", "╰")))
            self.assertIn("v1.2.0", strip_ansi(header))
            for ln in header.splitlines():
                self.assertLessEqual(visual_len(ln), cols, f"Header line exceeded {cols} cols: {strip_ansi(ln)}")

            status = ui.render_status_bar(
                version="1.2.0",
                backend="offline",
                model="local-rule-router",
                effort="medium",
                msg_count=2,
                approx_tokens=48,
                trusted=False,
                columns=cols,
            )
            plain_status = strip_ansi(status)
            self.assertNotIn("u...", plain_status)
            self.assertLessEqual(len(plain_status), cols)

            card = ui.render_response_card(
                reply="Running cleanly on Termux without mid-word wrapping across narrow phone screens.",
                state="thinking",
                backend="offline",
                model="local-rule-router",
                effort="medium",
                columns=cols,
            )
            for ln in card.splitlines():
                self.assertLessEqual(visual_len(ln), cols, f"Response line exceeded {cols} cols: {strip_ansi(ln)}")

            bar = ui.render_shortcut_bar(columns=cols)
            self.assertLessEqual(visual_len(bar), cols)
            self.assertIn("/exit", strip_ansi(bar))

    def test_ansi_colors_live_vs_offline_and_no_color(self) -> None:
        ui = NeuralExpressionUI(mode="neural", use_color=True, env={})
        live_hdr = ui.render_header_card("1.2.0", "nvidia", "nemotron-3.5-super", "high", columns=80)
        off_hdr = ui.render_header_card("1.2.0", "offline", "local-rule-router", "medium", columns=80)
        self.assertIn("\033[", live_hdr)
        self.assertIn("\033[", off_hdr)

        ui_nc = NeuralExpressionUI(mode="neural", env={"NO_COLOR": "1"})
        plain = ui_nc.render_header_card("1.2.0", "offline", "local-rule-router", "medium", columns=52)
        self.assertNotIn("\033[", plain)
        self.assertNotIn("\033[", ui_nc.render_composer_prompt(chat_mode=True))
        self.assertNotIn("\033[", ui_nc.render_offline_tip(columns=52))


class TestFrontierParityV12(unittest.TestCase):
    def test_nov_2026_frontier_and_termux_presets_present(self) -> None:
        required = (
            "claude-fable-5.2",
            "gpt-6.2-astra",
            "gpt-6.2-sol",
            "gemini-4-neon",
            "gemini-4-carbon",
            "nemotron-3.5-super",
            "qwen3.8:27b",
            "lfm3:1.7b",
            "functiongemma:270m",
        )
        for name in required:
            self.assertIn(name, MODEL_PRESETS, f"Missing preset: {name}")

    def test_mcp_stateless_meta_and_server_discover_and_fallback(self) -> None:
        meta = build_stateless_meta("opo-cli", "1.2.0", capabilities={"tools": {}})
        self.assertEqual(meta["io.modelcontextprotocol/protocolVersion"], MCP_PROTOCOL_VERSION)
        req = make_jsonrpc_request(1, "server/discover", {}, meta=meta)
        self.assertIn("_meta", req["params"])

        # 1) Mock server implementing MCP 2026-07-28 server/discover
        modern_script = textwrap.dedent("""
            import json, sys
            for line in sys.stdin:
                req = json.loads(line)
                m = req.get("method")
                if m == "server/discover":
                    assert "_meta" in req.get("params", {})
                    resp = {"jsonrpc": "2.0", "id": req["id"], "result": {"resultType": "complete", "protocolVersion": "2026-07-28", "serverInfo": {"name": "mock-modern"}}}
                else:
                    resp = {"jsonrpc": "2.0", "id": req["id"], "result": {"tools": []}}
                sys.stdout.write(json.dumps(resp) + "\\n")
                sys.stdout.flush()
        """)
        c1 = McpClient(is_trusted=lambda: True)
        try:
            r1 = c1.connect_stdio([sys.executable, "-u", "-c", modern_script])
            self.assertTrue(r1["ok"])
            self.assertEqual(r1.get("negotiated_via"), "server/discover")
            self.assertEqual(c1.protocol_version, MCP_PROTOCOL_VERSION)
        finally:
            c1.close()

        # 2) Mock legacy server rejecting server/discover -> falls back to initialize
        legacy_script = textwrap.dedent("""
            import json, sys
            for line in sys.stdin:
                req = json.loads(line)
                m = req.get("method")
                if m == "server/discover":
                    resp = {"jsonrpc": "2.0", "id": req["id"], "error": {"code": -32601, "message": "Method not found"}}
                elif m == "initialize":
                    resp = {"jsonrpc": "2.0", "id": req["id"], "result": {"serverInfo": {"name": "mock-legacy"}}}
                else:
                    resp = {"jsonrpc": "2.0", "id": req["id"], "result": {"tools": []}}
                sys.stdout.write(json.dumps(resp) + "\\n")
                sys.stdout.flush()
        """)
        c2 = McpClient(is_trusted=lambda: True)
        try:
            r2 = c2.connect_stdio([sys.executable, "-u", "-c", legacy_script])
            self.assertTrue(r2["ok"])
            self.assertEqual(r2.get("negotiated_via"), "initialize_legacy")
        finally:
            c2.close()


if __name__ == "__main__":
    unittest.main()
