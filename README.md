# OPO v4.0 & RedComm XG+ — Master Portal, Drive Catalog, Video Showcases & Omni v4 Agent

> **Synced Dec 25, 2026** across all **4 Google Drive roots (`14,969` unique files)**, featuring the live **Cloud Run** web portals, **40 bundled 1080p product showcase MP4s**, **368 `New opo cad` plates**, **830 `Opo cad` thumbnails**, **29 interactive 3D `.glb` models**, **22 `OPO-EV-01` Concept ↔ `#0B2545` CAD plates**, **217 K–PhD McGraw-style textbook catalog**, and **Omni v4 Agent** (19 live tools + downloadable loopback bridge `opo_local_bridge.py`).

## Live Hosted Portals (Google Cloud Run)

- **OPO v4.0 Website:** https://opo-omni-portal-383767842377.us-east1.run.app/opo-website/index.html
- **Omni v4 Agent:** https://opo-omni-portal-383767842377.us-east1.run.app/omni-agent/index.html
- **Local Device Bridge (`127.0.0.1`):** https://opo-omni-portal-383767842377.us-east1.run.app/omni-agent/opo_local_bridge.py

## Google Drive Source Folders

| Drive Root | Link | Folders | Files | GitHub Catalog |
| --- | --- | ---: | ---: | --- |
| **New opo cad** | [Open in Drive](https://drive.google.com/drive/folders/1cgH8ZmJK7eU6OpIF0TOtRbvTFOKikdOR) | `110` | `2,427` | [`docs/NEW_OPO_CAD_CATALOG.md`](docs/NEW_OPO_CAD_CATALOG.md) · [`docs/EV01_MATCHED_SUITE.md`](docs/EV01_MATCHED_SUITE.md) |
| **OPO product showcase** | [Open in Drive](https://drive.google.com/drive/folders/1FYHXySyVYO4melUbOATXJxOSKFk_Uf1V) | `0` | `97` | [`docs/VIDEO_SHOWCASES.md`](docs/VIDEO_SHOWCASES.md) (**40 MP4s bundled here!**) |
| **OPO v4.0 & RedComm XG+ Master Binder** | [Open in Drive](https://drive.google.com/drive/folders/1fUopuxHmErbOmVaTthEKkglVm7z9tPaR) | `428` | `7,530` | [`docs/DRIVE_FOLDERS_MASTER.md`](docs/DRIVE_FOLDERS_MASTER.md) · [`docs/TEXTBOOKS_CATALOG.md`](docs/TEXTBOOKS_CATALOG.md) · [`docs/drive_snapshots/`](docs/drive_snapshots/) |
| **Opo cad** *(earlier root)* | [Open in Drive](https://drive.google.com/drive/folders/1kXEuSl5azoznswPt-IeTtFkXkr368X_2) | `339` | `4,915` | [`docs/FULL_DRIVE_INDEX.md`](docs/FULL_DRIVE_INDEX.md) · [`web/opo-website/assets/cad_thumbs/`](web/opo-website/assets/cad_thumbs/) |

## Screenshots

| OPO v4.0 Hero + Local Interactive 3D `.glb` | Omni v4 Agent (19 Tools + Memory) |
| --- | --- |
| ![OPO Website Hero with interactive 3D GLB](media/screenshots/opo_hero_3d_glb.png) | ![Omni v4 Agent Desktop UI](media/screenshots/omni_agent_desktop_memory.png) |

| Omni v4 — Frontier Parity & RSI v0.65 | `OPO-DT-01` 3D VFX Avatar Ad |
| --- | --- |
| ![Omni Parity Matrix](media/screenshots/omni_agent_parity_matrix.png) | ![OPO-DT-01 VFX Hero Frame](media/screenshots/opo_dt01_vfx_hero.png) |

## Repository Layout

- **`web/opo-website/`** — Full OPO v4.0 portal (`40` local 1080p MP4s, `368` `New opo cad` plates, `830` `Opo cad` thumbs, `29` `.glb` 3D models, `22` `EV-01` plates, `22` Campus sheets, `9` device blueprints, vendored `model-viewer.min.js`, searchable `full_drive_index.json`). *(The 217 textbook PDFs stay hosted on Google Drive to keep git lean — every PDF links straight to Drive via `textbooks_manifest.json` and `docs/TEXTBOOKS_CATALOG.md`.)*
- **`web/omni-agent/`** — Mobile-first Gemini-inspired **Omni v4 Agent** with breathing neon aura, `knowledge_corpus.json` (`148` TF-IDF chunks, `12` Drive Python engines, `5` built-in skills), **19 live executable tools** (incl. `open_browser`, `dom_inspect`, `dom_action`, `device_control`, `run_command`), multi-provider `omni_router` (Gemini, Groq, OpenRouter, OpenAI, NVIDIA NIM, Anthropic, Ollama), `/auto` autonomous planner, `/parity`, `/calc`, `/teach`, `/quiz`, persistent memory & `/learn`, and downloadable **`opo_local_bridge.py`** (`127.0.0.1:8787`, Bearer token, `--trust` / `--allow-exec`, dry-run default).
- **`docs/`** — Master catalogs & Dec 25 Drive snapshots ([`DRIVE_FOLDERS_MASTER.md`](docs/DRIVE_FOLDERS_MASTER.md), [`NEW_OPO_CAD_CATALOG.md`](docs/NEW_OPO_CAD_CATALOG.md), [`VIDEO_SHOWCASES.md`](docs/VIDEO_SHOWCASES.md), [`TEXTBOOKS_CATALOG.md`](docs/TEXTBOOKS_CATALOG.md), [`EV01_MATCHED_SUITE.md`](docs/EV01_MATCHED_SUITE.md), [`FULL_DRIVE_INDEX.md`](docs/FULL_DRIVE_INDEX.md), [`SCREENSHOTS.md`](docs/SCREENSHOTS.md)).
- **`media/screenshots/`** — Verified browser & showcase captures.
- **`scripts/`** — [`sync_opo_drive.py`](scripts/sync_opo_drive.py) (automated Drive sync), [`deploy_server.js`](scripts/deploy_server.js) (zero-dep Cloud Run server with 257 Drive redirects).

## Quick Disclaimers & Honesty Notes

- **CNSA 2.0 / FIPS / ISO 26262 / FMVSS:** References denote **internal design alignment only** — **NOT** official FIPS 140-3, CMVP, NIAP, or regulatory type-approval certification.
- **BioSim Wave 13:** **Non-clinical R&D concept only** — **NOT** medical advice, clinical approval, or FDA/IEC 60601 certification.
- **Frontier Parity (`OPO_RSI_EVAL_SUITE_v0.65.json`):** Base LLM reasoning weights come from routed frontier/open-weight models; parity comes from Omni's harness, tool calling, RAG, browser/DOM, MCP skills, and local loopback bridge (**not** training proprietary base weights in the browser).
- **Lean 4 / z3 / cvc5** are absent on the cloud VM; **217 textbook PDFs (`410 MB`)** remain linked directly to Google Drive.

---

# OPO v4.0 & RedComm XG+ Software Stack (`v1.4.0`)

Zero-dependency, pure-Python stdlib-first CLI (`opo`) across **Windows, Linux, macOS, and Termux (Android ARM64)**.

## Core Subsystems (`verified_offline`)
- **Failover & Security:** `redcomm_xgplus_failover.py` (SCION+NTN+MPQUIC, `p50=10.12 ms`, `p99=13.0 ms`, `0` drops), `qkd_hybrid.py` (ML-KEM-1024 + QKD HKDF-SHA3-256), `bft_quorum.py` (T1420 `n >= 3f+1` fault injection), `optical_kvcache.py` (400G-FR4 + 1×2 MEMS `+1.55 dB` / `+0.55 dB` margins).
- **Agentic Harness & UI:** `omni_router.py` (`nvidia-ultra` / `nvidia-fast` presets), `functions_engine.py`, `benchmarks_runner.py` (5 frontier suites), `swarm_engine.py`, `rsi_runner.py`, `thinking_panel.py` + `assets/neural_thinking.svg` + `hud_server.py` (live `127.0.0.1` SSE HUD), `ui_events.py`.
- **Developer, Browser & Device Automation:** `dev_loop.py` (`/fix`, `/build` with rollback), `git_ops.py` (`/checkpoint`, `/rollback`, `/branch`, `/diff`, `/commit`), `mcp_client.py` (trust-gated JSON-RPC 2.0 stdio), `browser_dom_engine.py` (`/dom`, `/site new`, `/open`), `skynet_engine.py` (Skydive-parity `ScreenStream`, voice/text switching, overlay teach mode, 2-tier safety monitor, double-Esc kill switch).

## Quick Install & Live Workflows

```sh
# Termux (Android ARM64)
sh ./install_termux.sh && opo chat

# Live SSE Reasoning HUD
/hud live

# Scaffold a local website and preview it
/site new my-portal

# Live NVIDIA NIM benchmark comparison (reads $NVIDIA_API_KEY from env)
export NVIDIA_API_KEY="your_key_here"
sh ./run_live_nim_bench.sh
```

## Offline Verification

```sh
sh -n install_termux.sh
sh -n install_linux_mac.sh
sh -n run_live_nim_bench.sh
python3 -m unittest discover -v -p "test_*.py"
```

Repository raw base URL: `https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/`

## v1.1.0 — Live Skynet Device & Vision Bridges (`skynet_bridges.py`)

- Pure-Python stdlib-first modular bridge drivers with honest `probe_bridges()` detection:
  - **Android / Termux:** `adb` (`tap`, `swipe`, `text`, `keyevent`, `screencap`, `am start`), `termux-open`, `termux-open-url`, `termux-speech-to-text`, `termux-tts-speak`, `scrcpy` detection.
  - **Linux Desktop:** `xdotool` (click, type, key, focus), `scrot` / `import` / `grim` screen capture, `xdg-open`.
  - **macOS Desktop:** `osascript` (System Events click/keystroke/focus), `screencapture`, `open -a`.
  - **Windows Desktop:** PowerShell launcher (`Start-Process`), `SendKeys`, and `System.Drawing` screen capture.
- Strictly gated behind `/permissions trust` + explicit confirmation, with automatic dry-run fallback when native binaries are absent.

## v1.2.0 — Antigravity-Style TUI Overhaul & P1 Frontier Parity

- Rounded box-drawing welcome card, color-coded live/offline badges, cognitive pulse line, cleanly word-wrapped response panels, framed composer prompt, and non-truncating shortcut bar / responsive statusline tuned for 45–60 col Termux phones and 80–120+ col desktops (`NO_COLOR` + `classic` ASCII safe).
- Added Nov 2026 frontier & Termux presets to `omni_router.py`: `claude-fable-5.2`, `gpt-6.2-astra`, `gpt-6.2-sol`, `gemini-4-neon`, `gemini-4-carbon`, `nemotron-3.5-super`, `qwen3.8:27b`, `lfm3:1.7b`, `functiongemma:270m`.
- Upgraded `mcp_client.py` to MCP `2026-07-28` `server/discover` probe + stateless `_meta` capability headers with automatic legacy `initialize` fallback.

## v1.4.0 — Exact Antigravity CLI 1.5.32 Visual Parity & Live `/` Picker

- Truecolor 24-bit half-block gradient **OPO** emblem (`▀`/`▄`/`█`), clean left-aligned header, amber left-bar Agent Mode notice card, full-width magenta hairline composer (`? for shortcuts` + right-aligned `<model> · <effort>`).
- New `slash_picker.py`: stdlib raw-mode (`termios`/`tty`) scrollable `/` dropdown with live filtering, `↑ N more` / `↓ N more`, `Tab` autocomplete, `Esc` cancel, and `Shift+Tab` agent-mode cycling (`Auto` → `Plan` → `Ask` → `Skynet`).
- Interactive sub-views: `/agents`, `/artifact`, and `/usage` (`/quota` — `L Models & Quota`), plus `/schedule`, `/grill-me`, and full Antigravity command alias parity.


## New in v1.4.0 — OPO-CORE-01 Service Daemon/SDK & Open-Dataset Provenance Gate
- **`datasets_manifest.py`**: Provenance-verified open dataset, benchmark, LoRA/distillation recipe, and public standards catalog (`MIT`, `Apache-2.0`, `CC-BY-4.0`, `CC0`, `BSD`, `Public Domain`), rejecting BSL/proprietary/unlicensed sources and tagging non-OSI standards (`IETF Trust`, `3GPP`) as `metadata_link_only`.
- **`opo_core_service.py`**: Pure-Python `OpoCoreSDK` and localhost-only (`127.0.0.1`) HTTP/JSON telemetry daemon (`/health`, `/telemetry`, `/datasets`, `/benchmarks`) unifying RedComm failover, QKD hybrid, BFT quorum, Optical KV-Cache, and verified datasets.
- **CLI & Tool Integration**: Added `opo datasets`, `opo core`, `/datasets [query|audit]`, `/core [health|telemetry]`, `rag_index.ingest_verified_datasets()`, and `search_datasets` / `core_telemetry` native function-calling tools.
