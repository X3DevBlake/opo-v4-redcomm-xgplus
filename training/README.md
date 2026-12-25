# Omni Model Training & Frontier Parity Guide

> **Honesty First (no hype):** You **cannot** train a frontier base LLM from scratch (like **Gemini 4 Neon**, `gemini-4-neon`, 1M context, native multimodal reasoning) inside a browser, laptop, single GPU, or Kaggle's T4×2 quota. Training frontier base weights requires thousands to tens of thousands of TPU/H100/B200 accelerators, trillions of tokens, and tens to hundreds of millions of dollars.

## How Omni Actually Reaches Frontier Capability Today

| Layer | Role | How to Run It |
| --- | --- | --- |
| **1. Frontier Routing** | Complex coding, 1M context, multimodal Computer Use | Route to `gemini-4-neon`, `gemini-4-carbon`, `gemini-4-hydrogen`, `gemini-4-argon`, or OpenAI / Anthropic / OpenRouter / Groq via `GEMINI_API_KEY` etc. |
| **2. Open-Weight Post-Training (`training/`)** | Specialize an open-weight model on OPO tool calling, CNSA 2.0 policy, and Drive RAG | Fine-tune `Qwen/Qwen2.5-Coder-7B-Instruct` (Kaggle T4×2) or `google/gemma-4-26b-a4b-it` / `google/gemma-4-31b-it` (L4/A100) with **QLoRA + DPO/GRPO** |
| **3. Omni Agent Harness (`omni_runtime/`)** | Close the practical capability gap | RAG, MCP `2026-07-28`, plugins/connectors, Gemini 4 Computer Use loop, cross-OS `127.0.0.1` device bridge, and strict Tier-1 safety gates |

## Quickstart (Reproducible Pipeline)

### 1. Build grounded SFT & DPO JSONL shards from this repo
```bash
python3 training/build_omni_dataset.py --out-dir training/datasets
```

### 2. Validate license + dry-run QLoRA config
```bash
# Fits Kaggle T4 x2 (16 GB x 2, fp16, 4-bit NF4)
python3 training/train_qlora.py \
  --preset t4-qwen7b \
  --train-data training/datasets/train.jsonl \
  --val-data training/datasets/val.jsonl \
  --output-dir training/out_qwen7b \
  --dry-run

# Gemma 4 open-weight preset (A100 / L4 >= 24-40 GB VRAM, bf16)
python3 training/train_qlora.py \
  --preset a100-gemma4 \
  --train-data training/datasets/train.jsonl \
  --val-data training/datasets/val.jsonl \
  --output-dir training/out_gemma4 \
  --dry-run
```
Drop `--dry-run` on a CUDA GPU machine (after `pip install torch transformers peft bitsandbytes datasets accelerate trl`). Add `--merge-and-save` to export merged safetensors ready for vLLM or `llama.cpp` GGUF conversion into **Ollama** (`ollama create omni-qwen -f Modelfile`).

### 3. Audit Stage-2 DPO/GRPO rewards
```bash
python3 training/train_dpo_grpo.py \
  --method dpo \
  --base-model Qwen/Qwen2.5-Coder-7B-Instruct \
  --base-license Apache-2.0 \
  --dry-run
```

### 4. Run offline evaluation harness
```bash
python3 training/eval_omni_harness.py --dry-run
```

## Disclaimers
- Kaggle AI `$10/day` / `$100/month` quota applies to **Kaggle Benchmarks**, not external LLM API keys.
- All CNSA 2.0 / FIPS references inside training shards represent **design alignment only**, never official FIPS 140-3 / CMVP certification.
