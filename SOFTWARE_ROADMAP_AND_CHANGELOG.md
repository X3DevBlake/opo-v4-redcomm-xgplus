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

### v1.2.0 — Antigravity-Style TUI Overhaul & P1 Frontier Parity
- Upgraded `ui_events.py` + `opo_cli.py` with rounded Antigravity-style TUI cards, ANSI palette aligned to `assets/thinking_hud.html`, word wrapping, and non-truncating narrow Termux statusline/footer.
- Added 9 Nov 2026 frontier & Termux `MODEL_PRESETS` in `omni_router.py`.
- Upgraded `mcp_client.py` with MCP `2026-07-28` `server/discover` + stateless `_meta` + legacy fallback.

### v1.3.4 — Antigravity CLI 1.5.32 Visual Parity & Interactive `/` Picker
- Added `slash_picker.py` + `test_v13_antigravity_parity.py`.
- Upgraded `ui_events.py`, `opo_cli.py`, and `install_termux.sh` to match Termux Antigravity CLI 1.5.32 aesthetic and sub-views (`/agents`, `/artifact`, `/usage`/`/quota`).

### v1.4.0 (2026-12-18) — OPO-CORE-01 Unified Service Daemon/SDK & Open-Dataset Provenance Gate
- Added `datasets_manifest.py` (`DatasetCatalog`, `classify_license()`, built-in `v0.1+v0.2` verified catalog + workspace `*Manifest*.json` auto-loader) enforcing OSI/CC-BY/Public-Domain direct ingestion, `metadata_link_only` tagging for IETF/3GPP standards, and rejection of BSL/proprietary/unlicensed items.
- Added `opo_core_service.py` (`OpoCoreSDK` + localhost `127.0.0.1` `OpoCoreService` HTTP/JSON daemon exposing `/health`, `/telemetry`, `/datasets`, `/benchmarks`).
- Upgraded `rag_index.py` with `ingest_verified_datasets()` and wired `opo datasets`, `opo core`, `/datasets`, `/core`, `search_datasets`, and `core_telemetry` into `opo_cli.py`, `tools_engine.py`, `functions_engine.py`, and `pyproject.toml`.
- Added `test_v14_core_and_datasets.py` covering license gate, RAG ingestion, live localhost HTTP daemon endpoints, tool/function schemas, and CLI commands.
- Preserved all `v0.1.0`–`v1.3.4` features (fluid teal/amber UFO cycle, neon `OPO` art, swaying saucer thinking icon, idle aurora shimmer wave, bare `opo` auto-chat, `SlashPicker`, Live Trace UI).

### Queued for v1.5.0
- Live `official_live` BFCL & SWE-bench runner integration in `benchmarks_runner.py` connected to `opo_core_service.py` `/benchmarks` telemetry + `rsi_runner.py` automated candidate diff promotion.

### Dec 27–28, 2026 Verified Sync (`OPO_SW_v2.29.0`–`v2.30.0`, `OPO_HW_v0.9.19`–`v0.9.21`, 5M Universe Stage 1)
- See root [`CHANGELOG.md`](CHANGELOG.md) and [`docs/DEC_27_28_2026_SYNC_REPORT.md`](docs/DEC_27_28_2026_SYNC_REPORT.md) for exact live-verified metrics (`955` cumulative SW PASS, `232` HW BOM lines, `DEF-HW-053`–`055`, `OPO_5M` `5,000,000 / 5,000,000` across `535` off-repo shards, and sanitized JSON snapshots under `docs/metadata_dec27_28/`).

