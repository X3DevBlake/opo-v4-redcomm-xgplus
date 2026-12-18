"""Automated unit and integration tests for the OPO Interactive CLI Terminal (`opo`) v0.1."""

import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

from opo_cli import OpoCliShell


class TestOpoCliShell(unittest.TestCase):
    def test_01_help_and_status_discovery(self) -> None:
        shell = OpoCliShell(json_output=True)
        code, out = shell.dispatch("help")
        self.assertEqual(code, 0)
        data = json.loads(out)
        for expected in ("failover", "benchmarks", "qkd", "bft", "kvcache", "status", "history", "exit"):
            self.assertIn(expected, data["commands"])

        code_s, out_s = shell.dispatch("status")
        self.assertEqual(code_s, 0)
        status_data = json.loads(out_s)
        self.assertEqual(status_data["version"], "0.1.0")
        self.assertIn("failover", status_data["modules"])

    def test_02_live_failover_and_benchmarks_runner(self) -> None:
        shell = OpoCliShell(json_output=True)
        code, out = shell.dispatch("failover")
        self.assertEqual(code, 0)
        res = json.loads(out)
        self.assertEqual(res["state"], "ACTIVE")
        self.assertLess(res["switchover_p99_ms"], 50.0)
        self.assertIn("Link:ACTIVE", shell.status_bar())

        code_b, out_b = shell.dispatch("benchmarks")
        self.assertEqual(code_b, 0)
        bench = json.loads(out_b)
        self.assertEqual(bench["budget_status"], "PASS")

    def test_03_queued_subsystem_commands(self) -> None:
        shell = OpoCliShell(json_output=True)
        for cmd in ("qkd", "bft", "kvcache"):
            code, out = shell.dispatch(cmd)
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertTrue(data["ok"])
            self.assertIn("QUEUED", data["stage"])

    def test_04_unknown_command_and_history_tracking(self) -> None:
        shell = OpoCliShell(json_output=True)
        code, out = shell.dispatch("nonexistent_cmd")
        self.assertEqual(code, 127)
        err = json.loads(out)
        self.assertFalse(err["ok"])

        code_h, out_h = shell.dispatch("history")
        self.assertEqual(code_h, 0)
        hist = json.loads(out_h)["entries"]
        self.assertEqual(hist, ["nonexistent_cmd", "history"])

    def test_05_interactive_repl_loop_and_clean_exit(self) -> None:
        shell = OpoCliShell(json_output=False)
        fake_in = io.StringIO("status\nfailover\nhistory\nexit\n")
        fake_out = io.StringIO()
        rc = shell.run_repl(stdin=fake_in, stdout=fake_out)
        self.assertEqual(rc, 0)
        rendered = fake_out.getvalue()
        self.assertIn("OPO v4.0 & RedComm XG+ Interactive CLI Terminal", rendered)
        self.assertIn("RedComm XG+ SCION+NTN+MPQUIC Failover Run", rendered)
        self.assertIn("OPO CLI Session Closed", rendered)

    def test_06_cli_subprocess_oneshot_json(self) -> None:
        script = Path(__file__).parent / "opo_cli.py"
        out = subprocess.check_output([sys.executable, str(script), "--json", "benchmarks"], text=True)
        parsed = json.loads(out)
        self.assertEqual(parsed["budget_status"], "PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
