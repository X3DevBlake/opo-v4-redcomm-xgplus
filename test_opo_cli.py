"""Offline unit tests for v0.3.0 opo_cli (bare opo chat, clean output, /verbose, sessions, palette)."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path
from typing import Any, Dict, Optional

from omni_router import OmniRouter
from opo_cli import OpoCliShell, main


class TestOpoCliV03(unittest.TestCase):
    def _make_shell(self, root: Path, env: Optional[Dict[str, str]] = None, router: Optional[OmniRouter] = None):
        buf = io.StringIO()
        shell = OpoCliShell(
            workspace_root=root,
            stdout=buf,
            stdin=io.StringIO(""),
            history_path=root / ".opo_history",
            sessions_dir=root / ".opo_sessions",
            persist_history=False,
            router=router,
            env=env if env is not None else {},
        )
        return shell, buf

    def test_clean_chat_output_and_verbose_toggle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shell, buf = self._make_shell(Path(tmp))
            shell.execute_line("chat check failover")
            out = buf.getvalue()
            # Default reply must NOT emit bulky [Omni Chat Response] metadata block
            self.assertNotIn("[Omni Chat Response]", out)
            self.assertNotIn("fallback_used", out)
            self.assertIn("failover", out.lower())

            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("/verbose on")
            shell.execute_line("chat check qkd")
            vout = buf.getvalue()
            self.assertIn("backend=offline", vout)
            self.assertIn("intent=qkd", vout)

    def test_bare_chat_enters_and_exits_chat_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shell, buf = self._make_shell(Path(tmp))
            self.assertFalse(shell.chat_mode)
            cont = shell.execute_line("chat")
            self.assertTrue(cont)
            self.assertTrue(shell.chat_mode)
            self.assertIn("Entered Omni chat mode", buf.getvalue())

            # First /exit leaves chat mode but keeps CLI alive
            cont2 = shell.execute_line("/exit")
            self.assertTrue(cont2)
            self.assertFalse(shell.chat_mode)

            # Second /exit quits CLI
            cont3 = shell.execute_line("/exit")
            self.assertFalse(cont3)

    def test_main_bare_opo_chat_does_not_print_usage_error(self) -> None:
        import contextlib

        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            with unittest.mock.patch("sys.stdin", io.StringIO("/exit\n/exit\n")):
                rc = main(["--no-persist-history", "chat"])
        self.assertEqual(rc, 0)
        self.assertNotIn("usage: chat", out.getvalue().lower())
        self.assertIn("Entered Omni chat mode", out.getvalue())

    def test_multiturn_history_and_clear_compact_fork_resume(self) -> None:
        seen_counts = []

        def fake_post(url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
            seen_counts.append(len(payload["messages"]))
            return {"choices": [{"message": {"content": f"ack #{len(seen_counts)}"}}]}

        with tempfile.TemporaryDirectory() as tmp:
            router = OmniRouter(env={"OPENAI_API_KEY": "test-only-placeholder"}, http_post=fake_post)
            shell, buf = self._make_shell(Path(tmp), router=router)
            shell.execute_line("chat first")
            shell.execute_line("chat second")
            shell.execute_line("chat third")
            self.assertEqual(seen_counts, [2, 4, 6])

            # /btw must not pollute history
            shell.execute_line("/btw side note")
            self.assertEqual(len(shell.messages), 6)

            # /fork and /clear and /resume
            shell.execute_line("/fork branch_a")
            shell.execute_line("/clear")
            self.assertEqual(len(shell.messages), 0)

            shell.execute_line("/resume branch_a")
            self.assertEqual(len(shell.messages), 6)

            # /compact shrinks >4 messages
            shell.execute_line("/compact")
            self.assertEqual(len(shell.messages), 5)

    def test_new_slash_commands_and_browser_trust_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.md").write_text("OPO optical spec content.", encoding="utf-8")
            shell, buf = self._make_shell(root)
            shell.json_mode = True

            # /browser blocked until trusted
            shell.execute_line("/browser enable")
            res = json.loads(buf.getvalue())
            self.assertFalse(res["ok"])

            # /permissions trust unlocks /browser
            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("/permissions trust")
            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("/browser enable")
            res2 = json.loads(buf.getvalue())
            self.assertTrue(res2["enabled"])

            # /hooks, /plugin, /boost, /swarm, /keybindings
            for cmd in ("/hooks list", "/plugin list", "/boost on", "/swarm health", "/keybindings", "/context"):
                buf.truncate(0)
                buf.seek(0)
                shell.execute_line(cmd)
                data = json.loads(buf.getvalue())
                self.assertTrue(data["ok"], f"{cmd} failed: {data}")

    def test_status_and_benchmarks_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shell, buf = self._make_shell(Path(tmp))
            shell.json_mode = True
            shell.execute_line("status")
            data = json.loads(buf.getvalue())
            self.assertTrue(data["ok"])
            self.assertIn("omni_router", data["modules"])

            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("benchmarks")
            bdata = json.loads(buf.getvalue())
            self.assertTrue(bdata["ok"])
            self.assertEqual(bdata["packets_dropped"], 0)
            self.assertLess(bdata["switchover_p99_ms"], 50.0)



    def test_v04_interface_stubs_and_effort_max(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "notes.md").write_text("Multimodal stub test.", encoding="utf-8")
            shell, buf = self._make_shell(root)
            shell.json_mode = True
            for cmd in (
                "/effort max",
                "/persistence persistent",
                "/teamwork benchmark sweep",
                "/skynet status",
                "/skynet dry-run click ok",
                "/skynet log",
                "/live start",
                "/live stop",
                "/attach notes.md",
                "/plugin list",
            ):
                buf.truncate(0)
                buf.seek(0)
                shell.execute_line(cmd)
                data = json.loads(buf.getvalue())
                self.assertTrue(data["ok"], f"{cmd} failed: {data}")
            # Untrusted plugin install must be blocked
            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("/plugin install custom-demo")
            self.assertFalse(json.loads(buf.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
