#!/usr/bin/env python3
"""Idempotent, rate-limit-safe uploader to the unified Google Drive folder tree.

Reads folder IDs from `media/universe_2p5m_drive_ids.json`, lists existing files
in each subfolder to skip duplicates on resume, and uploads sequentially with
exponential backoff on transient 403/429 errors.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
IDS_PATH = REPO / "media" / "universe_2p5m_drive_ids.json"
UNI = REPO / "media" / "universe_2p5m"
CAD = REPO / "media" / "code_cad_studio"
ART = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/bfb606f4-72d3-40e9-af0b-b4e3c56cc6ff")


def existing_names(folder_id: str) -> set[str]:
    r = subprocess.run(["gdrive", "readonly", "ls", folder_id, "--json"], capture_output=True, text=True, check=True)
    return {x["name"] for x in json.loads(r.stdout)}


def upload_one(path: Path, parent_id: str, seen: set[str], retries: int = 5):
    if path.name in seen:
        print(f"  [skip] {path.name} (already on Drive)", flush=True)
        return
    delay = 3.0
    for attempt in range(1, retries + 1):
        r = subprocess.run(
            ["gdrive", "mutate", "upload", str(path), "--parent", parent_id],
            capture_output=True, text=True
        )
        if r.returncode == 0:
            seen.add(path.name)
            mb = path.stat().st_size / (1024 * 1024)
            print(f"  [ok]   {path.name} ({mb:.2f} MB) -> {r.stdout.strip()}", flush=True)
            return
        err = (r.stderr or r.stdout).strip()[:200]
        print(f"  [retry {attempt}/{retries}] {path.name}: {err}", flush=True)
        time.sleep(delay)
        delay = min(45.0, delay * 2.0)
    raise RuntimeError(f"Failed to upload {path} after {retries} attempts")


def zip_dir(src_files: list[tuple[Path, str]], out_zip: Path, level: int = 6):
    if out_zip.exists():
        out_zip.unlink()
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level) as zf:
        for fp, arc in src_files:
            if fp.exists():
                zf.write(fp, arc)
    return out_zip


def main():
    ids = json.loads(IDS_PATH.read_text())
    subs = ids["subfolders"]
    stage = UNI / "_drive_stage"
    stage.mkdir(parents=True, exist_ok=True)

    # 1. Build clean README_START_HERE.md
    readme = stage / "README_START_HERE.md"
    readme.write_text(
        """# OPO 2.5M Unified Universe & Code-CAD Blueprint Archive

**Unified Total: 2,500,000 real-code sectors across 57 3D families** (zero GPU, zero `image_gen`).

## Provenance Split (Exact & Auditable)
- **`SEC-00001` – `SEC-50000` (`50,000` rows, `DRIVE_CATALOG_V01`):** Real named products exported from `OPO_50K_Sectors_Vol01..Vol10` Google Sheets.
- **`SEC-50001` – `SEC-100000` (`50,000` rows, `QUEUED_SLOT_100K`):** Existing 100K expansion slots across `S01`–`S25`.
- **`SEC-0100001` – `SEC-2500000` (`2,400,000` rows, `PROCEDURAL_UNIVERSE_V2`):** Zero-collision combinatorial world taxonomy across 32 new families (`W01`–`W32`, 75,000 sectors each): terrains, ecosystems, civil infrastructure, construction rigs, roads, bridges, **air bridges for flying vehicles**, cars, trucks, aerial craft (`Arielle`/eVTOL), trees, shrubs, grass, water, doors, windows, interior & exterior decor, house rooms, full houses, skyscrapers, towers, satellites, animals, insects, cardboard, paper, metals/alloys, raw materials, fire, clouds, and lightning.

## Folder Map
- `00_Explorer_and_Docs/`: Self-contained HTML explorers (`universe_2p5m_explorer.html`, `sectors_100k_explorer.html`, `code_cad_studio_gallery.html`), `factory_2p5m_manifest.json`, and this README.
- `01_Master_Renders_C01_BP01/`: `OPO_Master_Renders_All_57_Families_and_Diorama.zip` + individual hero plates (`W00_C01.jpg`, `W00_BP01.jpg`).
- `02_Database_and_Index/`: `sectors_2p5m.db.gz` (all 2,500,000 indexed SQLite rows) + `sectors_100k.db.gz` (original 100K DB).
- `03_Blueprint_SVG_Packs_2p5M/`: 57 sharded ZIP archives (`S01.zip`..`S25.zip`, `W01.zip`..`W32.zip`) containing ALL **2,500,000 individual Prussian-navy `#0B2545` SVG blueprint files** + `_archetypes.zip` (shared Blender 4.0 Cycles+Freestyle underlays).
- `04_Pure_Code_Pipeline/`: `scripts_opo_codecad_and_2p5m.zip` — complete reproducible Python/Blender pipeline (`blender_universe.py`, `world_materials.py`, `world_taxonomy.py`, `build_2p5m_factory.py`, `export_sector.py`, `serve_2p5m.py`, plus `scripts/cad_studio/`).

## Quick Local Usage
1. Decompress `sectors_2p5m.db.gz` into `media/universe_2p5m/sectors_2p5m.db`.
2. Unzip `_archetypes.zip` into `media/universe_2p5m/_archetypes/`.
3. Place `S01.zip..S25.zip, W01.zip..W32.zip` inside `media/universe_2p5m/packs/`.
4. Extract any single sector SVG + JSON recipe:
   `python3 scripts/universe_2p5m/export_sector.py --id SEC-0860000 --out ./out`
