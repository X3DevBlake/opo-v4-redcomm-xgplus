"""Unit and integration test suite for RedComm XG+ SCION + NTN + MPQUIC Failover Core (v0.1)."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from redcomm_xgplus_failover import (
    FailoverPolicy,
    LinkState,
    MpQuicFailoverDaemon,
    PathMedium,
    ScionHop,
    ScionPath,
    build_default_topology,
    run_benchmark_simulation,
)


class TestRedCommXgPlusFailover(unittest.TestCase):
    def setUp(self) -> None:
        self.now_s = 1_797_550_000.0
        self.daemon = MpQuicFailoverDaemon()
        for path in build_default_topology(self.now_s):
            ok, reason = self.daemon.register_path(path, now_s=self.now_s)
            self.assertTrue(ok, f"Expected valid path registration, got {reason}")

    def test_01_reject_expired_scion_path(self) -> None:
        expired = ScionPath(
            path_id="expired-path",
            medium=PathMedium.TERRESTRIAL_FIBER,
            hops=[ScionHop(19, "ffaa:1:101", 0, 1)],
            mtu_bytes=1500,
            rtt_ms=10.0,
            jitter_ms=1.0,
            loss_rate=0.0,
            bandwidth_mbps=10000.0,
            expiry_epoch_s=self.now_s - 10.0,
        )
        expired.mac_hex = expired.compute_mac()
        ok, reason = self.daemon.register_path(expired, now_s=self.now_s)
        self.assertFalse(ok)
        self.assertEqual(reason, "path_expired")

    def test_02_reject_tampered_mac(self) -> None:
        tampered = build_default_topology(self.now_s)[0]
        tampered.path_id = "tampered-path"
        tampered.mac_hex = "0" * 32
        ok, reason = self.daemon.register_path(tampered, now_s=self.now_s)
        self.assertFalse(ok)
        self.assertEqual(reason, "mac_mismatch")

    def test_03_reject_mtu_below_quic_minimum(self) -> None:
        small_mtu = ScionPath(
            path_id="small-mtu",
            medium=PathMedium.LEO_NTN,
            hops=[ScionHop(19, "ffaa:1:101", 0, 1)],
            mtu_bytes=1200,
            rtt_ms=30.0,
            jitter_ms=2.0,
            loss_rate=0.001,
            bandwidth_mbps=500.0,
            expiry_epoch_s=self.now_s + 3600.0,
        )
        small_mtu.mac_hex = small_mtu.compute_mac()
        ok, reason = self.daemon.register_path(small_mtu, now_s=self.now_s)
        self.assertFalse(ok)
        self.assertEqual(reason, "mtu_below_quic_min")

    def test_04_initial_primary_and_backup_selection(self) -> None:
        telem = self.daemon.step(now_s=self.now_s + 1)
        self.assertEqual(telem["state"], LinkState.ACTIVE.value)
        self.assertEqual(telem["primary_path"], "scion-fiber-us-eu-01")
        self.assertEqual(telem["backup_path"], "scion-subsea-oisl-01")

    def test_05_hard_fiber_cut_triggers_sub_50ms_failover(self) -> None:
        self.daemon.step(now_s=self.now_s + 1)
        self.daemon.paths["scion-fiber-us-eu-01"].up = False
        telem = self.daemon.step(now_s=self.now_s + 2)
        self.assertEqual(telem["state"], LinkState.FAILOVER.value)
        self.assertEqual(telem["primary_path"], "scion-subsea-oisl-01")
        self.assertLess(telem["switchover_p99_ms"], 50.0)

    def test_06_hysteresis_prevents_transient_flap(self) -> None:
        self.daemon.step(now_s=self.now_s + 1)
        # Single-tick jitter spike should degrade but NOT immediately fail over
        self.daemon.paths["scion-fiber-us-eu-01"].jitter_ms = 40.0
        telem = self.daemon.step(now_s=self.now_s + 2)
        self.assertEqual(telem["state"], LinkState.DEGRADED.value)
        self.assertEqual(telem["primary_path"], "scion-fiber-us-eu-01")
        # Recover on next tick -> returns to ACTIVE without failover event
        self.daemon.paths["scion-fiber-us-eu-01"].jitter_ms = 1.2
        telem2 = self.daemon.step(now_s=self.now_s + 3)
        self.assertEqual(telem2["state"], LinkState.ACTIVE.value)
        self.assertEqual(telem2["failover_count"], 0)

    def test_07_sustained_degradation_fails_over_after_hold_window(self) -> None:
        self.daemon.step(now_s=self.now_s + 1)
        self.daemon.paths["scion-fiber-us-eu-01"].loss_rate = 0.08
        for t in range(2, 5):
            telem = self.daemon.step(now_s=self.now_s + t)
        self.assertEqual(telem["state"], LinkState.FAILOVER.value)
        self.assertEqual(telem["primary_path"], "scion-subsea-oisl-01")

    def test_08_dual_path_failure_falls_back_to_leo_ntn(self) -> None:
        self.daemon.step(now_s=self.now_s + 1)
        self.daemon.paths["scion-fiber-us-eu-01"].up = False
        self.daemon.paths["scion-subsea-oisl-01"].up = False
        telem = self.daemon.step(now_s=self.now_s + 2)
        self.assertEqual(telem["primary_path"], "scion-leo-ntn-rel19-01")
        self.assertEqual(telem["backup_path"], "scion-geo-ntn-backup-01")

    def test_09_all_paths_down_transitions_to_isolated(self) -> None:
        self.daemon.step(now_s=self.now_s + 1)
        for p in self.daemon.paths.values():
            p.up = False
        telem = self.daemon.step(now_s=self.now_s + 2, burst_packets=50)
        self.assertEqual(telem["state"], LinkState.ISOLATED.value)
        self.assertIsNone(telem["primary_path"])
        self.assertEqual(telem["packets_dropped"], 50)

    def test_10_primary_recovery_requires_stability_window(self) -> None:
        self.daemon.step(now_s=self.now_s + 1)
        self.daemon.paths["scion-fiber-us-eu-01"].up = False
        self.daemon.step(now_s=self.now_s + 2)
        self.assertEqual(self.daemon.primary_path_id, "scion-subsea-oisl-01")

        # Bring fiber back up; requires 4 stable ticks before promotion
        self.daemon.paths["scion-fiber-us-eu-01"].up = True
        for t in range(3, 6):
            telem = self.daemon.step(now_s=self.now_s + t)
            self.assertEqual(telem["state"], LinkState.RECOVERING.value)
            self.assertEqual(telem["primary_path"], "scion-subsea-oisl-01")
        telem_promoted = self.daemon.step(now_s=self.now_s + 6)
        self.assertEqual(telem_promoted["state"], LinkState.ACTIVE.value)
        self.assertEqual(telem_promoted["primary_path"], "scion-fiber-us-eu-01")

    def test_11_redundant_striping_improves_delivery_ratio(self) -> None:
        single = MpQuicFailoverDaemon(FailoverPolicy(redundant_striping_enabled=False))
        dual = MpQuicFailoverDaemon(FailoverPolicy(redundant_striping_enabled=True))
        for d in (single, dual):
            for p in build_default_topology(self.now_s):
                p.loss_rate = 0.05 if p.path_id == "scion-fiber-us-eu-01" else 0.01
                d.register_path(p, now_s=self.now_s)
        t_single = single.step(now_s=self.now_s + 1, burst_packets=1000)
        t_dual = dual.step(now_s=self.now_s + 1, burst_packets=1000)
        self.assertGreater(t_dual["delivery_ratio"], t_single["delivery_ratio"])

    def test_12_benchmark_simulation_end_to_end(self) -> None:
        res = run_benchmark_simulation()
        self.assertEqual(res["tick"], 20)
        self.assertGreaterEqual(res["failover_count"], 2)
        self.assertGreater(res["delivery_ratio"], 0.999)
        self.assertLess(res["switchover_p99_ms"], 50.0)

    def test_13_cli_daemon_check_and_simulate(self) -> None:
        script = Path(__file__).parent / "redcomm_xgplus_failover.py"
        out = subprocess.check_output([sys.executable, str(script), "--mode", "daemon-check"], text=True)
        parsed = json.loads(out)
        self.assertEqual(parsed["status"], "healthy")
        self.assertEqual(parsed["version"], "0.1.0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
