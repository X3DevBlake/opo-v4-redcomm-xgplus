"""Offline unit tests for OPO v0.7.0 Browser DOM, Skynet autonomous loop, and gated exec."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path

from browser_dom_engine import (
    BrowserDomEngine,
    LocalSiteServer,
    build_site_scaffold,
    open_in_browser,
)
import opo_cli
from opo_cli import OpoCliShell
from rag_index import LocalRagIndex
from skynet_engine import SkynetEngine, build_platform_command
from tools_engine import ToolsEngine


class TestBrowserDomEngine(unittest.TestCase):
    def test_dry_run_actions_and_html_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "demo_site"
            scaffold = build_site_scaffold(site_dir, "demo", title="Demo Portal")
            self.assertTrue(scaffold["ok"])
            index_file = site_dir / "index.html"
            self.assertTrue(index_file.is_file())

            dom = BrowserDomEngine(dry_run=True)
            opened = dom.open_url(str(index_file))
            self.assertTrue(opened["ok"])
            self.assertEqual(opened["mode"], "local_file")

            summary = dom.extract_dom_summary()
            self.assertTrue(summary["ok"])
            self.assertEqual(summary["title"], "Demo Portal")
            self.assertIn("Demo Portal", summary["headings"])
            self.assertIn("Run Health Check", summary["buttons"])

            self.assertTrue(dom.query_selector("#ping-btn")["found"])
            self.assertTrue(dom.wait_for_selector("#status", timeout_ms=500)["found"])
            self.assertTrue(dom.click_selector("#ping-btn")["ok"])
            self.assertTrue(dom.type_selector("#status", "hello")["ok"])
            self.assertTrue(dom.screenshot("home")["ok"])
            self.assertEqual(len(dom.history), 6)

    def test_local_site_server_and_open_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "served"
            build_site_scaffold(site_dir, "served", title="Served OK")
            server = LocalSiteServer(site_dir, port=0)
            url = server.start()
            try:
                self.assertTrue(url.startswith("http://127.0.0.1:"))
                with urllib.request.urlopen(url, timeout=3) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8", errors="replace")
                    self.assertIn("Served OK", body)
            finally:
                server.stop()

            opened = open_in_browser(url, dry_run=True)
            self.assertTrue(opened["ok"])
            self.assertEqual(opened["mode"], "dry_run")
            self.assertEqual(opened["target"], url)


class TestSkynetV07(unittest.TestCase):
    def test_platform_command_builders(self) -> None:
        self.assertEqual(
            build_platform_command("termux", "open_url", {"url": "https://example.com"}),
            ["termux-open-url", "https://example.com"],
        )
        self.assertEqual(
            build_platform_command("termux", "click", {"x": 100, "y": 200}),
            ["adb", "shell", "input", "tap", "100", "200"],
        )
        self.assertEqual(
            build_platform_command("linux", "click", {"x": 10, "y": 20}),
            ["xdotool", "mousemove", "10", "20", "click", "1"],
        )
        self.assertEqual(
            build_platform_command("macos", "open_app", {"app": "Safari"}),
            ["open", "-a", "Safari"],
        )
        self.assertEqual(
            build_platform_command("windows", "open_url", {"url": "https://example.com"}),
            ["cmd", "/c", "start", "", "https://example.com"],
        )

    def test_autonomous_loop_done_loop_detection_kill_switch_and_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_p = Path(tmp) / "skynet_log.json"
            mem_p = Path(tmp) / ".skynet_memory.json"
            eng = SkynetEngine(log_path=log_p, memory_path=mem_p, is_trusted=lambda: False)

            res = eng.run_autonomous_loop(
                goal="verify screen",
                max_steps=4,
                decide_fn=lambda step, g, hist: ("screenshot", {"label": f"s{step}"}, step == 2),
                dry_run=True,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["stop_reason"], "goal_done")
            self.assertEqual(res["steps_executed"], 2)
            self.assertEqual(len(eng.load_memory()), 2)

            # Loop detection stops repeated identical action
            res_loop = eng.run_autonomous_loop(
                goal="repeat check",
                max_steps=4,
                decide_fn=lambda step, g, hist: ("screenshot", {"label": "same"}, False),
                dry_run=True,
            )
            self.assertEqual(res_loop["stop_reason"], "loop_detected")
            self.assertEqual(res_loop["steps_executed"], 1)

            # Kill switch stops at top of next loop iteration
            def _stop_midway(step: int, g: str, hist: list) -> tuple:
                if step == 2:
                    eng.stop()
                return ("screenshot", {"label": f"k{step}"}, False)

            res_stop = eng.run_autonomous_loop(goal="kill test", max_steps=4, decide_fn=_stop_midway, dry_run=True)
            self.assertEqual(res_stop["stop_reason"], "kill_switch_stopped")
            self.assertEqual(res_stop["steps_executed"], 2)


class TestGatedTerminalExec(unittest.TestCase):
    def test_terminal_exec_gating(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rag = LocalRagIndex()
            trusted = {"val": False}
            te = ToolsEngine(
                workspace_root=root,
                subsystem_runner=lambda name: {"ok": True, "name": name},
                rag=rag,
                is_trusted=lambda: trusted["val"],
            )

            # 1) Refuses when untrusted
            r1 = te.run_terminal_command("echo hi", exec_enabled=True)
            self.assertFalse(r1["ok"])
            self.assertEqual(r1["error"], "workspace_not_trusted")

            # 2) Refuses when trusted but neither exec_enabled nor approved
            trusted["val"] = True
            r2 = te.run_terminal_command("echo hi", exec_enabled=False, approved=False)
            self.assertFalse(r2["ok"])
            self.assertEqual(r2["error"], "exec_permission_required")

            # 3) Succeeds when trusted and exec_enabled=True
            r3 = te.run_terminal_command("python3 -c \"print('v07_exec_ok')\"", exec_enabled=True)
            self.assertTrue(r3["ok"])
            self.assertEqual(r3["returncode"], 0)
            self.assertIn("v07_exec_ok", r3["stdout"])


class TestCliV07SlashCommands(unittest.TestCase):
    def _run_cmd(self, shell: OpoCliShell, buf: io.StringIO, cmd: str) -> dict:
        buf.truncate(0)
        buf.seek(0)
        shell.execute_line(cmd)
        return json.loads(buf.getvalue())

    def test_dom_open_site_permissions_exec_and_skynet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            buf = io.StringIO()
            shell = OpoCliShell(
                workspace_root=ws,
                stdout=buf,
                stdin=io.StringIO(""),
                persist_history=False,
                json_mode=True,
                env={},
            )
            self.assertIn(".", opo_cli.VERSION)

            # /site new creates local scaffold
            site_res = self._run_cmd(shell, buf, "/site new portal")
            self.assertTrue(site_res["ok"])
            index_file = ws / "sites" / "portal" / "index.html"
            self.assertTrue(index_file.is_file())

            # /dom open + summary + query
            self.assertTrue(self._run_cmd(shell, buf, f"/dom open {index_file}")["ok"])
            summary = self._run_cmd(shell, buf, "/dom summary")
            self.assertTrue(summary["ok"])
            self.assertIn("portal", summary["title"].lower())
            self.assertTrue(self._run_cmd(shell, buf, "/dom query #ping-btn")["found"])

            # /open dry-run / safe output check
            open_res = self._run_cmd(shell, buf, "/open https://example.com")
            self.assertTrue(open_res["ok"])

            # /exec blocked until trust + exec enabled
            exec_blocked_1 = self._run_cmd(shell, buf, "/exec echo blocked")
            self.assertFalse(exec_blocked_1["ok"])
            self.assertEqual(exec_blocked_1["error"], "workspace_not_trusted")

            self._run_cmd(shell, buf, "/permissions trust")
            exec_blocked_2 = self._run_cmd(shell, buf, "/exec echo still_blocked")
            self.assertFalse(exec_blocked_2["ok"])
            self.assertEqual(exec_blocked_2["error"], "exec_permission_required")

            self._run_cmd(shell, buf, "/permissions exec")
            exec_ok = self._run_cmd(shell, buf, "/exec echo opo_v07_live")
            self.assertTrue(exec_ok["ok"])
            self.assertIn("opo_v07_live", exec_ok["stdout"])
            self._run_cmd(shell, buf, "/permissions noexec")

            # /skynet auto, learn, stop
            auto_res = self._run_cmd(shell, buf, "/skynet auto check_ui")
            self.assertTrue(auto_res["ok"])
            self.assertEqual(auto_res["steps_executed"], 3)
            learn_res = self._run_cmd(shell, buf, "/skynet learn")
            self.assertTrue(learn_res["ok"])
            stop_res = self._run_cmd(shell, buf, "/skynet stop")
            self.assertTrue(stop_res["ok"])
            self.assertTrue(stop_res["stopped"])


if __name__ == "__main__":
    unittest.main()
