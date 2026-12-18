# OPO v4.0 & RedComm XG+ Software Roadmap and Changelog

## `v1.0.0` (Release — End-to-End Hardened)
- Added **`test_v10_e2e_integration.py`** verifying the full stack offline in one coherent flow: `opo chat` -> `functions_engine.py` -> `swarm_engine.py` -> `dev_loop.py` + `git_ops.py` -> `thinking_panel.py` + `hud_server.py` (SSE) -> `skynet_engine.py` -> `qkd_hybrid.py`, `bft_quorum.py`, `optical_kvcache.py`, `benchmarks_runner.py` -> `rsi_runner.py`.
- Added **`run_live_nim_bench.sh`** (POSIX `sh`, reads `$NVIDIA_API_KEY` from env — zero hardcoded keys) comparing `nvidia/nemotron-3.5-lightning-30b-a3b` vs. `nvidia/nemotron-3-ultra-550b-a55b`.
- All `v0.1.0`–`v0.9.0` baselines preserved intact.

## Next (`v1.1.0`)
- **`skynet_bridges.py`:** Modular live device & vision bridge drivers (Android/Termux `adb`+`termux-api`, Linux `xdotool`+`scrot`/`grim`, macOS `osascript`+`screencapture`, Windows PowerShell) with `probe_bridges()`, strict trust/confirmation gating, and dry-run fallback.

### v1.1.0 — Live Skynet Device & Vision Bridges
- Added `skynet_bridges.py` (4-platform modular drivers + `probe_bridges()` + trust/confirmation gating + dry-run fallback).
- Added `test_v11_skynet_bridges.py` (mocked subprocess tests, zero real GUI clicks).
