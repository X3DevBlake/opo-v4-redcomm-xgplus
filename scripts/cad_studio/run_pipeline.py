#!/usr/bin/env python3
"""OPO Code-Only CAD Studio Orchestrator (12+12+1 + 100K-sector spreadsheet batching).

Runs headless Blender 4.0 Cycles + Freestyle edge rendering + Playwright Chromium
Prussian-navy (#0B2545) SVG blueprint compositing, with exact measured telemetry and
a realistic scaling calculator for the 100,000-sector OPO catalog (2.5M plates @ 12+12+1).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BLENDER_SCRIPT = HERE / "blender_neuralcube.py"
COMPOSITOR = HERE / "blueprint_compositor.py"


def run_device(spec_path: Path, out_dir: Path, res: str = "1280x800", samples: int = 24, shots: str = "all", bp_w: int = 1600, bp_h: int = 1000) -> dict:
    raw_dir = out_dir / "_raw"
    final_dir = out_dir / "plates"
    raw_dir.mkdir(parents=True, exist_ok=True)
    final_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    cmd = [
        "blender", "--background", "--python", str(BLENDER_SCRIPT), "--",
        "--spec", str(spec_path), "--out", str(raw_dir),
        "--res", res, "--samples", str(samples), "--shots", shots,
    ]
    subprocess.run(cmd, check=True)
    t_blend = time.perf_counter() - t0

    t1 = time.perf_counter()
    sys.path.insert(0, str(HERE))
    import blueprint_compositor
    comp = blueprint_compositor.compose_suite(spec_path, raw_dir, final_dir, bp_w=bp_w, bp_h=bp_h)
    t_comp = time.perf_counter() - t1

    metrics_p = raw_dir / "render_metrics.json"
    rm = json.loads(metrics_p.read_text(encoding="utf-8")) if metrics_p.exists() else {}
    n_rendered = len(rm.get("renders", []))
    n_plates = len(comp["concepts"]) + len(comp["blueprints"]) + (1 if comp["exploded"] else 0)
    total_bytes = sum(Path(p).stat().st_size for p in comp["concepts"] + comp["blueprints"] if Path(p).exists())
    if comp["exploded"] and Path(comp["exploded"]).exists():
        total_bytes += Path(comp["exploded"]).stat().st_size

    avg_blend_per_angle = t_blend / max(1, n_rendered)
    avg_comp_per_plate = t_comp / max(1, n_plates)
    total_s = t_blend + t_comp

    # Realistic 100K-sector scaling projection from ACTUAL measured VM timings
    sectors_total = 100_000
    plates_per_sector = 25  # 12+12+1
    total_images_100k = sectors_total * plates_per_sector
    # Each Cycles angle produces 1 concept + 1 blueprint (2 plates), exploded = 1 angle -> 13 angles / 25 plates
    sec_per_full_sector_4cpu = avg_blend_per_angle * 13 + avg_comp_per_plate * 25
    avg_bytes_per_plate = total_bytes / max(1, n_plates)
    storage_tb_100k = (avg_bytes_per_plate * total_images_100k) / (1024 ** 4)
    # Approximate GPU speedup (e.g., L4/RTX 4090 OptiX ~ 18x faster than 4-vCPU Cycles without OIDN)
    sec_per_sector_gpu_est = (avg_blend_per_angle * 13) / 18.0 + avg_comp_per_plate * 25

    report = {
        "spec": spec_path.name,
        "device_id": comp["device_id"],
        "resolution_cycles": res,
        "resolution_blueprint": f"{bp_w}x{bp_h}",
        "samples": samples,
        "cycles_angles_rendered": n_rendered,
        "total_plates_written": n_plates,
        "blender_seconds": round(t_blend, 2),
        "compositor_seconds": round(t_comp, 2),
        "total_seconds": round(total_s, 2),
        "avg_sec_per_angle": round(avg_blend_per_angle, 2),
        "avg_sec_per_plate_end_to_end": round(total_s / max(1, n_plates), 2),
        "total_output_mb": round(total_bytes / (1024 * 1024), 2),
        "scaling_100k_12_12_1": {
            "total_images": total_images_100k,
            "est_storage_tb_jpg": round(storage_tb_100k, 2),
            "est_cpu_4core_hours_per_100k": round((sec_per_full_sector_4cpu * sectors_total) / 3600.0, 1),
            "est_cpu_4core_years_single_vm": round((sec_per_full_sector_4cpu * sectors_total) / (3600.0 * 24 * 365), 2),
            "est_single_gpu_days_per_100k": round((sec_per_sector_gpu_est * sectors_total) / (3600.0 * 24), 1),
            "recommended_tiering": "Pre-render Hero+BP01+EXP01 (or full 12+12+1) for Tier A Build-First SKUs; generate SVGs/on-demand renders lazily for the remaining 93,835 sectors.",
        },
        "outputs": comp,
    }
    (out_dir / "benchmark_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default="1280x800")
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--shots", default="all")
    ap.add_argument("--bp-w", type=int, default=1600)
    ap.add_argument("--bp-h", type=int, default=1000)
    args = ap.parse_args()
    rep = run_device(Path(args.spec), Path(args.out), args.res, args.samples, args.shots, args.bp_w, args.bp_h)
    print(json.dumps({k: v for k, v in rep.items() if k != "outputs"}, indent=2))


if __name__ == "__main__":
    main()
