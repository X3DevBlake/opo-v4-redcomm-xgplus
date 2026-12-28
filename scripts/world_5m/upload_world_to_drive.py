#!/usr/bin/env python3
"""Packages the complete OPO 5M Interactive 3D World website (`web/opo_5m_world/`)
plus `scripts/world_5m/` into `08_Interactive_5M_World_Website` inside the SAME single
Google Drive folder (`$OPO_UNIVERSE_DRIVE_FOLDER_ID`).
"""
from __future__ import annotations

import json
import subprocess
import time
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
WEB = REPO / "web" / "opo_5m_world"
IDS_PATH = REPO / "media" / "universe_2p5m_drive_ids.json"
STAGE = REPO / "media" / "universe_5m" / "_drive_world_stage"


def ensure_subfolder(name: str, parent: str) -> str:
    r = subprocess.run(["gdrive", "readonly", "ls", parent, "--json"], capture_output=True, text=True, check=True)
    for it in json.loads(r.stdout):
        if it["name"] == name:
            return it["id"]
    subprocess.run(["gdrive", "mutate", "mkdir", name, "--parent", parent], capture_output=True, text=True, check=True)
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
    ids = json.loads(IDS_PATH.read_text(encoding="utf-8"))
    root = ids["root_id"]
    f_world = ensure_subfolder("08_Interactive_5M_World_Website", root)
    STAGE.mkdir(parents=True, exist_ok=True)

    # 1. Website + vendor + 91 PBR GLBs + 91 C01/BP01 textures + manifests + scripts
    site_zip = STAGE / "OPO_5M_World_Website_App_and_91_GLBs.zip"
    with zipfile.ZipFile(site_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as zf:
        for p in WEB.rglob("*"):
            if p.is_file() and p.name not in ("chunks_5m.bin", "id_to_slot.bin"):
                zf.write(p, str(p.relative_to(REPO)))
        for p in (REPO / "scripts" / "world_5m").rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                zf.write(p, str(p.relative_to(REPO)))

    # 2. Lossless 5,000,000-sector spatial binary index (chunks_5m.bin + id_to_slot.bin)
    atlas_zip = STAGE / "OPO_5M_Spatial_Atlas_Index_Bin.zip"
    with zipfile.ZipFile(atlas_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as zf:
        zf.write(WEB / "data" / "chunks_5m.bin", "web/opo_5m_world/data/chunks_5m.bin")
        zf.write(WEB / "data" / "id_to_slot.bin", "web/opo_5m_world/data/id_to_slot.bin")

    readme = STAGE / "README_WORLD_5M.md"
    readme.write_text(
        """# OPO 5M World Atlas — Interactive 3D Exploration Website

Unzip `OPO_5M_World_Website_App_and_91_GLBs.zip` + `OPO_5M_Spatial_Atlas_Index_Bin.zip` (plus `sectors_5m.db.gz` and SVG packs from folders `03`, `05`, `07`) into the repo root, then launch:

```bash
python3 scripts/world_5m/serve_world_5m.py --port 8790
# Open http://127.0.0.1:8790
```

## Batch-Compile Any Subset of the 5,000,000 Unique High-Detail `.glb` Assets Locally
```bash
python3 scripts/world_5m/sector_glb_compiler.py --id SEC-2600000 --out ./SEC-2600000.glb
python3 scripts/world_5m/sector_glb_compiler.py --range 2578126:2578225 --out ./my_glbs/
```
""",
        encoding="utf-8",
    )

    seen = existing_names(f_world)
    for fp in (readme, site_zip, atlas_zip, WEB / "assets" / "glb_manifest.json", WEB / "data" / "world_manifest.json"):
        upload_one(fp, f_world, seen)

    ids.setdefault("wave3_subfolders", {})["08_Interactive_5M_World_Website"] = f_world
    IDS_PATH.write_text(json.dumps(ids, indent=2), encoding="utf-8")
    print(f"[DRIVE_WORLD] COMPLETE -> {ids['root_url']}", flush=True)


if __name__ == "__main__":
    main()
