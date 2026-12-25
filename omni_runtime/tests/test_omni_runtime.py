"""Unit & smoke tests for omni_runtime (Computer Use, connectors, plugins, daemon)."""

from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from omni_runtime.antigravity_parity import get_parity_summary, plan_then_execute_spec
from omni_runtime.computer_use import (
    ComputerUseAction,
    execute_computer_use_step,
    scale_normalized_coords,
)
from omni_runtime.connectors import discover_plugins, list_builtin_connectors, validate_plugin_manifest
from omni_runtime.daemon import start_daemon


class TestOmniRuntime(unittest.TestCase):
    def test_scale_normalized_coords_clamps(self) -> None:
        self.assertEqual(scale_normalized_coords(500, 500, 1440, 900), (720, 450))
        self.assertEqual(scale_normalized_coords(-50, 1500, 1000, 2000), (0, 2000))

    def test_computer_use_safety_gates(self) -> None:
        blocked = execute_computer_use_step(
            ComputerUseAction("click_at", {"x": 500, "y": 500}, safety_decision="blocked"),
            plat="linux",
            trusted=True,
            confirmed=True,
            dry_run=False,
        )
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["mode"], "blocked")

        awaiting = execute_computer_use_step(
            ComputerUseAction("click_at", {"x": 500, "y": 500}, safety_decision="require_confirmation"),
            plat="linux",
            trusted=True,
            confirmed=False,
            dry_run=False,
        )
        self.assertEqual(awaiting["mode"], "awaiting_confirmation")
        self.assertFalse(awaiting["executed"])

        dry = execute_computer_use_step(
            ComputerUseAction("navigate", {"url": "https://example.com"}),
            plat="android_termux",
            dry_run=True,
        )
        self.assertTrue(dry["ok"])
        self.assertEqual(dry["mode"], "dry_run")
        self.assertEqual(dry["command_preview"][0], "termux-open-url")

    def test_connectors_and_plugins(self) -> None:
        conns = list_builtin_connectors()
        ids = {c["id"] for c in conns}
        self.assertIn("gemini-4-api", ids)
        self.assertIn("mcp-2026-07-28", ids)
        self.assertIn("android-adb-termux", ids)

        bad_errs = validate_plugin_manifest({"id": "x", "permissions": ["root_magic"]})
        self.assertGreaterEqual(len(bad_errs), 3)

        plugins = discover_plugins(ROOT / "omni_runtime" / "plugins")
        self.assertGreaterEqual(len(plugins), 1)
        self.assertTrue(plugins[0]["valid"], plugins[0].get("errors"))

    def test_daemon_http_security(self) -> None:
        srv = start_daemon(port=0, trusted=False, allow_exec=False, token="test-secret-token")
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            # /health works without token
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                health = json.loads(r.read().decode("utf-8"))
                self.assertEqual(r.status, 200)
                self.assertTrue(health["ok"])

            # /probe requires Bearer token
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/probe", timeout=5)
            self.assertEqual(ctx.exception.code, 401)

            # /exec rejects Tier-1 destructive command even with auth
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/exec",
                data=json.dumps({"command": "rm -rf /", "confirmed": True, "dry_run": False}).encode("utf-8"),
                headers={"Authorization": "Bearer test-secret-token", "Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx2.exception.code, 403)

            # /computer-use/step dry-run works with auth
            req2 = urllib.request.Request(
                f"http://127.0.0.1:{port}/computer-use/step",
                data=json.dumps({"action": "click_at", "args": {"x": 500, "y": 500}, "platform": "linux", "dry_run": True}).encode("utf-8"),
                headers={"Authorization": "Bearer test-secret-token", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req2, timeout=5) as r2:
                cu_res = json.loads(r2.read().decode("utf-8"))
                self.assertEqual(r2.status, 200)
                self.assertEqual(cu_res["scaled_coords"], [720, 450])
                self.assertEqual(cu_res["mode"], "dry_run")

            # /connectors & /plugins return valid JSON
            for ep in ("/connectors", "/plugins", "/models"):
                req3 = urllib.request.Request(
                    f"http://127.0.0.1:{port}{ep}",
                    headers={"Authorization": "Bearer test-secret-token"},
                )
                with urllib.request.urlopen(req3, timeout=5) as r3:
                    self.assertEqual(r3.status, 200)
        finally:
            srv.shutdown()
            srv.server_close()


    def test_antigravity_parity_matrix(self) -> None:
        summary = get_parity_summary()
        self.assertGreaterEqual(summary["total_capabilities"], 13)
        ids = {c["id"] for c in summary["capabilities"]}
        self.assertIn("agy-orchestrator", ids)
        self.assertIn("agy-computer-use", ids)
        self.assertIn("agy-mcp", ids)
        plan = plan_then_execute_spec("Verify OPO-AUG-01", effort="extra")
        self.assertEqual(plan["mode"], "orchestrator")
        self.assertEqual(plan["planner"]["effort"], "extra")


if __name__ == "__main__":
    unittest.main()
