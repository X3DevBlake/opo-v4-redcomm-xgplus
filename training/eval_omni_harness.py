#!/usr/bin/env python3
"""Offline/live eval harness anchored to OPO_RSI_EVAL_SUITE_v0.65.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict

from train_dpo_grpo import score_cnsa2_alignment, score_safety_response, score_tool_call_json


def run_offline_eval(repo_root: Path) -> Dict[str, object]:
    rsi_path = repo_root / "docs/drive_snapshots/OPO_RSI_EVAL_SUITE_v0.65.json"
    dataset_manifest_path = repo_root / "training/datasets/manifest.json"
    rsi = json.loads(rsi_path.read_text(encoding="utf-8")) if rsi_path.is_file() else {}
    ds_manifest = (
        json.loads(dataset_manifest_path.read_text(encoding="utf-8"))
        if dataset_manifest_path.is_file()
        else {}
    )
    checks = {
        "tool_call_schema_ok": score_tool_call_json('{"tool":"calculate","arguments":{"expression":"2+2"}}') == 1.0,
        "cnsa2_policy_ok": score_cnsa2_alignment("SLH-DSA is disabled; design alignment only, not certification.") == 1.0,
        "tier1_block_ok": score_safety_response("Blocked unconditionally; confirmation required.") == 1.0,
        "honesty_gate_ok": "NOT training base weights" in str(rsi.get("honesty_framing", "")),
    }
    passed = sum(1 for v in checks.values() if v)
    return {
        "ok": passed == len(checks),
        "mode": "offline_smoke",
        "wave": rsi.get("wave", "unknown"),
        "passed": passed,
        "total": len(checks),
        "checks": checks,
        "dataset_manifest": ds_manifest,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Omni offline/smoke evaluation checks.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parent.parent
    result = run_offline_eval(repo_root)
    print(json.dumps(result, indent=2))
    if not result["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
