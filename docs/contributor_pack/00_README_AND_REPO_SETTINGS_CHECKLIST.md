# OPO v4.0 & RedComm XG+ — GitHub Contributor-Onboarding Pack (Draft)

> **Status:** Draft for owner review only. **Nothing** in this pack has been pushed, committed, opened as an issue, or changed on GitHub. **Target Repository:** `https://github.com/X3DevBlake/opo-v4-redcomm-xgplus` (`main`, PR \#1 merged at `5b251dfc8d20c224353fe4638ecad04ff3ac5103`) **Date:** 2026-12-25 **Pre-Compliance / Pre-EVT Notice:** All OPO v4.0, RedComm XG+, CNSA 2.0, FIPS, ISO 26262, FMVSS, and BioSim Wave 13 materials in this repository denote **pre-EVT / pre-compliance R\&D concepts and internal design alignment only**. They are **NOT** official FIPS 140-3, CMVP, NIAP, FDA, IEC 60601, or regulatory type-approval certifications.

## 1\. Files Included in This Pack

| File in Drive | Target Path in GitHub Repo | Action Required Before Pushing |
| :---- | :---- | :---- |
| `LICENSE_OPTION_A_APACHE_2_0_PLUS_CC_BY_4_0.md` | `LICENSE` (+ `LICENSE-DOCS` or `docs/LICENSE-DOCS`) | **Choose Option A OR Option B** (do not commit both as competing root `LICENSE` files). |
| `LICENSE_OPTION_B_MIT.md` | `LICENSE` | Alternative if you prefer a shorter permissive code license. |
| `CONTRIBUTING.md` | `CONTRIBUTING.md` | Review branch rules, contact email, and heavy-media threshold. |
| `CODE_OF_CONDUCT.md` | `CODE_OF_CONDUCT.md` | Confirm `[maintainer email — confirm before publishing]` as enforcement contact. |
| `github_ISSUE_TEMPLATE_bug_report.md` | `.github/ISSUE_TEMPLATE/bug_report.md` | Rename/move into `.github/ISSUE_TEMPLATE/bug_report.md`. |
| `github_ISSUE_TEMPLATE_feature_request.md` | `.github/ISSUE_TEMPLATE/feature_request.md` | Rename/move into `.github/ISSUE_TEMPLATE/feature_request.md`. |
| `github_PULL_REQUEST_TEMPLATE.md` | `.github/PULL_REQUEST_TEMPLATE.md` | Rename/move into `.github/PULL_REQUEST_TEMPLATE.md`. |

> **Legal Disclaimer:** License drafts in this folder are general templates for open-source planning only and do **not** constitute individualized legal advice. Consult a qualified attorney before finalizing IP licensing, patent grants, or commercial terms.

## 2\. Recommended GitHub Repository Settings

- **One-line Repository Description (Settings → General / About):** `Pre-EVT R&D portal, zero-dependency Python CLI (v1.4.0), and Omni v4 agentic harness for OPO v4.0 & RedComm XG+`  
- **Docs Link Fix (Community Profile / About Website):** Change the documentation URL from: `https://github.com/X3DevBlake/opo-v4-redcomm-xgplus/tree/master/docs` to: `https://github.com/X3DevBlake/opo-v4-redcomm-xgplus/tree/main/docs` *(The default branch is `main`, not `master`.)*  
- **GitHub Discussions Enablement Checklist:**  
  1. Open **Settings → General → Features → Discussions** and check the box to enable Discussions.  
  2. Create or verify 4 starter categories: **Announcements** (maintainer-only), **Q\&A** (help & setup), **Ideas** (RFCs & roadmap), and **Show and tell** (community tests, Termux screenshots, benchmarks).  
  3. Pin one welcome discussion linking to `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, and the pre-EVT / pre-compliance R\&D disclaimer.  
  4. Leave **Issues** enabled (`has_issues: true`) for reproducible bugs and scoped tasks, and **Allow forking** enabled (`allow_forking: true`).

## 3\. Five Bounded Starter Issues (Drafts — Not Created on GitHub)

### Issue 1: Fix `docs` branch link in repository profile & audit `README.md` relative links

- **Labels:** `good first issue`, `documentation`  
- **Scope:** Verify all relative links inside `README.md` and `docs/*.md` resolve correctly against the `main` branch (and update the repo About/docs URL from `tree/master/docs` to `tree/main/docs` — maintainer setting).  
- **Acceptance Criteria:**  
  - All broken or `master`\-branch links in `README.md` and `docs/` are listed or updated to `main`.  
  - No edits to binary assets, manifests, or Python modules.  
  - Link-check report or concise summary included in the PR description.

### Issue 2: Add a GitHub Actions CI workflow running offline unit tests & shell syntax checks

- **Labels:** `help wanted`, `enhancement`  
- **Scope:** Add `.github/workflows/ci.yml` that runs on `push` and `pull_request` to `main` using Python 3.10–3.12 (matching `pyproject.toml` `requires-python = ">=3.10"` and `Dockerfile` `python:3.12-slim`).  
- **Acceptance Criteria:**  
  - Runs `sh -n install_termux.sh`, `sh -n install_linux_mac.sh`, and `sh -n run_live_nim_bench.sh`.  
  - Runs `python3 -m unittest discover -v -p "test_*.py"`.  
  - Requires zero external secrets/API keys and zero third-party pip packages.

### Issue 3: Audit `.gitignore` & add a pre-commit check example for API keys and large binaries

- **Labels:** `good first issue`, `documentation`  
- **Scope:** Current `.gitignore` covers `__pycache__/`, `*.pyc`, `.env*`, `.DS_Store`, and `node_modules/`. Propose clean additions for common local artifacts (e.g., `*.egg-info/`, `.venv/`, `dist/`, `build/`, temp logs) and document a lightweight local check to prevent accidental API key commits or \>10 MB binary blobs.  
- **Acceptance Criteria:**  
  - Updates `.gitignore` without ignoring tracked source files or manifests.  
  - Includes a short verification note in the PR confirming `git status` remains clean on a fresh clone.  
  - Does not commit any secret values or modify runtime code.

### Issue 4: Verify `datasets_manifest.py` provenance tags & add a CLI doc example

- **Labels:** `good first issue`, `documentation`  
- **Scope:** Run `python3 opo_cli.py datasets` (or `opo datasets audit` after editable install) locally and document the exact sample output and expected license-gate behavior (`MIT`, `Apache-2.0`, `CC-BY-4.0`, `CC0`, `BSD`, `Public Domain`, and `metadata_link_only` standards) in `docs/`.  
- **Acceptance Criteria:**  
  - Adds a concise usage note documenting offline invocation and exit codes.  
  - Confirms existing `test_v14_core_and_datasets.py` passes with zero regressions.  
  - Does not alter dataset provenance rules to permit proprietary/BSL sources.

### Issue 5: Check `Dockerfile` build & document local `opo_core_service.py` smoke test

- **Labels:** `help wanted`, `documentation`  
- **Scope:** Build the existing root `Dockerfile` (`python:3.12-slim`), confirm `RUN python3 -m unittest discover -v -p "test_*.py"` passes inside the container, and add a short smoke-test walkthrough for the localhost-only (`127.0.0.1`) `opo_core_service.py` `/health` endpoint.  
- **Acceptance Criteria:**  
  - Documents exact `docker build` and `docker run` commands tested locally.  
  - Confirms the service binds strictly to `127.0.0.1` (not `0.0.0.0`) in documentation examples.  
  - Notes any platform-specific caveats (e.g., Linux vs. Termux/macOS/Windows) without claiming official certification.