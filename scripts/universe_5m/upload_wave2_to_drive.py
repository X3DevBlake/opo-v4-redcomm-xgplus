#!/usr/bin/env python3
"""Upgrades the existing single Google Drive folder (`$OPO_UNIVERSE_DRIVE_FOLDER_ID`)
in place to `OPO_5M_Unified_Universe_HD_CodeCAD_v2` by adding Wave 2 HD folders — ZERO
wasted re-upload of the 8 GB Wave 1 packs already on Drive!
"""
from __future__ import annotations

import gzip
import json
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
IDS_PATH = REPO / "media" / "universe_2p5m_drive_ids.json"
OUT5 = REPO / "media" / "universe_5m"
ART = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/bfb606f4-72d3-40e9-af0b-b4e3c56cc6ff")


def ensure_subfolder(name: str, parent: str) -> str:
    r = subprocess.run(["gdrive", "readonly", "ls", parent, "--json"], capture_output=True, text=True, check=True)
    for it in json.loads(r.stdout):
        if it["name"] == name:
            return it["id"]
    m = subprocess.run(["gdrive", "mutate", "mkdir", name, "--parent", parent], capture_output=True, text=True, check=True)
    print("Created subfolder:", name, m.stdout.strip(), flush=True)
    r2 = subprocess.run(["gdrive", "readonly", "ls", parent, "--json"], capture_output=True, text=True, check=True)
    for it in json.loads(r2.stdout):
        if it["name"] == name:
            return it["id"]
    raise RuntimeError(f"Could not find created folder {name}")


def existing_names(fid: str) -> set[str]:
    r = subprocess.run(["gdrive", "readonly", "ls", fid, "--json"], capture_output=True, text=True, check=True)
    return {x["name"] for x in json.loads(r.stdout)}


def upload_one(path: Path, parent: str, seen: set[str], retries: int = 6):
    if path.name in seen:
        print(f"  [skip] {path.name}", flush=True)
        return
    delay = 4.0
    for att in range(1, retries + 1):
        r = subprocess.run(["gdrive", "mutate", "upload", str(path), "--parent", parent], capture_output=True, text=True)
        if r.returncode == 0:
            seen.add(path.name)
            print(f"  [ok]   {path.name} ({path.stat().st_size/(1024*1024):.2f} MB) -> {r.stdout.strip()}", flush=True)
            return
        print(f"  [retry {att}/{retries}] {path.name}: {(r.stderr or r.stdout).strip()[:160]}", flush=True)
        time.sleep(delay)
        delay = min(60.0, delay * 2.0)
    raise RuntimeError(f"Upload failed: {path}")


