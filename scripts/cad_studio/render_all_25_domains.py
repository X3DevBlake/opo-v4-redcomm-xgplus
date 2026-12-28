#!/usr/bin/env python3
"""Batch-render all 25 OPO 100K macro-domain representatives (S01-S25) in pure code.

Reads OPO_100K_Unified_Summary_Rollup_v2 CSV, emits 25 domain JSON specs, renders
C01 studio concepts + BP01 Prussian-navy (#0B2545) SVG blueprints via Blender 4.0
Cycles + Freestyle + Playwright Chromium (50 images + 25 vector SVGs total).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sector_xlsx_parser as sxp
import blueprint_compositor as bc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default="1024x640")
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--only", default="", help="Optional comma list of Sxx IDs")
    args = ap.parse_args()

    out_root = Path(args.out)
    spec_dir = HERE / "specs" / "domains"
    spec_dir.mkdir(parents=True, exist_ok=True)
    raw_root = out_root / "_raw"
    plates_dir = out_root / "plates"
    plates_dir.mkdir(parents=True, exist_ok=True)
    svg_dir = plates_dir / "svg"
    svg_dir.mkdir(parents=True, exist_ok=True)

    rows = sxp.read_rollup_sectors(Path(args.csv))
    wanted = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None
    t_start = time.perf_counter()
    results = []
    svg_pairs = []

    for row in rows:
        sid = row["sector_id"]
        if wanted and sid not in wanted:
            continue
        spec = sxp.spec_from_rollup_row(row)
        spec_p = spec_dir / f"{sid.lower()}_{spec['archetype']}.json"
        spec_p.write_text(json.dumps(spec, indent=2), encoding="utf-8")

        rdir = raw_root / sid
        rdir.mkdir(parents=True, exist_ok=True)
        print(f"[BATCH_25] Rendering {sid} ({spec['archetype']}) ...", flush=True)
        t0 = time.perf_counter()
        cmd = [
            "blender", "--background", "--python-exit-code", "1", "--python", str(HERE / "blender_neuralcube.py"), "--",
            "--spec", str(spec_p), "--out", str(rdir),
            "--res", args.res, "--samples", str(args.samples), "--shots", "C01",
        ]
        subprocess.run(cmd, check=True)
        dt = time.perf_counter() - t0

        shot = spec["shots"][0]
        raw_p = rdir / f"raw_{shot['code']}_{shot['slug']}.png"
        line_p = rdir / f"lines_{shot['code']}_{shot['slug']}.png"
        anc_p = rdir / f"anchors_{shot['code']}.json"

        prefix = f"OPO-{sid}_{spec['archetype']}"
        out_c = plates_dir / f"{prefix}_C01.jpg"
        bc.composite_concept(raw_p, out_c, bg_style="light")

        ul_p = rdir / f"ul_{sid}.png"
        bc.make_blueprint_underlay(raw_p, line_p if line_p.exists() else None, ul_p)
        svg_txt = bc.build_blueprint_svg(spec, shot, ul_p, anc_p, w=1600, h=1000)
        svg_p = svg_dir / f"{prefix}_BP01.svg"
        svg_p.write_text(svg_txt, encoding="utf-8")
        out_bp = plates_dir / f"{prefix}_BP01.jpg"
        svg_pairs.append((svg_p, out_bp))

        results.append({
            "sector_id": sid,
            "domain": spec["name"],
            "archetype": spec["archetype"],
            "completed": row["completed"],
            "target": row["total_target"],
            "pct_complete": row["pct_complete"],
            "seconds": round(dt, 2),
            "concept": str(out_c),
            "blueprint": str(out_bp),
            "svg": str(svg_p),
        })
        print(f"[BATCH_25] Done {sid} ({spec['archetype']}) in {dt:.1f}s", flush=True)

    if svg_pairs:
        print(f"[BATCH_25] Rasterizing {len(svg_pairs)} SVG blueprints via Chromium...", flush=True)
        bc.rasterize_svgs_with_playwright(svg_pairs, w=1600, h=1000)

    total_s = time.perf_counter() - t_start
    total_bytes = sum(
        Path(r["concept"]).stat().st_size + Path(r["blueprint"]).stat().st_size
        for r in results
    )
    summary = {
        "domains_rendered": len(results),
        "total_images_written": len(results) * 2,
        "total_svgs_written": len(results),
        "resolution_cycles": args.res,
        "samples": args.samples,
        "total_seconds": round(total_s, 2),
        "avg_seconds_per_domain_pair": round(total_s / max(1, len(results)), 2),
        "total_output_mb": round(total_bytes / (1024 * 1024), 2),
        "items": results,
    }
    (out_root / "domains_benchmark.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[BATCH_25] COMPLETE: {len(results)} domains, {len(results)*2} JPGs, {total_s:.1f}s total ({summary['total_output_mb']} MB)")


if __name__ == "__main__":
    main()
