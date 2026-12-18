# `opo v0.4.0` Scoping & Spec: Native Function Calling + Frontier Benchmark Harness

**Scope Statement (Zero Hype):** Base reasoning weights come from routed frontier and open-weight models (NVIDIA NIM, OpenAI, Gemini, Anthropic, Ollama). `opo v0.4.0` targets **top-5 leaderboard parity** through harness quality—native structured function calling, strict schema validation, test-time compute (`/effort max` + `/boost`), dynamic swarm verification, and iterative edit-test-debug loops—not by training proprietary base weights from scratch.

**Portability & Guardrails:** Pure-Python stdlib-first across **Windows, Linux, macOS, and Termux ARM64**. Zero hardcoded API keys. All automated VM tests must pass offline without live API keys. Offline smoke scores are **always** labeled `offline_smoke` and never mixed with `official_live` benchmark runs.

## 1. Native Structured Function Calling (`functions_engine.py` + `tools_engine.py`)

- **Unified Schema Translator:** Single canonical Python JSON-Schema definition compiled into provider-native payloads:
  - OpenAI / NVIDIA NIM (`tools: [{"type": "function", "function": {...}}]`)
  - Gemini (`function_declarations: [...]`)
  - Anthropic (`tools: [{"name": ..., "input_schema": {...}}]`)
  - Ollama (`/api/chat` `tools` array)
- **Strict Argument Validator:** Pure-Python validator enforcing required keys, primitive/container types (`string`, `integer`, `number`, `boolean`, `array`, `object`), `enum`, and min/max bounds before execution.
- **Parallel Multi-Tool Dispatch:** Concurrent execution wrapper (`concurrent.futures.ThreadPoolExecutor` with safe cap) returning ordered `tool_call_id` results.
- **Automatic Retry & Error Recovery:** When a model emits malformed JSON or fails schema validation, feed a structured error back (up to `max_retries = 2`) for self-correction before falling back cleanly.
- **Permission Gating:** Side-effecting tools (`run_safe_command`, file writes, `Skynet` GUI actions, hooks) remain strictly gated behind `/permissions` trust and dry-run defaults.

## 2. Frontier Benchmark Runner & Leaderboard Tracker (`benchmarks_runner.py`)

Dual execution modes:
- `offline_smoke`: deterministic, zero-API-key fixture suite validating harness correctness, AST/schema checks, patch application, and hidden-test execution in CI/VM.
- `official_live`: env-configured live API adapter executing benchmark prompts against the active router backend, recording exact model ID, backend, latency (`p50`/`p99`), token/cost usage, and pass rate.

### Supported Benchmark Suites
1. **BFCL (Berkeley Function Calling Leaderboard):** AST/exact-call + execution-accuracy evaluator across single-turn, parallel, and multi-turn tool calls.
2. **Terminal-Bench:** Sandboxed CLI/shell task harness with isolated temp workspace and assertion checks.
3. **SWE-bench:** Repo patch generation, unified diff validation, and unit-test verification loop.
4. **LiveCodeBench:** Code generation executor with timeout-isolated hidden test runner.
5. **MMLU-Pro:** Multi-choice reasoning evaluator supporting `/effort max` and `/boost` self-consistency voting across multiple reasoning traces.

### Leaderboard Tracker JSON Schema (`benchmark_leaderboard.json`)
Each recorded run stores:
- `run_mode`: `"offline_smoke"` or `"official_live"` (strictly enforced)
- `suite`: `"bfcl" | "terminal_bench" | "swe_bench" | "livecodebench" | "mmlu_pro"`
- `backend` / `model` / `effort` / `boost`
- `pass_rate` / `passed` / `total`
- `latency_p50_ms` / `latency_p99_ms` / `tokens_total` / `estimated_cost_usd`
- `baseline_top5_ref` & `delta_vs_top5` (null when running `offline_smoke` without a matching live reference)

## 3. Top-5 Optimization Loop (`benchmarks_runner.py` ↔ `rsi_runner.py`)

1. Generate candidate prompt, `SKILL.md`, tool-schema, or routing heuristic in an isolated sandbox snapshot.
2. Run `benchmarks_runner.py` (baseline vs. candidate) on the targeted suite + regression pack.
3. Promote via `rsi_runner.py` **only if**:
   - candidate pass rate **strictly improves** over baseline, AND
   - **zero regressions** occur on previously passing tasks, AND
   - all unit tests and POSIX shell checks stay green.
4. Quarantine rejected candidates with exact failure diffs for inspection.

## 4. `v0.4.0` Module Milestones (Next 8x/day Runs)

1. Implement `functions_engine.py` + wire into `omni_router.py` and `tools_engine.py` (+ `test_functions_engine.py`).
2. Implement `benchmarks_runner.py` with offline smoke fixtures for all 5 suites (+ `test_benchmarks_runner.py`).
3. Connect `benchmarks_runner.py` → `rsi_runner.py` promotion gate and add `/bench [suite] [smoke|live]` & `/leaderboard` slash commands to `opo_cli.py`.
4. Advance Dynamic Swarm/Agent Creation (`/swarm`, `/agents`, `/teamwork`), persistence modes (`ephemeral`/`session`/`persistent` auto-restore), external manifest plugins, `Skynet` dry-run adapters, and `/live` + `/attach` multimodal encoding.