5. Browse & search all 2,500,000 sectors live:
   `python3 scripts/universe_2p5m/serve_2p5m.py --port 8770`

> Notice: CNSA 2.0 / structural references on blueprint notes reflect design alignment only (not FIPS 140-3/CMVP/NIAP certification). Verify DFM before physical release.
""",
        encoding="utf-8",
    )

    # 2. Bundle pure-code scripts, master renders, _archetypes, and gzipped DBs
    print("[UPLOAD] Preparing zip bundles...", flush=True)
    script_files = []
    for base in (REPO / "scripts" / "cad_studio", REPO / "scripts" / "universe_2p5m"):
        for p in base.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                script_files.append((p, str(p.relative_to(REPO))))
    scripts_zip = zip_dir(script_files, stage / "scripts_opo_codecad_and_2p5m.zip", level=6)

    arch_files = [(p, f"_archetypes/{p.name}") for p in (UNI / "_archetypes").iterdir() if p.is_file()]
    arch_zip = zip_dir(arch_files, stage / "_archetypes.zip", level=1)

    render_files = []
    for p in (UNI / "masters").glob("*.jpg"):
        render_files.append((p, f"W_Universe/{p.name}"))
    for p in (CAD / "domains_25" / "plates").glob("*.jpg"):
        render_files.append((p, f"S_Domains_25/{p.name}"))
    for p in (CAD / "OPO-DT-01_Gen4" / "plates").glob("*.jpg"):
        render_files.append((p, f"OPO-DT-01_Gen4/{p.name}"))
    for p in (CAD / "SEC-01865" / "plates").glob("*.jpg"):
        render_files.append((p, f"SEC-01865/{p.name}"))
    renders_zip = zip_dir(render_files, stage / "OPO_Master_Renders_All_57_Families_and_Diorama.zip", level=1)

    # Gzip DBs for fast reliable upload
    import gzip, shutil
    db25_gz = stage / "sectors_2p5m.db.gz"
    if not db25_gz.exists() or db25_gz.stat().st_mtime < (UNI / "sectors_2p5m.db").stat().st_mtime:
        with open(UNI / "sectors_2p5m.db", "rb") as src, gzip.open(db25_gz, "wb", compresslevel=3) as dst:
            shutil.copyfileobj(src, dst)
    db100_gz = stage / "sectors_100k.db.gz"
    db100_src = CAD / "all_100k_blueprints" / "sectors_100k.db"
    if not db100_gz.exists() or db100_gz.stat().st_mtime < db100_src.stat().st_mtime:
        with open(db100_src, "rb") as src, gzip.open(db100_gz, "wb", compresslevel=3) as dst:
            shutil.copyfileobj(src, dst)

    # 3. Upload 00_Explorer_and_Docs
    print("[UPLOAD] 00_Explorer_and_Docs...", flush=True)
    s0 = existing_names(subs["00_Explorer_and_Docs"])
    for fp in [
        readme,
        UNI / "factory_2p5m_manifest.json",
        CAD / "all_100k_blueprints" / "factory_manifest.json",
        ART / "universe_2p5m_explorer.html",
        ART / "sectors_100k_explorer.html",
        ART / "code_cad_studio_gallery.html",
    ]:
        if fp.exists():
            upload_one(fp, subs["00_Explorer_and_Docs"], s0)

    # 4. Upload 01_Master_Renders_C01_BP01
    print("[UPLOAD] 01_Master_Renders_C01_BP01...", flush=True)
    s1 = existing_names(subs["01_Master_Renders_C01_BP01"])
    for fp in [UNI / "masters" / "W00_C01.jpg", UNI / "masters" / "W00_BP01.jpg", renders_zip]:
        if fp.exists():
            upload_one(fp, subs["01_Master_Renders_C01_BP01"], s1)

    # 5. Upload 02_Database_and_Index
    print("[UPLOAD] 02_Database_and_Index...", flush=True)
    s2 = existing_names(subs["02_Database_and_Index"])
    for fp in [db25_gz, db100_gz]:
        upload_one(fp, subs["02_Database_and_Index"], s2)

    # 6. Upload 04_Pure_Code_Pipeline
    print("[UPLOAD] 04_Pure_Code_Pipeline...", flush=True)
    s4 = existing_names(subs["04_Pure_Code_Pipeline"])
    upload_one(scripts_zip, subs["04_Pure_Code_Pipeline"], s4)

    # 7. Upload 03_Blueprint_SVG_Packs_2p5M (all 57 packs + _archetypes.zip)
    print("[UPLOAD] 03_Blueprint_SVG_Packs_2p5M (57 packs + _archetypes.zip)...", flush=True)
    s3 = existing_names(subs["03_Blueprint_SVG_Packs_2p5M"])
    upload_one(arch_zip, subs["03_Blueprint_SVG_Packs_2p5M"], s3)
    for zp in sorted((UNI / "packs").glob("*.zip")):
        upload_one(zp, subs["03_Blueprint_SVG_Packs_2p5M"], s3)

    print(f"[UPLOAD] ALL COMPLETE! Root Drive Folder: {ids['root_url']}", flush=True)


if __name__ == "__main__":
    main()
