"""Offline unit tests for OpenAI Skydive-parity features inside Skynet (v0.7.0)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from skynet_engine import (
    OVERLAY_KINDS,
    SPEED_PRESETS,
    ScreenStream,
    SkynetEngine,
    evaluate_safety_monitor,
)


class TestSkydiveParity(unittest.TestCase):
    def test_screen_stream_ring_buffer_and_zero_retention(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "frames"
            stream = ScreenStream(max_frames=3, fps=5.0, zero_retention=True, persist_dir=pdir)
            stream.start()
            for i in range(5):
                f = stream.push_frame(label=f"f{i}")
                self.assertFalse(f["persisted"])
            self.assertEqual(len(stream.snapshot()), 3)
            self.assertEqual(stream.latest()["label"], "f4")
            self.assertFalse(pdir.exists())  # zero-retention never writes to disk

            stopped = stream.stop()
            self.assertFalse(stopped["active"])
            self.assertEqual(stopped["frames_retained"], 0)

    def test_voice_text_switching_and_early_action_queue(self) -> None:
        eng = SkynetEngine(zero_retention=True)
        self.assertEqual(eng.input_mode, "text")
        res_v = eng.set_input_mode("voice")
        self.assertTrue(res_v["ok"])
        self.assertEqual(eng.input_mode, "voice")
        self.assertFalse(eng.set_input_mode("telepathy")["ok"])

        eng.enqueue_early_action("screenshot", {"label": "q1"})
        eng.enqueue_early_action("click", {"x": 12, "y": 34})
        drained = eng.drain_action_queue(dry_run=True)
        self.assertEqual(len(drained), 2)
        self.assertTrue(all(r["ok"] for r in drained))

    def test_overlay_teach_mode_annotations(self) -> None:
        eng = SkynetEngine(zero_retention=True)
        for kind in ("circle", "pointer", "highlight", "note"):
            r = eng.annotate(kind, color="#ffaa00", x=100, y=200, text="Click here")
            self.assertTrue(r["ok"])
        self.assertEqual(len(eng.overlays), 4)
        self.assertTrue(eng.annotate("clear")["ok"])
        self.assertEqual(len(eng.overlays), 0)
        self.assertFalse(eng.annotate("invalid_shape")["ok"])
        self.assertIn("circle", OVERLAY_KINDS)

    def test_speed_presets_and_user_input_priority(self) -> None:
        eng = SkynetEngine(zero_retention=True)
        for profile in SPEED_PRESETS:
            r = eng.set_speed_profile(profile)
            self.assertTrue(r["ok"])
            self.assertEqual(eng.speed_profile, profile)
        self.assertFalse(eng.set_speed_profile("warp")["ok"])

        eng.yield_to_user(True)
        blocked = eng.execute_action("click", {"x": 1, "y": 2}, dry_run=True)
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["error"], "yielded_to_user")

        eng.yield_to_user(False)
        resumed = eng.execute_action("click", {"x": 1, "y": 2}, dry_run=True)
        self.assertTrue(resumed["ok"])

    def test_two_tier_safety_monitor_and_double_esc_kill_switch(self) -> None:
        # Tier-1 destructive pattern blocked instantly
        t1 = evaluate_safety_monitor("type", {"text": "rm -rf /"})
        self.assertFalse(t1["allowed"])
        self.assertEqual(t1["tier"], 1)

        # Tier-2 high-impact keyword paused for review when no reviewer approves
        t2_pause = evaluate_safety_monitor("type", {"text": "delete account now"})
        self.assertFalse(t2_pause["allowed"])
        self.assertEqual(t2_pause["tier"], 2)
        self.assertEqual(t2_pause["decision"], "pause_for_review")

        # Tier-2 approved via custom reviewer hook
        t2_ok = evaluate_safety_monitor(
            "type",
            {"text": "send status update"},
            tier2_reviewer=lambda act, p: {"approved": True, "reason": "user verified"},
        )
        self.assertTrue(t2_ok["allowed"])
        self.assertEqual(t2_ok["tier"], 2)

        # Engine-level enforcement
        eng = SkynetEngine(zero_retention=True)
        b1 = eng.execute_action("type", {"text": "rm -rf /"}, dry_run=True)
        self.assertFalse(b1["ok"])
        self.assertIn("safety_tier1", b1["error"])

        b2 = eng.execute_action("type", {"text": "purchase item"}, dry_run=True)
        self.assertFalse(b2["ok"])
        self.assertIn("safety_tier2", b2["error"])

        # Double-Esc within 1.0s triggers kill switch
        first = eng.register_escape_press(timestamp=10.0)
        self.assertFalse(first["stopped"])
        second_late = eng.register_escape_press(timestamp=11.5)
        self.assertFalse(second_late["stopped"])
        third_fast = eng.register_escape_press(timestamp=12.1)
        self.assertTrue(third_fast["stopped"])
        self.assertEqual(third_fast["trigger"], "double_escape")


if __name__ == "__main__":
    unittest.main()
