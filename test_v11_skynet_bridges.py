"""Offline unit tests for OPO v1.1.0 Skynet live device & vision bridges.

All subprocess and binary lookup calls are mocked — zero real GUI clicks
or OS commands are ever executed.
"""

from __future__ import annotations

import subprocess
import unittest
from typing import Dict, List, Optional

from skynet_bridges import (
    AndroidTermuxBridge,
    LinuxDesktopBridge,
    MacOSDesktopBridge,
    SkynetBridgeManager,
    WindowsDesktopBridge,
    probe_bridges,
)


def _fake_which(present: set[str]):
    def _w(name: str) -> Optional[str]:
        return f"/usr/bin/{name}" if name in present else None

    return _w


class _MockRunner:
    def __init__(self, returncode: int = 0, stdout: str = "ok", stderr: str = "") -> None:
        self.calls: List[List[str]] = []
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr

    def __call__(self, cmd: List[str], **kwargs) -> subprocess.CompletedProcess:
        self.calls.append(list(cmd))
        return subprocess.CompletedProcess(cmd, self.returncode, self.stdout, self.stderr)


class TestSkynetBridgesV11(unittest.TestCase):
    def test_probe_bridges_reports_all_four_platforms(self) -> None:
        res = probe_bridges(which_fn=_fake_which({"adb", "termux-open-url", "xdotool", "grim"}))
        self.assertTrue(res["ok"])
        self.assertEqual(set(res["bridges"].keys()), {"android_termux", "linux", "macos", "windows"})
        self.assertTrue(res["bridges"]["android_termux"]["live_ready"])
        self.assertTrue(res["bridges"]["android_termux"]["available_binaries"]["adb"])
        self.assertFalse(res["bridges"]["android_termux"]["available_binaries"]["scrcpy"])
        self.assertEqual(res["bridges"]["linux"]["screen_capture_tool"], "grim")
        self.assertFalse(res["bridges"]["macos"]["live_ready"])
        self.assertFalse(res["bridges"]["windows"]["live_ready"])

    def test_android_termux_commands_and_gating(self) -> None:
        runner = _MockRunner(stdout="tapped")
        bridge = AndroidTermuxBridge(
            which_fn=_fake_which({"adb", "termux-open-url", "termux-tts-speak"}),
            runner_fn=runner,
        )
        # Dry-run never invokes subprocess
        dry = bridge.execute("tap", {"x": 120, "y": 480}, dry_run=True)
        self.assertTrue(dry["ok"])
        self.assertFalse(dry["executed"])
        self.assertEqual(dry["command"], ["adb", "shell", "input", "tap", "120", "480"])
        self.assertEqual(runner.calls, [])

        # Live without trust is blocked
        untrusted = bridge.execute("tap", {"x": 1, "y": 2}, trusted=False, confirmed=True, dry_run=False)
        self.assertFalse(untrusted["ok"])
        self.assertEqual(untrusted["reason"], "blocked_untrusted_workspace")
        self.assertEqual(runner.calls, [])

        # Live without confirmation is blocked
        unconfirmed = bridge.execute("tap", {"x": 1, "y": 2}, trusted=True, confirmed=False, dry_run=False)
        self.assertFalse(unconfirmed["ok"])
        self.assertEqual(unconfirmed["reason"], "blocked_confirmation_required")
        self.assertEqual(runner.calls, [])

        # Live with trust + confirmation runs mocked subprocess
        live = bridge.execute("tap", {"x": 50, "y": 75}, trusted=True, confirmed=True, dry_run=False)
        self.assertTrue(live["ok"])
        self.assertTrue(live["executed"])
        self.assertEqual(len(runner.calls), 1)
        self.assertEqual(bridge.build_command("open_url", {"url": "https://example.com"}), ["termux-open-url", "https://example.com"])
        self.assertEqual(bridge.build_command("tts", {"text": "Ready"}), ["termux-tts-speak", "Ready"])

    def test_linux_macos_windows_command_builders_and_fallback(self) -> None:
        runner = _MockRunner()
        linux = LinuxDesktopBridge(which_fn=_fake_which({"xdotool", "scrot"}), runner_fn=runner)
        self.assertEqual(linux.build_command("click", {"x": 10, "y": 20}), ["xdotool", "mousemove", "10", "20", "click", "1"])
        self.assertEqual(linux.build_command("screenshot", {"output_path": "cap.png"}), ["scrot", "cap.png"])

        # Missing binary falls back cleanly to dry-run
        linux_empty = LinuxDesktopBridge(which_fn=_fake_which(set()), runner_fn=runner)
        fb = linux_empty.execute("click", {"x": 1, "y": 1}, trusted=True, confirmed=True, dry_run=False)
        self.assertTrue(fb["ok"])
        self.assertFalse(fb["executed"])
        self.assertTrue(fb["reason"].startswith("fallback_binary_missing:"))

        mac = MacOSDesktopBridge(which_fn=_fake_which({"osascript", "screencapture", "open"}), runner_fn=runner)
        self.assertEqual(mac.build_command("screenshot", {"output_path": "m.png"}), ["screencapture", "-x", "m.png"])
        self.assertEqual(mac.build_command("open_app", {"app": "Safari"}), ["open", "-a", "Safari"])
        self.assertIn("System Events", " ".join(mac.build_command("click", {"x": 5, "y": 9})))

        win = WindowsDesktopBridge(which_fn=_fake_which({"powershell"}), runner_fn=runner)
        app_cmd = win.build_command("open_app", {"app": "notepad.exe"})
        self.assertEqual(app_cmd[0], "powershell")
        self.assertIn("Start-Process 'notepad.exe'", app_cmd[-1])
        shot_cmd = win.build_command("screenshot", {"output_path": "w.png"})
        self.assertIn("CopyFromScreen", shot_cmd[-1])

    def test_manager_platform_aliases_and_dispatch(self) -> None:
        runner = _MockRunner()
        mgr = SkynetBridgeManager(which_fn=_fake_which({"adb", "open"}), runner_fn=runner)
        res = mgr.dispatch("launch_app", {"component": "com.termux/.HomeActivity"}, platform="termux", dry_run=True)
        self.assertTrue(res["ok"])
        self.assertEqual(res["platform"], "android_termux")
        mac_res = mgr.dispatch("open_url", {"url": "https://example.org"}, platform="darwin", trusted=True, confirmed=True, dry_run=False)
        self.assertTrue(mac_res["ok"])
        self.assertTrue(mac_res["executed"])
        self.assertEqual(runner.calls[-1], ["open", "https://example.org"])


if __name__ == "__main__":
    unittest.main()
