"""Offline unit tests for v0.3.0 tools_engine, rag_index, and hooks_engine."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from hooks_engine import DEFAULT_BROWSER_MCP, HooksEngine
from rag_index import LocalRagIndex
from tools_engine import ToolsEngine


class TestRagIndex(unittest.TestCase):
    def test_build_and_search_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ARCHITECTURE.md").write_text(
                "# OPO Optical KV-Cache\nPhotonic pooled memory delivers zero-copy KV-cache handoff.\n",
                encoding="utf-8",
            )
            (root / "CHANGELOG.md").write_text(
                "# Changelog\nRedComm XG+ failover benchmark achieved sub-50ms p99 switchover.\n",
                encoding="utf-8",
            )
            rag = LocalRagIndex()
            count = rag.build_from_dirs([root])
            self.assertGreaterEqual(count, 2)

            hits = rag.search("photonic kv-cache handoff", top_k=2)
            self.assertTrue(hits)
            self.assertIn("ARCHITECTURE.md", hits[0]["path"])
            self.assertGreater(hits[0]["score"], 0.0)

    def test_empty_query_returns_empty(self) -> None:
        rag = LocalRagIndex()
        self.assertEqual(rag.search(""), [])


class TestHooksEngine(unittest.TestCase):
    def test_add_and_permission_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "hooks.json"
            engine = HooksEngine(cfg)
            entry = engine.add_hook("pre_tool", "echo-check", "echo hi", enabled=True)
            self.assertEqual(entry["name"], "echo-check")
            self.assertTrue(entry["requires_permission"])

            # Untrusted workspace must skip execution (returns empty list)
            untrusted = engine.run_phase("pre_tool", trusted=False)
            self.assertEqual(untrusted, [])

            # Trusted workspace allows execution
            trusted = engine.run_phase("pre_tool", trusted=True)
            self.assertTrue(trusted)
            self.assertEqual(trusted[0]["returncode"], 0)
            self.assertIn("hi", trusted[0]["output"])

    def test_invalid_phase_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            engine = HooksEngine(Path(tmp) / "hooks.json")
            with self.assertRaises(ValueError):
                engine.add_hook("bad_phase", "x", "echo x")

    def test_default_browser_mcp_disabled(self) -> None:
        self.assertFalse(DEFAULT_BROWSER_MCP["enabled"])
        self.assertTrue(DEFAULT_BROWSER_MCP["requires_permission"])


class TestToolsEngine(unittest.TestCase):
    def test_read_file_workspace_scoped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.txt").write_text("hello opo", encoding="utf-8")
            rag = LocalRagIndex()
            tools = ToolsEngine(
                workspace_root=root,
                subsystem_runner=lambda name: {"ok": True, "subsystem": name},
                rag=rag,
                is_trusted=lambda: False,
            )
            ok = tools.execute("read_file", {"path": "note.txt"})
            self.assertTrue(ok["ok"])
            self.assertIn("hello opo", ok["content"])

            escaped = tools.execute("read_file", {"path": "../../etc/passwd"})
            self.assertFalse(escaped["ok"])
            self.assertEqual(escaped["error"], "path_outside_workspace_blocked")

    def test_run_safe_command_gated_by_trust(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trusted_flag = {"val": False}
            tools = ToolsEngine(
                workspace_root=root,
                subsystem_runner=lambda name: {"ok": True, "subsystem": name},
                rag=LocalRagIndex(),
                is_trusted=lambda: trusted_flag["val"],
            )
            blocked = tools.execute("run_safe_command", {"command": "python3 --version"})
            self.assertFalse(blocked["ok"])

            trusted_flag["val"] = True
            disallowed = tools.execute("run_safe_command", {"command": "rm -rf /"})
            self.assertFalse(disallowed["ok"])

            allowed = tools.execute("run_safe_command", {"command": "python3 --version"})
            self.assertTrue(allowed["ok"])

    def test_subsystem_and_rag_tools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "spec.md").write_text("BFT quorum T1420 safety invariant.", encoding="utf-8")
            rag = LocalRagIndex()
            rag.build_from_dirs([root])
            tools = ToolsEngine(
                workspace_root=root,
                subsystem_runner=lambda name: {"ok": True, "subsystem": name},
                rag=rag,
            )
            sub = tools.execute("benchmarks")
            self.assertEqual(sub["subsystem"], "benchmarks")
            rag_res = tools.execute("search_rag", {"query": "T1420 quorum"})
            self.assertTrue(rag_res["ok"])
            self.assertTrue(rag_res["hits"])


if __name__ == "__main__":
    unittest.main()
