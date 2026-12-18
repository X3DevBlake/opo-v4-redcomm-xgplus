"""Offline unit & integration tests for OPO v0.8.0: BFT Quorum, Optical KV-Cache, and NVIDIA NIM presets."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from bft_quorum import BftQuorumCluster, quorum_threshold, run_bft_benchmark, sign_bft_message, verify_bft_message
import omni_router
from omni_router import MODEL_PRESETS, OmniRouter, apply_preset
import opo_cli
from opo_cli import OpoCliShell
from optical_kvcache import (
    SINGLE_STAGE_MARGIN_REF_DB,
    TWO_STAGE_MARGIN_REF_DB,
    OpticalKvCacheFabric,
    run_kvcache_benchmark,
)


class TestBftQuorumV08(unittest.TestCase):
    def test_quorum_invariant_and_mac_verification(self) -> None:
        self.assertEqual(quorum_threshold(4, 1), 3)
        self.assertEqual(quorum_threshold(7, 2), 5)
        with self.assertRaises(ValueError):
            quorum_threshold(3, 1)

        key = b"unit-test-key-t1420"
        payload = {"type": "PREPARE", "view": 0, "seq": 1, "node_id": 0, "digest": "abc"}
        mac = sign_bft_message(key, payload)
        self.assertTrue(verify_bft_message(key, payload, mac))
        self.assertFalse(verify_bft_message(key, {**payload, "digest": "tampered"}, mac))

    def test_fault_injection_view_change_and_benchmark(self) -> None:
        cluster = BftQuorumCluster(n_nodes=4, f_faults=1)
        cluster.set_fault(0, "equivocate")
        res = cluster.propose("commit_block_1")
        self.assertTrue(res["committed"])
        self.assertEqual(res["view"], 1)  # view changed off faulty primary 0
        self.assertGreaterEqual(res["equivocations_detected"], 1)

        # Two drops with n=4, f=1 must stall prepare quorum (<3)
        cluster.set_fault(2, "drop")
        stalled = cluster.propose("commit_block_2")
        self.assertFalse(stalled["committed"])
        self.assertEqual(stalled["reason"], "prepare_quorum_not_reached")

        bench = run_bft_benchmark(rounds=10, n_nodes=4, f_faults=1)
        self.assertEqual(bench["rounds_committed"], 10)
        self.assertTrue(bench["safety_ok"])
        self.assertGreaterEqual(bench["view_changes"], 1)


class TestOpticalKvCacheV08(unittest.TestCase):
    def test_link_margins_placement_spillover_and_eviction(self) -> None:
        fabric = OpticalKvCacheFabric()
        tel = fabric.telemetry()
        self.assertEqual(tel["single_stage_margin_db"], SINGLE_STAGE_MARGIN_REF_DB)
        self.assertEqual(tel["two_stage_margin_db"], TWO_STAGE_MARGIN_REF_DB)
        self.assertTrue(tel["all_budgets_ok"])
        self.assertEqual(fabric.routes["r-single-0"].link_margin_db(), 1.55)
        self.assertEqual(fabric.routes["r-cascade-pool"].link_margin_db(), 0.55)

        # Place local + remote spillover pages
        r1 = fabric.place_page("p1", "nemotron", 1024, 48.0, preferred_node="gpu-0")
        self.assertTrue(r1["ok"])
        self.assertFalse(r1["remote_pooled"])

        r2 = fabric.place_page("p2", "nemotron", 1024, 32.0, preferred_node="gpu-0")
        self.assertTrue(r2["ok"])
        self.assertTrue(r2["remote_pooled"])
        self.assertEqual(r2["route_id"], "r-cascade-pool")

        # MEMS toggle updates counter
        sw = fabric.toggle_mems_port("r-cascade-pool", 0)
        self.assertTrue(sw["ok"])
        self.assertEqual(fabric.switches_executed, 1)

        bench = run_kvcache_benchmark(num_pages=24, page_size_mb=16.0)
        self.assertEqual(bench["pages_placed"], 24)
        self.assertGreater(bench["pages_remote_pooled"], 0)
        self.assertTrue(bench["all_budgets_ok"])


class TestNvidiaPresetsAndCliV08(unittest.TestCase):
    def test_nvidia_ultra_and_fast_presets(self) -> None:
        self.assertEqual(MODEL_PRESETS["nvidia-ultra"]["model"], "nvidia/nemotron-3-ultra-550b-a55b")
        self.assertEqual(MODEL_PRESETS["nvidia-fast"]["model"], "nvidia/nemotron-3.5-lightning-30b-a3b")

        router = OmniRouter(backend="offline", env={})
        r_ultra = apply_preset(router, "nvidia-ultra")
        self.assertEqual(r_ultra["model"], "nvidia/nemotron-3-ultra-550b-a55b")
        self.assertEqual(r_ultra["effort"], "max")

        r_fast = apply_preset(router, "nvidia-fast")
        self.assertEqual(r_fast["model"], "nvidia/nemotron-3.5-lightning-30b-a3b")
        self.assertEqual(r_fast["effort"], "low")

    def test_cli_bft_kvcache_and_status_verified_offline(self) -> None:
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

            def _run(line: str) -> dict:
                buf.truncate(0)
                buf.seek(0)
                shell.execute_line(line)
                return json.loads(buf.getvalue())

            bft_res = _run("bft")
            self.assertTrue(bft_res["ok"])
            self.assertEqual(bft_res["stage"], "verified_offline")
            self.assertTrue(bft_res["safety_ok"])

            kv_res = _run("kvcache")
            self.assertTrue(kv_res["ok"])
            self.assertEqual(kv_res["stage"], "verified_offline")
            self.assertTrue(kv_res["all_budgets_ok"])

            st_res = _run("status")
            self.assertIn(".", st_res["version"])
            self.assertEqual(st_res["modules"]["bft_quorum"], "verified_offline")
            self.assertEqual(st_res["modules"]["optical_kvcache"], "verified_offline")


if __name__ == "__main__":
    unittest.main()
