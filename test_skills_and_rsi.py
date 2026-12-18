"""Automated offline unit tests for skills_loader.py and rsi_runner.py (v0.2.0)."""

import tempfile
import unittest
from pathlib import Path

from rsi_runner import RsiSandboxRunner
from skills_loader import McpRegistry, discover_skills, generate_skill_proposal, parse_skill_frontmatter


class TestSkillsMcpAndRsi(unittest.TestCase):
    def test_01_parse_skill_frontmatter_and_discover(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = root / "sample-skill"
            sdir.mkdir(parents=True)
            md = generate_skill_proposal(
                name="opo-test-skill",
                description="Verify OPO telemetry thresholds offline.",
                rule_body="Always run unit tests offline before promoting changes.",
            )
            (sdir / "SKILL.md").write_text(md, encoding="utf-8")

            meta, body = parse_skill_frontmatter(md)
            self.assertEqual(meta["name"], "opo-test-skill")
            self.assertIn("unit tests offline", body)

            found = discover_skills(extra_dirs=[root], include_home=False)
            names = [s.name for s in found]
            self.assertIn("opo-test-skill", names)

    def test_02_mcp_registry_safe_default_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "mcp_servers.json"
            reg = McpRegistry(config_path=cfg)
            entry = reg.register_server("local-fs", "python3", ["-m", "demo_mcp"])
            self.assertFalse(entry["enabled"])
            self.assertTrue(entry["requires_permission"])
            self.assertIn("local-fs", reg.list_servers())
            self.assertTrue(reg.remove_server("local-fs"))
            self.assertEqual(reg.list_servers(), {})

    def test_03_rsi_promotes_passing_candidate_and_logs_delta(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runner = RsiSandboxRunner(promote_dir=Path(tmp) / "promoted")
            baseline = "---\nname: demo\ndescription: short\n---\n\nshort\n"
            good = generate_skill_proposal(
                name="demo",
                description="A comprehensive OPO skill description for testing.",
                rule_body="Step 1: Verify failover bounds. Step 2: Confirm 0 regressions before promoting.",
            )
            report = runner.evaluate_and_promote("demo", good, baseline_content=baseline, promote_on_pass=True)
            self.assertTrue(report.promoted)
            self.assertEqual(report.candidate_passed, report.total_checks)
            self.assertGreater(report.delta, 0)
            self.assertTrue(Path(report.promoted_path).is_file())

    def test_04_rsi_quarantines_failing_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runner = RsiSandboxRunner(promote_dir=Path(tmp) / "promoted")
            bad = "no frontmatter and too short"
            report = runner.evaluate_and_promote("bad-skill", bad, promote_on_pass=True)
            self.assertFalse(report.promoted)
            self.assertIsNone(report.promoted_path)
            self.assertIn("quarantined_failed_checks", report.reason)


if __name__ == "__main__":
    unittest.main(verbosity=2)
