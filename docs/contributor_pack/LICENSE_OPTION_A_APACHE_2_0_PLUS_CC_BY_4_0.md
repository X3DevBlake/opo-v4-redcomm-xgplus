# LICENSE Option A (Recommended): Dual License — Apache-2.0 (Code) \+ CC BY 4.0 (Docs & Media)

> **DRAFT — OWNER DECISION REQUIRED BEFORE PUSHING.** Choose **either** Option A (this file: Apache-2.0 \+ CC BY 4.0) **or** Option B (`LICENSE_OPTION_B_MIT.md`). Do not push both as competing root `LICENSE` files. **Legal Disclaimer:** This summary and template are general open-source drafting materials, **not** individualized legal advice. Consult a qualified attorney before finalizing licensing, patent grants, trademark rights, or commercial terms.

## Why Option A Is Recommended for OPO v4.0 & RedComm XG+

- **Code (`*.py`, `*.js`, `*.sh`, `*.ps1`, `*.cmd`, `Dockerfile`, `pyproject.toml`, `web/` source):** **Apache-2.0** provides permissive reuse while adding explicit **patent grant** and **patent retaliation** clauses, plus clear notice/attribution requirements—a strong fit for systems/networking/agentic R\&D code.  
- **Documentation, Catalogs & Media (`docs/`, `README.md`, `*.md`, `media/`, `assets/` SVGs/plates):** **CC BY 4.0** is specifically designed for written research documentation, catalogs, diagrams, and showcase media rather than software source code.  
- **External Drive-Hosted Files & Referenced Standards:** 217 textbook PDFs and Drive-linked items retain their own stated terms or source licenses; `datasets_manifest.py` explicitly tags non-OSI standards (`IETF Trust`, `3GPP`) as `metadata_link_only`.

## Recommended Notice Header to Place in Root `LICENSE`

Copyright 2026 X3DevBlake / OPO v4.0 & RedComm XG+ Contributors

Unless explicitly stated otherwise in a file or subdirectory:

1. All **software source code** in this repository is licensed under the **Apache License, Version 2.0** (`SPDX-License-Identifier: Apache-2.0`).  
2. All **original documentation, catalogs, diagrams, and media** in `docs/`, `media/`, and `assets/` are licensed under the **Creative Commons Attribution 4.0 International License** (`SPDX-License-Identifier: CC-BY-4.0`).  
3. Third-party or externally linked works (including Google Drive-hosted textbook PDFs and `metadata_link_only` public standards referenced by `datasets_manifest.py`) remain governed by their respective original licenses and terms.

---

### Full Canonical Texts to Attach Before Pushing

1. Download the verbatim **Apache License 2.0** text from `https://www.apache.org/licenses/LICENSE-2.0.txt` and place it in the root `LICENSE` file (replacing placeholder header notes).  
2. Download or link the verbatim **Creative Commons Attribution 4.0 International** legal code from `https://creativecommons.org/licenses/by/4.0/legalcode.txt` and place it at `LICENSE-DOCS` (referenced from `LICENSE` and `README.md`).