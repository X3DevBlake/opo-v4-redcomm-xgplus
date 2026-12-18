"""
Playground–Exam Safe RSI Runner (v0.2.0)

Isolated Recursive Self-Improvement (RSI) evaluation harness:
- Copies candidate skill/prompt edits into an isolated temporary sandbox
- Executes automated baseline eval checks against the candidate
- Logs exact pass/fail delta vs. baseline score
- Promotes ONLY verified passing candidates with zero regression
"""

from __future__ import annotations

import dataclasses
import shutil
import tempfile
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

from skills_loader import parse_skill_frontmatter


@dataclasses.dataclass
class ExamCheck:
    name: str
    passed: bool
    detail: str


@dataclasses.dataclass
class RsiEvalReport:
    candidate_name: str
    baseline_passed: int
    candidate_passed: int
    total_checks: int
    delta: int
    promoted: bool
    reason: str
    promoted_path: Optional[str]
    timestamp_s: float
    checks: List[ExamCheck]


def _default_skill_exam(content: str) -> List[ExamCheck]:
    """Automated baseline exam for candidate SKILL.md files."""
    meta, body = parse_skill_frontmatter(content)
    return [
        ExamCheck(
            name="has_yaml_name",
            passed=bool(meta.get("name")),
            detail=f"name={meta.get('name', '<missing>')}",
        ),
        ExamCheck(
            name="has_yaml_description",
            passed=len(meta.get("description", "")) >= 10,
            detail=f"desc_len={len(meta.get('description', ''))}",
        ),
        ExamCheck(
            name="has_actionable_body",
            passed=len(body.strip()) >= 20,
            detail=f"body_len={len(body.strip())}",
        ),
        ExamCheck(
            name="no_hardcoded_secrets",
            passed=not any(
                tok in content
                for tok in ("AIzaSy", "sk-proj-", "sk-ant-", "ghp_")
            ),
            detail="secret_scan_clean",
        ),
    ]


class RsiSandboxRunner:
    """Executes Playground–Exam protocol in an isolated temporary directory."""

    def __init__(self, promote_dir: Optional[Path] = None):
        self.promote_dir = Path(promote_dir) if promote_dir else Path.cwd() / "rsi_promotions"

    def evaluate_and_promote(
        self,
        candidate_name: str,
        candidate_content: str,
        baseline_content: Optional[str] = None,
        exam_fn: Optional[Callable[[str], List[ExamCheck]]] = None,
        promote_on_pass: bool = True,
    ) -> RsiEvalReport:
        exam = exam_fn or _default_skill_exam

        with tempfile.TemporaryDirectory(prefix="opo_rsi_sandbox_") as tmpdir:
            sandbox = Path(tmpdir)
            cand_file = sandbox / candidate_name / "SKILL.md"
            cand_file.parent.mkdir(parents=True, exist_ok=True)
            cand_file.write_text(candidate_content, encoding="utf-8")

            baseline_checks = exam(baseline_content) if baseline_content is not None else []
            baseline_passed = sum(1 for c in baseline_checks if c.passed)

            sandboxed_text = cand_file.read_text(encoding="utf-8")
            cand_checks = exam(sandboxed_text)
            cand_passed = sum(1 for c in cand_checks if c.passed)
            total = len(cand_checks)
            delta = cand_passed - baseline_passed

            all_passed = total > 0 and cand_passed == total
            no_regression = cand_passed >= baseline_passed

            promoted = False
            promoted_path: Optional[str] = None
            if all_passed and no_regression and promote_on_pass:
                dest = self.promote_dir / candidate_name / "SKILL.md"
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cand_file, dest)
                promoted = True
                promoted_path = str(dest)
                reason = "all_checks_passed_and_promoted"
            elif all_passed and no_regression:
                reason = "all_checks_passed_dry_run"
            else:
                failed = [c.name for c in cand_checks if not c.passed]
                reason = f"quarantined_failed_checks:{','.join(failed)}"

        return RsiEvalReport(
            candidate_name=candidate_name,
            baseline_passed=baseline_passed,
            candidate_passed=cand_passed,
            total_checks=total,
            delta=delta,
            promoted=promoted,
            reason=reason,
            promoted_path=promoted_path,
            timestamp_s=round(time.time(), 2),
            checks=cand_checks,
        )

    def to_dict(self, report: RsiEvalReport) -> Dict[str, object]:
        return dataclasses.asdict(report)

    def evaluate_benchmark_promotion(
        self,
        candidate_name: str,
        baseline_bench: Dict[str, object],
        candidate_bench: Dict[str, object],
    ) -> Dict[str, object]:
        """Promote ONLY when benchmark pass rate improves with zero regressions."""
        from benchmarks_runner import BenchmarksRunner

        gate = BenchmarksRunner.compare_for_rsi(baseline_bench, candidate_bench)
        return {
            "candidate": candidate_name,
            "run_mode": candidate_bench.get("run_mode", "offline_smoke"),
            **gate,
            "status": "promoted" if gate["promote"] else "quarantined",
        }
