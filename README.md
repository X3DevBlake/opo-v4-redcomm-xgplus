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
