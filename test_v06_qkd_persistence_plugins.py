"""Offline unit & integration tests for v0.6.0 qkd_hybrid, fallback chain, persistence auto-restore, and plugin manifests."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, Optional

from omni_router import OmniRouter, chat_with_fallback, stream_chunks
from opo_cli import OpoCliShell, validate_plugin_manifest
from qkd_hybrid import QBER_OPERATIONAL_MAX, HybridQkdSession, hkdf_sha3_256, run_qkd_benchmark


class TestQkdHybrid(unittest.TestCase):
    def test_hkdf_and_dual_source_hybrid_derivation(self) -> None:
        k1 = hkdf_sha3_256(b"ikm-a", b"salt", b"info", 32)
        k2 = hkdf_sha3_256(b"ikm-b", b"salt", b"info", 32)
        self.assertEqual(len(k1), 32)
        self.assertNotEqual(k1, k2)

        sess = HybridQkdSession(session_id="test-link", deterministic_seed=b"seed-123")
        ep = sess.establish_or_rotate(qber=0.025)
        self.assertEqual(ep.epoch_id, 1)
        self.assertTrue(ep.qkd_active)
        self.assertEqual(len(ep.session_key), 32)

    def test_qber_threshold_fallback_and_strict_reject(self) -> None:
        sess = HybridQkdSession(deterministic_seed=b"seed-qber")
        ep = sess.establish_or_rotate(qber=0.095, require_qkd=False)
        self.assertFalse(ep.qkd_active)

        with self.assertRaises(ValueError):
            sess.establish_or_rotate(qber=QBER_OPERATIONAL_MAX + 0.02, require_qkd=True)

    def test_auto_rotation_grace_window_and_tamper_rejection(self) -> None:
        sess = HybridQkdSession(max_bytes_per_epoch=64, deterministic_seed=b"seed-rot")
        sess.establish_or_rotate(qber=0.015)

        f1 = sess.seal_frame(b"A" * 64, aad=b"hdr1")
        self.assertEqual(f1["epoch_id"], 1)

        # Next frame exceeds 64-byte budget -> auto-rotates to epoch 2
        f2 = sess.seal_frame(b"B" * 32, aad=b"hdr2")
        self.assertEqual(f2["epoch_id"], 2)

        # In-flight epoch 1 frame still decrypts cleanly via 1-epoch grace window
        ok1, pt1 = sess.open_frame(f1, aad=b"hdr1")
        self.assertTrue(ok1)
        self.assertEqual(pt1, b"A" * 64)

        # Epoch 2 frame decrypts cleanly
        ok2, pt2 = sess.open_frame(f2, aad=b"hdr2")
        self.assertTrue(ok2)
        self.assertEqual(pt2, b"B" * 32)

        # Tampered AAD or ciphertext rejected
        ok_bad_aad, _ = sess.open_frame(f2, aad=b"wrong")
        self.assertFalse(ok_bad_aad)
        tampered = dict(f2, ciphertext_hex=("ff" + f2["ciphertext_hex"][2:]))
        ok_tamp, _ = sess.open_frame(tampered, aad=b"hdr2")
        self.assertFalse(ok_tamp)

    def test_deterministic_qkd_benchmark(self) -> None:
        res = run_qkd_benchmark(frames=120, payload_bytes=128)
        self.assertTrue(res["ok"])
        self.assertEqual(res["frames_verified"], 120)
        self.assertGreaterEqual(res["rotations"], 3)


class TestFallbackAndStreamingV06(unittest.TestCase):
    def test_stream_chunks_and_429_fallback_chain(self) -> None:
        chunks = stream_chunks("OPO v4.0 RedComm XG+ hybrid failover", chunk_size=12)
        self.assertEqual("".join(chunks), "OPO v4.0 RedComm XG+ hybrid failover")
        self.assertGreaterEqual(len(chunks), 3)

        def fail_429(url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
            raise RuntimeError("HTTP Error 429: Too Many Requests")

        router = OmniRouter(env={"NVIDIA_API_KEY": "test-only-placeholder"}, http_post=fail_429)
        res = chat_with_fallback(router, "Check status", fallback_backends=["offline"])
        self.assertEqual(res["backend"], "offline")
        self.assertEqual(res["recovered_from"], "nvidia")
        self.assertEqual(res["fallback_chain_tried"], ["nvidia", "offline"])


class TestPersistenceAndPluginManifestV06(unittest.TestCase):
    def test_persistent_auto_restore_and_qkd_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            buf1 = io.StringIO()
            s1 = OpoCliShell(workspace_root=root, stdout=buf1, stdin=io.StringIO(""), persist_history=True, json_mode=True, env={})
            s1.execute_line("/goal Verify QKD v0.6.0")
            s1.execute_line("/ui minimal")
            buf1.truncate(0)
            buf1.seek(0)
            s1.execute_line("/persistence persistent")
            self.assertTrue(json.loads(buf1.getvalue())["ok"])
            self.assertTrue((root / ".opo_state.json").is_file())

            # Restart shell in same workspace -> auto-restores goals, persistence_mode, and ui_mode
            buf2 = io.StringIO()
            s2 = OpoCliShell(workspace_root=root, stdout=buf2, stdin=io.StringIO(""), persist_history=True, json_mode=True, env={})
            self.assertEqual(s2.persistence_mode, "persistent")
            self.assertEqual(s2.ui.mode, "minimal")
            self.assertEqual(s2.active_goal, "Verify QKD v0.6.0")

            # Live qkd subsystem executes real benchmark
            buf2.truncate(0)
            buf2.seek(0)
            s2.execute_line("qkd")
            qdata = json.loads(buf2.getvalue())
            self.assertTrue(qdata["ok"])
            self.assertEqual(qdata["stage"], "verified_offline")
            self.assertEqual(qdata["frames_verified"], 100)

    def test_plugin_manifest_validation(self) -> None:
        ok, errs = validate_plugin_manifest({"name": "demo", "version": "1.0.0", "entry": "demo.py", "permissions": ["read"]})
        self.assertTrue(ok)
        self.assertEqual(errs, [])
        bad_ok, bad_errs = validate_plugin_manifest({"name": "", "permissions": "not-a-list"})
        self.assertFalse(bad_ok)
        self.assertGreaterEqual(len(bad_errs), 2)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "good_plugin.json").write_text(
                json.dumps({"name": "opo-telemetry", "version": "0.6.0", "entry": "telem.py", "permissions": ["read"]}),
                encoding="utf-8",
            )
            (root / "bad_plugin.json").write_text(json.dumps({"name": "broken"}), encoding="utf-8")

            buf = io.StringIO()
            shell = OpoCliShell(workspace_root=root, stdout=buf, stdin=io.StringIO(""), persist_history=False, json_mode=True, env={})
            shell.execute_line("/permissions trust")

            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("/plugin install bad_plugin.json")
            self.assertFalse(json.loads(buf.getvalue())["ok"])

            buf.truncate(0)
            buf.seek(0)
            shell.execute_line("/plugin install good_plugin.json")
            res = json.loads(buf.getvalue())
            self.assertTrue(res["ok"])
            self.assertEqual(res["name"], "opo-telemetry")


if __name__ == "__main__":
    unittest.main()
