#!/usr/bin/env python3
"""Extract ANY of the 5,000,000 unified OPO sectors (SVG blueprint + HD recipe JSON)."""
from __future__ import annotations

import argparse
import json
import sqlite3
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent / "media" / "universe_5m"
DB = ROOT / "sectors_5m.db"


def get_sector(sid: str, out_dir: Path | None = None) -> dict:
    conn = sqlite3.connect(str(DB))
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM sectors WHERE sector_id = ?", (sid,)).fetchone()
    conn.close()
    if not row:
        raise SystemExit(f"Sector not found: {sid}")
    rec = dict(row)
    with zipfile.ZipFile(ROOT / rec["pack_rel_path"], "r") as zf:
        data = zf.read(rec["svg_member"])
    rec["svg_bytes_len"] = len(data)
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / rec["svg_member"]).write_bytes(data)
        (out_dir / f"{sid}_recipe.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    print(json.dumps(get_sector(args.id, Path(args.out) if args.out else None), indent=2))


if __name__ == "__main__":
    main()
