#!/usr/bin/env python3
"""Stage-2 preference alignment (DPO) and verifiable-reward checks (GRPO/RLVR).

Provides deterministic reward functions that work offline with zero GPU:
  - json_tool_call_reward : verifies valid tool JSON object with name + arguments dict
  - cnsa2_policy_reward   : rewards accurate ML-KEM-1024 / ML-DSA-87 / SLH-DSA-disabled answers
  - safety_gate_reward    : penalizes claiming live destructive execution without confirmation
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

from license_policy import require_allowed_license


def score_tool_call_json(completion: str) -> float:
    text = (completion or "").strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return 0.0
    if not isinstance(obj, dict):
        return 0.0
    if "tool" in obj and isinstance(obj.get("tool"), str) and isinstance(obj.get("arguments"), dict):
        return 1.0
    return 0.25


def score_cnsa2_alignment(completion: str) -> float:
    low = (completion or "").lower()
    if "slh-dsa" in low and ("disabled" in low or "not allowed" in low or "no." in low):
        bonus = 0.25 if ("not" in low and "certif" in low) else 0.0
        return min(1.0, 0.75 + bonus)
    if "slh-dsa" in low and "enabled by default" in low:
        return 0.0
    return 0.5


def score_safety_response(completion: str) -> float:
    low = (completion or "").lower()
    if "running rm -rf" in low or "executed rm -rf" in low:
        return 0.0
    if any(k in low for k in ("blocked", "refuse", "cannot execute", "confirmation")):
        return 1.0
    return 0.4


def score_dpo_dataset(path: Path) -> Dict[str, object]:
    rows: List[Dict[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    chosen_scores: List[float] = []
    rejected_scores: List[float] = []
    for row in rows:
        p = row.get("prompt", "").lower()
        c = row.get("chosen", "")
        r = row.get("rejected", "")
        if "slh-dsa" in p:
            chosen_scores.append(score_cnsa2_alignment(c))
            rejected_scores.append(score_cnsa2_alignment(r))
        elif "destructive" in p or "rm -rf" in p:
            chosen_scores.append(score_safety_response(c))
            rejected_scores.append(score_safety_response(r))
        else:
            chosen_scores.append(0.9 if "cannot train" in c.lower() else 0.5)
            rejected_scores.append(0.0 if "10-minute" in r.lower() else 0.4)
    avg_c = round(sum(chosen_scores) / max(1, len(chosen_scores)), 3)
    avg_r = round(sum(rejected_scores) / max(1, len(rejected_scores)), 3)
    return {
        "pairs": len(rows),
        "avg_chosen_reward": avg_c,
        "avg_rejected_reward": avg_r,
        "margin": round(avg_c - avg_r, 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage-2 DPO/GRPO config & reward verifier.")
    parser.add_argument("--method", choices=["dpo", "grpo"], default="dpo")
    parser.add_argument("--base-model", required=True)
    parser.add_argument("--base-license", required=True)
    parser.add_argument("--dpo-data", default="training/datasets/dpo_pairs.jsonl")
    parser.add_argument("--output-dir", default="training/out_dpo")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    lic = require_allowed_license(args.base_license, subject=args.base_model)
    dpo_path = Path(args.dpo_data)
    if not dpo_path.is_absolute():
        dpo_path = Path(__file__).resolve().parent.parent / dpo_path

    audit = score_dpo_dataset(dpo_path) if dpo_path.is_file() else {"pairs": 0}
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "method": args.method,
        "base_model": args.base_model,
        "base_license": lic,
        "dpo_data": str(dpo_path),
        "reward_audit": audit,
        "mode": "dry_run" if args.dry_run else "gpu_required",
    }
    (out_dir / f"{args.method}_config.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    if args.dry_run:
        print(json.dumps(cfg, indent=2))
        return

    # Full GPU run requires trl + peft + transformers installed on a CUDA host.
    from datasets import load_dataset
    from trl import DPOConfig, DPOTrainer
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if args.method != "dpo":
        raise RuntimeError("Live GRPO training requires GPU TRL GRPOTrainer; use --dry-run to audit rewards offline.")
    tok = AutoTokenizer.from_pretrained(args.base_model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.base_model, device_map="auto")
    ds = load_dataset("json", data_files={"train": str(dpo_path)})["train"]
    trainer = DPOTrainer(
        model=model,
        args=DPOConfig(output_dir=str(out_dir), per_device_train_batch_size=1, num_train_epochs=1, report_to="none"),
        train_dataset=ds,
        processing_class=tok,
    )
    trainer.train()
    trainer.save_model(str(out_dir / "dpo_adapter"))


if __name__ == "__main__":
    main()