def main():
    ids = json.loads(IDS_PATH.read_text())
    root = ids["root_id"]
    # Rename root folder cleanly to reflect 5M Unified HD milestone (keeps exact same ID/URL!)
    subprocess.run(["gdrive", "mutate", "rename", root, "OPO_5M_Unified_Universe_HD_CodeCAD_v2"], check=True)
    print(f"[DRIVE_5M] Renamed root {root} -> OPO_5M_Unified_Universe_HD_CodeCAD_v2", flush=True)

    f_packs = ensure_subfolder("05_Wave2_HD_Blueprint_Packs_X01_X32", root)
    f_renders = ensure_subfolder("06_Wave2_HD_Master_Renders", root)
    f_db = ensure_subfolder("07_Unified_5M_Database_and_Explorer", root)

    stage = OUT5 / "_drive_stage"
    stage.mkdir(parents=True, exist_ok=True)

    # Zip Wave 2 HD masters, Wave 2 _archetypes, and complete scripts (cad_studio + universe_2p5m + universe_5m)
    m_zip = stage / "OPO_Wave2_HD_Masters_X00_to_X32.zip"
    with zipfile.ZipFile(m_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for p in (OUT5 / "masters").glob("*.jpg"):
            zf.write(p, f"masters/{p.name}")

    a_zip = stage / "_archetypes_wave2_hd.zip"
    with zipfile.ZipFile(a_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for p in (OUT5 / "_archetypes").iterdir():
            if p.name.startswith(("C01_X", "ul_X")):
                zf.write(p, f"_archetypes/{p.name}")

    s_zip = stage / "scripts_opo_5m_unified_hd.zip"
    with zipfile.ZipFile(s_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for folder in ("cad_studio", "universe_2p5m", "universe_5m"):
            base = REPO / "scripts" / folder
            for p in base.rglob("*"):
                if p.is_file() and "__pycache__" not in p.parts:
                    zf.write(p, str(p.relative_to(REPO)))

    db_gz = stage / "sectors_5m.db.gz"
    if not db_gz.exists() or db_gz.stat().st_mtime < (OUT5 / "sectors_5m.db").stat().st_mtime:
        print("[DRIVE_5M] Compressing sectors_5m.db -> sectors_5m.db.gz...", flush=True)
        with open(OUT5 / "sectors_5m.db", "rb") as src, gzip.open(db_gz, "wb", compresslevel=3) as dst:
            shutil.copyfileobj(src, dst)

    readme = stage / "README_5M_UNIFIED_HD.md"
    readme.write_text(
        """# OPO 5,000,000 Unified Universe HD & Code-CAD Archive

**Grand Total: 5,000,000 real-code sectors across 89 unique 3D families** (zero GPU, zero `image_gen`).

## Exact Merge Breakdown
- `DRIVE_CATALOG_V01`: **50,000** real Drive product rows (`SEC-00001`–`SEC-50000`, `Vol01–Vol10`)
- `QUEUED_SLOT_100K`: **50,000** existing 100K slots (`SEC-50001`–`SEC-100000`, `S01`–`S25`)
- `PROCEDURAL_UNIVERSE_V2`: **2,400,000** Wave 1 world/infra/nature/material/FX sectors (`W01`–`W32`, `1600×1000`)
- `PROCEDURAL_UNIVERSE_V3_HD`: **2,500,000** Wave 2 high-detail sectors (`X01`–`X32`, `1920×1200` HD w/ ISO/ASTM standards, surface finish Ra, temp range, ratings, mass estimate, LOD tris, and DNA hash)

## Drive Folder Structure (Everything Inside 1 Folder)
- `00_Explorer_and_Docs/` — Wave 1 explorers & manifests
- `01_Master_Renders_C01_BP01/` — Wave 1 + S01–S25 renders + `W00` Living World Diorama
- `02_Database_and_Index/` — `sectors_2p5m.db.gz` & `sectors_100k.db.gz`
- `03_Blueprint_SVG_Packs_2p5M/` — `S01.zip`–`S25.zip` + `W01.zip`–`W32.zip` + `_archetypes.zip` (first 2.5M SVGs)
- `04_Pure_Code_Pipeline/` — Wave 1 scripts
- `05_Wave2_HD_Blueprint_Packs_X01_X32/` — `X01.zip`–`X32.zip` + `_archetypes_wave2_hd.zip` (new 2.5M 1920×1200 HD SVGs!)
- `06_Wave2_HD_Master_Renders/` — `X00_C01.jpg`, `X00_BP01.jpg`, and `OPO_Wave2_HD_Masters_X00_to_X32.zip`
- `07_Unified_5M_Database_and_Explorer/` — `sectors_5m.db.gz` (all 5,000,000 rows), `universe_5m_explorer.html`, `factory_5m_manifest.json`, `scripts_opo_5m_unified_hd.zip`, and this README.
""",
        encoding="utf-8",
    )

    print("[DRIVE_5M] Uploading 07_Unified_5M_Database_and_Explorer...", flush=True)
    sd = existing_names(f_db)
    for fp in (readme, OUT5 / "factory_5m_manifest.json", ART / "universe_5m_explorer.html", db_gz, s_zip):
        upload_one(fp, f_db, sd)

    print("[DRIVE_5M] Uploading 06_Wave2_HD_Master_Renders...", flush=True)
    sr = existing_names(f_renders)
    for fp in (OUT5 / "masters" / "X00_C01.jpg", OUT5 / "masters" / "X00_BP01.jpg", m_zip):
        upload_one(fp, f_renders, sr)

    print("[DRIVE_5M] Uploading 05_Wave2_HD_Blueprint_Packs_X01_X32 (32 HD packs + archetypes)...", flush=True)
    sp = existing_names(f_packs)
    upload_one(a_zip, f_packs, sp)
    for zp in sorted((OUT5 / "packs").glob("X*.zip")):
        upload_one(zp, f_packs, sp)

    ids["root_name"] = "OPO_5M_Unified_Universe_HD_CodeCAD_v2"
    ids["wave2_subfolders"] = {
        "05_Wave2_HD_Blueprint_Packs_X01_X32": f_packs,
        "06_Wave2_HD_Master_Renders": f_renders,
        "07_Unified_5M_Database_and_Explorer": f_db,
    }
    IDS_PATH.write_text(json.dumps(ids, indent=2), encoding="utf-8")
    print(f"[DRIVE_5M] COMPLETE! All 5,000,000 sectors live in: {ids['root_url']}", flush=True)


if __name__ == "__main__":
    main()
