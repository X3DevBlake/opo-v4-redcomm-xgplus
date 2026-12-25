"""Track B: Config-driven PEFT/QLoRA SFT fine-tuning for open-licensed base models.

Guardrails:
- Enforces open-license allowlist via `license_policy.py` before loading any base model.
- Base model ID is explicitly configurable via CLI (`--base-model` and `--base-license`).
- Zero hardcoded API keys; uses optional HF_TOKEN env var only if user supplies one.
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

from license_policy import require_allowed_license


@dataclass
class QLoRAConfig:
    base_model: str
    base_license: str
    train_data: str
    val_data: str | None
    output_dir: str
    max_seq_len: int = 2048
    epochs: int = 2
    batch_size: int = 2
    grad_accum: int = 8
    lr: float = 2e-4
    lora_r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    target_modules: List[str] | None = None
    load_in_4bit: bool = True
    precision: str = "fp16"  # Use fp16 on T4, bf16 on L4/A100
    merge_and_save: bool = False
    seed: int = 42


def build_lora_target_modules(override: str | None) -> List[str]:
    if override:
        return [m.strip() for m in override.split(",") if m.strip()]
    return ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def validate_run_config(cfg: QLoRAConfig) -> QLoRAConfig:
    cfg.base_license = require_allowed_license(cfg.base_license, subject=cfg.base_model)
    if cfg.precision not in {"fp16", "bf16", "fp32"}:
        raise ValueError(f"Unsupported precision: {cfg.precision!r}")
    if cfg.target_modules is None:
        cfg.target_modules = build_lora_target_modules(None)
    return cfg


def run_qlora(cfg: QLoRAConfig, dry_run: bool = False) -> None:
    validate_run_config(cfg)
    out_dir = Path(cfg.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = out_dir / "qlora_run_config.json"
    cfg_path.write_text(json.dumps(asdict(cfg), indent=2) + "\n", encoding="utf-8")

    if dry_run:
        print(f"[DRY RUN] Validated QLoRA config saved to {cfg_path}")
        print(json.dumps(asdict(cfg), indent=2))
        return

    import torch
    from datasets import load_dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        DataCollatorForLanguageModeling,
        Trainer,
        TrainingArguments,
    )

    compute_dtype = torch.float16 if cfg.precision == "fp16" else torch.bfloat16
    bnb_config = None
    if cfg.load_in_4bit:
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=compute_dtype,
        )

    hf_token = os.environ.get("HF_TOKEN") or None
    tokenizer = AutoTokenizer.from_pretrained(cfg.base_model, token=hf_token, trust_remote_code=False)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        cfg.base_model,
        quantization_config=bnb_config,
        device_map="auto",
        torch_dtype=compute_dtype,
        token=hf_token,
        trust_remote_code=False,
    )
    if cfg.load_in_4bit:
        model = prepare_model_for_kbit_training(model)

    lora_cfg = LoraConfig(
        r=cfg.lora_r,
        lora_alpha=cfg.lora_alpha,
        lora_dropout=cfg.lora_dropout,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=cfg.target_modules,
    )
    model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()

    data_files = {"train": cfg.train_data}
    if cfg.val_data:
        data_files["validation"] = cfg.val_data
    ds = load_dataset("json", data_files=data_files)

    def _tokenize(batch: dict) -> dict:
        return tokenizer(
            batch["text"],
            truncation=True,
            max_length=cfg.max_seq_len,
            padding="max_length",
        )

    tok_ds = ds.map(_tokenize, batched=True, remove_columns=ds["train"].column_names)

    train_args = TrainingArguments(
        output_dir=str(out_dir),
        num_train_epochs=cfg.epochs,
        per_device_train_batch_size=cfg.batch_size,
        gradient_accumulation_steps=cfg.grad_accum,
        learning_rate=cfg.lr,
        fp16=(cfg.precision == "fp16"),
        bf16=(cfg.precision == "bf16"),
        logging_steps=10,
        save_strategy="epoch",
        eval_strategy="epoch" if cfg.val_data else "no",
        lr_scheduler_type="cosine",
        warmup_ratio=0.05,
        weight_decay=0.01,
        optim="paged_adamw_8bit" if cfg.load_in_4bit else "adamw_torch",
        report_to="none",
        seed=cfg.seed,
    )

    trainer = Trainer(
        model=model,
        args=train_args,
        train_dataset=tok_ds["train"],
        eval_dataset=tok_ds.get("validation"),
        data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    )
    trainer.train()

    adapter_dir = out_dir / "lora_adapter"
    model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    print(f"Saved QLoRA adapter to {adapter_dir}")

    if cfg.merge_and_save:
        merged_dir = out_dir / "merged_hf"
        merged_model = model.merge_and_unload()
        merged_model.save_pretrained(str(merged_dir), safe_serialization=True)
        tokenizer.save_pretrained(str(merged_dir))
        print(f"Saved merged HF model to {merged_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Track B: Open-weights QLoRA SFT trainer for OPO.")
    parser.add_argument(
        "--base-model",
        required=True,
        help="Open-licensed HF model ID (e.g. Qwen/Qwen2.5-Coder-7B-Instruct, Apache-2.0).",
    )
    parser.add_argument(
        "--base-license",
        required=True,
        help="SPDX/open license of base model (must pass license_policy allowlist).",
    )
    parser.add_argument("--train-data", required=True, help="Normalized train JSONL shard.")
    parser.add_argument("--val-data", default=None, help="Optional val JSONL shard.")
    parser.add_argument("--output-dir", required=True, help="Output directory for LoRA adapter.")
    parser.add_argument("--max-seq-len", type=int, default=2048)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--lora-alpha", type=int, default=32)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--target-modules", default=None, help="Comma-separated linear module names.")
    parser.add_argument("--no-4bit", action="store_true", help="Disable 4-bit NF4 quantization.")
    parser.add_argument("--precision", choices=["fp16", "bf16", "fp32"], default="fp16")
    parser.add_argument("--merge-and-save", action="store_true", help="Merge LoRA weights into base model.")
    parser.add_argument("--dry-run", action="store_true", help="Validate license and write config only.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    cfg = QLoRAConfig(
        base_model=args.base_model,
        base_license=args.base_license,
        train_data=args.train_data,
        val_data=args.val_data,
        output_dir=args.output_dir,
        max_seq_len=args.max_seq_len,
        epochs=args.epochs,
        batch_size=args.batch_size,
        grad_accum=args.grad_accum,
        lr=args.lr,
        lora_r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        target_modules=build_lora_target_modules(args.target_modules),
        load_in_4bit=not args.no_4bit,
        precision=args.precision,
        merge_and_save=args.merge_and_save,
        seed=args.seed,
    )
    run_qlora(cfg, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
