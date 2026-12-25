# Contributing to OPO v4.0 & RedComm XG+

Thank you for your interest in contributing\! This guide is grounded in the current `main` branch (`PR #1` merged at `5b251dfc8d20c224353fe4638ecad04ff3ac5103`).

> **Pre-EVT / Pre-Compliance R\&D Disclaimer:** This repository contains pre-EVT / pre-compliance research, simulation, CLI harness, and documentation artifacts. References to CNSA 2.0, FIPS, ISO 26262, FMVSS, and BioSim Wave 13 indicate **internal design alignment only** — they are **not** official FIPS 140-3, CMVP, NIAP, FDA, IEC 60601, or regulatory type-approval certifications. Please preserve honest framing in code, docs, and pull requests.

## 1\. Repository Layout

- **Core Python CLI & engines (`v1.4.0`, zero external dependencies, Python `>=3.10`):** Root modules declared in `pyproject.toml`, including `opo_cli.py`, `omni_router.py`, `hud_server.py`, `mcp_client.py`, `dev_loop.py`, `git_ops.py`, `bft_quorum.py`, `optical_kvcache.py`, `qkd_hybrid.py`, `redcomm_xgplus_failover.py`, `datasets_manifest.py`, `opo_core_service.py`, `skynet_engine.py`, `skynet_bridges.py`, `swarm_engine.py`, `rag_index.py`, `ui_events.py`, and `slash_picker.py`.  
- **Unit test suite:** Root `test_*.py` modules discovered via Python's built-in `unittest`.  
- **Web portals:** `web/opo-website/` (portal, manifests, assets) and `web/omni-agent/` (agent UI, `knowledge_corpus.json`, `opo_local_bridge.py`).  
- **Docs & catalogs:** `docs/` (`DRIVE_FOLDERS_MASTER.md`, `NEW_OPO_CAD_CATALOG.md`, `VIDEO_SHOWCASES.md`, `TEXTBOOKS_CATALOG.md`, `EV01_MATCHED_SUITE.md`, `FULL_DRIVE_INDEX.md`, `SCREENSHOTS.md`, `drive_snapshots/`).  
- **Scripts & assets:** `scripts/` (`deploy_server.js`, `sync_opo_drive.py`, `package.json`), `assets/`, and `media/screenshots/`.  
- **Installers & container:** `install_linux_mac.sh`, `install_termux.sh`, `install_windows.ps1`, `opo.cmd`, `run_live_nim_bench.sh`, and `Dockerfile` (`python:3.12-slim`).

## 2\. Local Setup

Requires **Python 3.10 or newer** (no third-party Python packages are required by `pyproject.toml`).

```sh
git clone https://github.com/X3DevBlake/opo-v4-redcomm-xgplus.git
cd opo-v4-redcomm-xgplus

# Optional: editable CLI install
python3 -m pip install --no-build-isolation -e .

# Verify CLI entrypoint
python3 opo_cli.py status
```

Platform installers are also available for Linux/macOS (`install_linux_mac.sh`), Android Termux (`install_termux.sh`), and Windows (`install_windows.ps1`).

## 3\. Running Tests & Checks

Before opening a pull request, run the offline verification suite:

```sh
# Shell syntax checks
sh -n install_termux.sh
sh -n install_linux_mac.sh
sh -n run_live_nim_bench.sh

# Full offline unit test discovery
python3 -m unittest discover -v -p "test_*.py"
```

Optional Docker verification (matches the root `Dockerfile`):

```sh
docker build -t opo-v4-local .
```

## 4\. Branch & Pull Request Conventions

1. **Fork and branch from `main`:** Create a focused branch such as `fix/<short-name>`, `feat/<short-name>`, or `docs/<short-name>`.  
2. **Keep PRs small and single-purpose:** Avoid mixing unrelated code changes, regenerated manifests, and large media updates in one PR.  
3. **Explain verification clearly:** List the exact commands you ran (and on which OS/Python version), plus whether any live API/hardware step was skipped.  
4. **Respect license/provenance gates:** If adding datasets or references to `datasets_manifest.py`, include verifiable open licenses (`MIT`, `Apache-2.0`, `CC-BY-4.0`, `CC0`, `BSD`, `Public Domain`) or mark non-OSI standards as `metadata_link_only`.

## 5\. Heavy-Media & Large Binary Policy

To keep git clones fast and sustainable:

- **Do not commit large new binaries** (e.g., raw textbook PDFs, multi-hundred-MB videos, or high-resolution `.glb`/CAD dumps) directly into normal git history.  
- Use **Git LFS**, **GitHub Releases**, or **external persistent links** (e.g., catalog manifests referencing hosted assets, as done for the 217 textbook PDFs in `docs/TEXTBOOKS_CATALOG.md` and `web/opo-website/textbooks_manifest.json`).  
- Keep small screenshots, SVGs, and lightweight web assets reasonable in size and compressed where appropriate.

## 6\. Security & API-Key Hygiene

- **Never commit** API keys, Bearer tokens, OAuth secrets, `.env` files, private keys, or personal credentials. (`.env*` is listed in `.gitignore`, but always inspect `git diff --cached` before committing.)  
- Read live provider keys strictly from environment variables (e.g., `NVIDIA_API_KEY` in `run_live_nim_bench.sh`).  
- Keep local telemetry/bridge services (`opo_core_service.py`, `opo_local_bridge.py`) bound to loopback (`127.0.0.1`) by default and preserve trust/dry-run gates in `skynet_bridges.py` and `mcp_client.py`.  
- For security vulnerabilities or sensitive disclosures, **do not open a public issue** — email **@X3DevBlake** *(via GitHub Security Advisories — replace with email once confirmed)* directly.

## 7\. Code of Conduct

Participation is governed by `CODE_OF_CONDUCT.md`. By contributing, you agree to uphold its standards.