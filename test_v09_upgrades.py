"""Offline unit & integration tests for OPO v0.9.0: Live HUD SSE, MCP Client, Dev Loop, and Git Ops."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

from dev_loop import parse_python_traceback, run_dev_loop
from git_ops import git_branch, git_checkpoint, git_commit, git_diff, git_push, git_rollback
from hud_server import LiveHudServer
from mcp_client import McpClient, make_jsonrpc_request, parse_jsonrpc_response
import opo_cli
from opo_cli import OpoCliShell
from thinking_panel import ThinkingPanel


class TestLiveHudServerV09(unittest.TestCase):
    def test_http_state_and_sse_broadcast(self) -> None:
        panel = ThinkingPanel(effort="high", boost=True)
        panel.set_stage("planning", "SSE streaming check")
        srv = LiveHudServer(get_state=panel.to_state_dict, render_html=panel.build_hud_html, port=0)
        url = srv.start()
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                self.assertEqual(resp.status, 200)
                body = resp.read().decode("utf-8")
                self.assertIn("EventSource('/events')", body)

            with urllib.request.urlopen(url + "state", timeout=3) as resp:
                state = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(state["stage"], "planning")
                self.assertTrue(state["boost"])

            self.assertEqual(srv.broadcast(), 0)  # no SSE clients attached yet
        finally:
            res = srv.stop()
            self.assertTrue(res["stopped"])


class TestMcpClientV09(unittest.TestCase):
    def test_jsonrpc_helpers_and_trust_gate(self) -> None:
        req = make_jsonrpc_request(1, "tools/list", {})
        self.assertEqual(req["jsonrpc"], "2.0")
        parsed = parse_jsonrpc_response(json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"tools": []}}))
        self.assertTrue(parsed["ok"])
        self.assertFalse(parse_jsonrpc_response("not-json")["ok"])

        untrusted = McpClient(is_trusted=lambda: False)
        self.assertEqual(untrusted.connect_stdio([sys.executable, "-c", "pass"])["error"], "workspace_not_trusted")
        self.assertEqual(untrusted.connect_http_sse("http://127.0.0.1:9999/sse")["error"], "workspace_not_trusted")

    def test_stdio_roundtrip_with_mock_server(self) -> None:
        mock_code = (
            "import json, sys\n"
            "for line in sys.stdin:\n"
            "  req = json.loads(line)\n"
            "  m = req['method']\n"
            "  if m == 'initialize':\n"
            "    res = {'serverInfo': {'name': 'mock-mcp'}}\n"
            "  elif m == 'tools/list':\n"
            "    res = {'tools': [{'name': 'ping'}]}\n"
            "  elif m == 'tools/call':\n"
            "    res = {'content': [{'text': 'pong'}]}\n"
            "  else:\n"
            "    res = {}\n"
            "  print(json.dumps({'jsonrpc': '2.0', 'id': req['id'], 'result': res}), flush=True)\n"
        )
        client = McpClient(is_trusted=lambda: True)
        try:
            init_res = client.connect_stdio([sys.executable, "-c", mock_code])
            self.assertTrue(init_res["ok"])
            tools_res = client.list_tools()
            self.assertEqual(tools_res["result"]["tools"][0]["name"], "ping")
            call_res = client.call_tool("ping", {})
            self.assertEqual(call_res["result"]["content"][0]["text"], "pong")
        finally:
            client.close()


class TestDevLoopV09(unittest.TestCase):
    def test_fix_succeeds_and_rollback_on_failure(self) -> None:
        tb = parse_python_traceback('Traceback (most recent call last):\n  File "a.py", line 10, in foo\nValueError: bad')
        self.assertTrue(tb["has_traceback"])
        self.assertEqual(tb["frames"][0]["line"], 10)

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            target = ws / "val.py"
            target.write_text("X = 1\n", encoding="utf-8")

            # Case 1: fix_fn patches file on iteration 1 -> passes on iteration 2
            def _fix(it: int, out: str, parsed: dict) -> bool:
                target.write_text("X = 2\n", encoding="utf-8")
                return True

            ok_res = run_dev_loop(
                workspace_root=ws,
                target_files=[target],
                test_command=[sys.executable, "-B", "-c", "import val; assert val.X == 2"],
                fix_fn=_fix,
                max_iters=3,
            )
            self.assertTrue(ok_res["passed"])
            self.assertEqual(ok_res["iterations"], 2)

            # Case 2: failing patch -> auto-rollback restores original snapshot
            target.write_text("X = 10\n", encoding="utf-8")

            def _bad_fix(it: int, out: str, parsed: dict) -> bool:
                target.write_text("X = 999\n", encoding="utf-8")
                return True

            fail_res = run_dev_loop(
                workspace_root=ws,
                target_files=[target],
                test_command=[sys.executable, "-B", "-c", "import val; assert val.X == 2"],
                fix_fn=_bad_fix,
                max_iters=2,
                rollback_on_fail=True,
            )
            self.assertFalse(fail_res["passed"])
            self.assertEqual(len(fail_res["rolled_back"]), 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "X = 10\n")


class TestGitOpsAndCliV09(unittest.TestCase):
    def test_git_ops_safe_commands_and_confirmation_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init"], cwd=str(repo), capture_output=True, check=True)
            subprocess.run(["git", "config", "user.email", "opo@example.local"], cwd=str(repo), capture_output=True, check=True)
            subprocess.run(["git", "config", "user.name", "OPO Test"], cwd=str(repo), capture_output=True, check=True)
            f = repo / "hello.txt"
            f.write_text("v1\n", encoding="utf-8")
            self.assertTrue(git_commit(repo, "init")["ok"])
            self.assertTrue(git_checkpoint(repo, "base")["ok"])
            self.assertTrue(git_branch(repo, "feat-v09")["ok"])

            f.write_text("v2\n", encoding="utf-8")
            self.assertTrue(git_diff(repo)["ok"])

            # Destructive rollback and push strictly blocked without confirmed=True
            self.assertEqual(git_rollback(repo, "checkpoint-base", confirmed=False)["error"], "confirmation_required")
            self.assertEqual(git_push(repo, confirmed=False)["error"], "confirmation_required")
            self.assertTrue(git_rollback(repo, "checkpoint-base", confirmed=True)["ok"])
            self.assertEqual(f.read_text(encoding="utf-8"), "v1\n")

    def test_cli_v09_version_and_commands(self) -> None:
        self.assertIn(".", opo_cli.VERSION)
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            shell = OpoCliShell(
                workspace_root=Path(tmp),
                stdout=buf,
                stdin=io.StringIO(""),
                persist_history=False,
                json_mode=True,
                env={},
            )

            def _run(cmd: str) -> dict:
                buf.truncate(0)
                buf.seek(0)
                shell.execute_line(cmd)
                return json.loads(buf.getvalue())

            hud_live = _run("/hud live")
            self.assertTrue(hud_live["ok"])
            self.assertTrue(hud_live["url"].startswith("http://127.0.0.1:"))
            hud_stop = _run("/hud stop")
            self.assertTrue(hud_stop["stopped"])

            rb = _run("/rollback HEAD")
            self.assertFalse(rb["ok"])
            self.assertEqual(rb["error"], "confirmation_required")

            fix_res = _run("/fix dry-run")
            self.assertTrue(fix_res["ok"])


if __name__ == "__main__":
    unittest.main()
