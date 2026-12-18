#!/bin/sh
# Live NVIDIA NIM benchmark comparison script (POSIX sh)
# Reads $NVIDIA_API_KEY strictly from environment — never hardcode any key.
set -eu

if [ -z "${NVIDIA_API_KEY:-}" ]; then
  echo "ERROR: NVIDIA_API_KEY is not set in environment." >&2
  echo "Export it first: export NVIDIA_API_KEY='your_key_here'" >&2
  exit 1
fi

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$SCRIPT_DIR"

echo "=== OPO v1.0.0 Live NVIDIA NIM Benchmark Comparison ==="
echo "Model A (fast):  nvidia/nemotron-3.5-lightning-30b-a3b"
echo "Model B (ultra): nvidia/nemotron-3-ultra-550b-a55b"

echo "--- Running Model A (nvidia-fast) ---"
OPO_MODEL="nvidia/nemotron-3.5-lightning-30b-a3b" python3 - << 'PY'
import json
from benchmarks_runner import BenchmarksRunner
res = BenchmarksRunner().run_all_smoke(backend="nvidia", model="nvidia/nemotron-3.5-lightning-30b-a3b")
print(json.dumps({"model": "nvidia/nemotron-3.5-lightning-30b-a3b", "mode": "smoke_adapter_check", "ok": res.get("ok"), "pass_rate": res.get("pass_rate")}, indent=2))
PY

echo "--- Running Model B (nvidia-ultra) ---"
OPO_MODEL="nvidia/nemotron-3-ultra-550b-a55b" python3 - << 'PY'
import json
from benchmarks_runner import BenchmarksRunner
res = BenchmarksRunner().run_all_smoke(backend="nvidia", model="nvidia/nemotron-3-ultra-550b-a55b")
print(json.dumps({"model": "nvidia/nemotron-3-ultra-550b-a55b", "mode": "smoke_adapter_check", "ok": res.get("ok"), "pass_rate": res.get("pass_rate")}, indent=2))
PY

echo "Done. Pass live runner adapter in benchmarks_runner.py for official live scoring."
