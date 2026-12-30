#!/usr/bin/env python3
"""Extract ANY of the 2,500,000 unified OPO sectors (SVG blueprint + 3D recipe JSON).

Usage:
  python3 scripts/universe_2p5m/export_sector.py --id SEC-0142857 --out /tmp/out
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent / "media" / "universe_2p5m"
DB = ROOT / "sectors_2p5m.db"


def get_sector(sector_id: str, out_dir: Path | None = None) -> dict:
    conn = sqlite3.connect(str(DB))
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM sectors WHERE sector_id = ?", (sector_id,)).fetchone()
    conn.close()
    if not row:
        raise SystemExit(f"Sector not found: {sector_id}")
    rec = dict(row)
    zpath = ROOT / rec["pack_rel_path"]
    with zipfile.ZipFile(zpath, "r") as zf:
        svg_bytes = zf.read(rec["svg_member"])
    rec["svg_bytes_len"] = len(svg_bytes)
    rec["blender_master_cmd"] = (
        f"blender --background --python scripts/universe_2p5m/blender_universe.py -- --fids {rec['family_id']} --out /tmp/{sector_id}"
        if rec["family_id"].startswith("W")
        else f"blender --background --python scripts/cad_studio/blender_neuralcube.py -- --help"
    )
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        svg_out = out_dir / rec["svg_member"]
        svg_out.write_bytes(svg_bytes)
        json_out = out_dir / f"{sector_id}_recipe.json"
        json_out.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        rec["extracted_svg"] = str(svg_out)
        rec["extracted_json"] = str(json_out)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    out_d = Path(args.out) if args.out else None
    print(json.dumps(get_sector(args.id, out_d), indent=2))


if __name__ == "__main__":
    main()
