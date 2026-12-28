#!/usr/bin/env python3
"""OPO 5,000,000 Unified Universe Factory (Wave 1 2.5M + Wave 2 HD 2.5M = 5,000,000 EXACT).

Merges:
  - All 2,500,000 Wave 1 sectors from `media/universe_2p5m/sectors_2p5m.db` (S01-S25 + W01-W32)
  - 2,500,000 NEW high-detail Wave 2 sectors (X01-X32, 78,125 each, SEC-2500001..SEC-5000000)
into:
  - `media/universe_5m/sectors_5m.db` (5,000,000 indexed rows w/ ISO/ASTM, finish, temp, rating, mass, LOD, DNA)
  - `media/universe_5m/packs/X01.zip .. X32.zip` (2,500,000 new 1920x1200 HD Prussian-navy SVG blueprints!)
  - Symlinks `S01.zip..W32.zip` into `media/universe_5m/packs/` so all 89 packs (5,000,000 SVGs) live together
    without duplicating 7.8 GB on local disk.
"""
from __future__ import annotations

import html
import json
import os
import shutil
import sqlite3
import sys
import time
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
W1_ROOT = REPO / "media" / "universe_2p5m"
W1_DB = W1_ROOT / "sectors_2p5m.db"
OUT_ROOT = REPO / "media" / "universe_5m"
ARCH_DIR = OUT_ROOT / "_archetypes"
PACK_DIR = OUT_ROOT / "packs"
DB_PATH = OUT_ROOT / "sectors_5m.db"

sys.path.insert(0, str(HERE))
import render_wave2_hd as rhd
import wave2_taxonomy as wt2

STATIC_HD_CHROME = rhd.build_hd_chrome(1920, 1200)


def _overlay_hd(fid: str, anchors_path: Path) -> str:
    w, h, m = 1920, 1200, 30
    ix, iy, iw, ih = m, m, w - 2 * m, h - 2 * m
    if not anchors_path.exists():
        return f'<image href="../_archetypes/ul_{fid}.png" x="280" y="210" width="1320" height="820" preserveAspectRatio="xMidYMid meet"/>'
    ad = json.loads(anchors_path.read_text(encoding="utf-8"))
    arx, ary = ad["res"]
    raw_a = ad["anchors"]
    ph = ih * 0.72
    pw = ph * (arx / ary)
    px = ix + (iw - pw) * 0.44
    py = iy + ih * 0.16
    sxp, syp = pw / arx, ph / ary
    mid_cx = px + pw * 0.50

    out = [f'<image href="../_archetypes/ul_{fid}.png" x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" preserveAspectRatio="xMidYMid meet"/>']
    placed = {"start": [], "end": []}
    for key, lbl, pref_y in [("crown", "APEX / CROWN ASSEMBLY", iy + ih * 0.28), ("mid", "PRIMARY HIGH-DETAIL SUB", iy + ih * 0.51), ("base", "BASE / DATUM INTERFACE", iy + ih * 0.70)]:
        if key not in raw_a:
            continue
        rx, ry = raw_a[key][0], raw_a[key][1]
        sx, sy = px + rx * sxp, py + ry * syp
        if not (ix + 24 <= sx <= ix + iw - 24 and iy + 24 <= sy <= iy + ih - 24):
            continue
        al = "end" if sx < mid_cx - 25 else "start"
        if key == "base":
            al = "end" if sx <= mid_cx + 45 else "start"
        ty = pref_y
        for oy in placed[al]:
            if abs(ty - oy) < 48:
                ty = oy + 52
        placed[al].append(ty)
        tx = ix + iw * (0.21 if al == "end" else 0.76)
        ex = tx + (20 if al == "end" else -20)
        xt = tx - 6 if al == "end" else tx + 6
        out.append(
            f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="3.8" fill="#FFFFFF" stroke="#0B2545" stroke-width="1.3"/>'
            f'<polyline points="{sx:.1f},{sy:.1f} {ex:.1f},{ty:.1f} {tx:.1f},{ty:.1f}" fill="none" stroke="#E4F2FF" stroke-width="1.25"/>'
            f'<text x="{xt:.1f}" y="{ty+4:.1f}" text-anchor="{al}" fill="#FFFFFF" font-size="10.8" font-weight="700" font-family="DejaVu Sans,sans-serif">{lbl}</text>'
        )
    return "".join(out)


def _render_hd_svg(sec_id: str, fid: str, cat: str, arch: str, d: dict, overlay: str) -> str:
    esc = html.escape
    name = d["name"]
    t_lines = rhd._wrap(name, 48, 1) if len(name) <= 48 else rhd._wrap(name, 62, 2)
    if len(t_lines) == 1:
        tsvg = f'<text x="1629" y="1060" text-anchor="middle" fill="#FFFFFF" font-size="12.2" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[0])}</text>'
        sub_y = "1079"
    else:
        tsvg = (
            f'<text x="1629" y="1050" text-anchor="middle" fill="#FFFFFF" font-size="10.2" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[0])}</text>'
            f'<text x="1629" y="1064" text-anchor="middle" fill="#FFFFFF" font-size="10.2" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[1])}</text>'
        )
        sub_y = "1080"
    ml = rhd._wrap(f"3. SPEC / MAT: {d['materials']}", 118, 2)
    msvg = f'<text x="50" y="110" fill="#DCEEFF" font-size="9.4" font-family="DejaVu Sans,sans-serif">{esc(ml[0])}</text>'
    if len(ml) > 1:
        msvg += f'<text x="64" y="124" fill="#DCEEFF" font-size="9.4" font-family="DejaVu Sans,sans-serif">{esc(ml[1])}</text>'
        n4, n5 = "140", "156"
    else:
        n4, n5 = "126", "142"
    fin_tmp = rhd._wrap(f"{d['finish']} · {d['temp']}", 80, 1)[0]
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1200" viewBox="0 0 1920 1200">'
        f'{STATIC_HD_CHROME}{overlay}'
        f'<text x="50" y="56" fill="#FFFFFF" font-size="13" font-weight="700" font-family="DejaVu Sans,sans-serif">HIGH-DETAIL ENGINEERING NOTES (1920×1200 HD):</text>'
        f'<text x="50" y="76" fill="#DCEEFF" font-size="9.4" font-family="DejaVu Sans,sans-serif">1. SECTOR: {esc(sec_id)} (PROCEDURAL_UNIVERSE_V3_HD) — {esc(fid)} {esc(cat)}.</text>'
        f'<text x="50" y="93" fill="#DCEEFF" font-size="9.4" font-family="DejaVu Sans,sans-serif">2. UNITS: {esc(d["unit"])} · ARCHETYPE: {esc(arch.upper())} · CONFIG: {esc(d["cfg"])} · LOD: {d["lod_tris"]} tris.</text>'
        f'{msvg}'
        f'<text x="50" y="{n4}" fill="#DCEEFF" font-size="9.4" font-family="DejaVu Sans,sans-serif">4. ZERO IMAGE_GEN · BLENDER 4.0 HD MASTER + DETERMINISTIC DNA {d["dna"]}.</text>'
        f'<text x="50" y="{n5}" fill="#DCEEFF" font-size="9.4" font-family="DejaVu Sans,sans-serif">5. CNSA 2.0 / CONCEPT NOTICE: DESIGN ALIGNMENT ONLY — VERIFY DFM BEFORE RELEASE.</text>'
        f'<rect x="1180" y="48" width="692" height="148" fill="#081C36" fill-opacity="0.94" stroke="#DCEEFF" stroke-width="1.2"/>'
        f'<rect x="1180" y="48" width="692" height="28" fill="#133863" stroke="#DCEEFF" stroke-width="1.0"/>'
        f'<text x="1526" y="67" text-anchor="middle" fill="#FFFFFF" font-size="12" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(sec_id)} — HIGH-DETAIL SPECIFICATIONS</text>'
        f'<text x="1194" y="96" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">ENVELOPE / MASS</text>'
        f'<text x="1318" y="96" fill="#DCEEFF" font-size="9.2" font-family="DejaVu Sans,sans-serif">{d["w"]} × {d["d"]} × {d["h"]} {esc(d["unit"])} · ~{d["mass_kg"]:,.2f} kg · ρ={d["density"]} kg/m³</text>'
        f'<text x="1194" y="118" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">STANDARD</text>'
        f'<text x="1318" y="118" fill="#DCEEFF" font-size="9.2" font-family="DejaVu Sans,sans-serif">{esc(d["std"])} · {esc(d["rating"])}</text>'
        f'<text x="1194" y="140" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">FINISH / TEMP</text>'
        f'<text x="1318" y="140" fill="#DCEEFF" font-size="9.2" font-family="DejaVu Sans,sans-serif">{esc(fin_tmp)}</text>'
        f'<text x="1194" y="162" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">CONDITION / CFG</text>'
        f'<text x="1318" y="162" fill="#A8CFEF" font-size="9.2" font-family="DejaVu Sans,sans-serif">{esc(d["cond"])} · {esc(d["cfg"])} · {d["lod_tris"]} tris</text>'
        f'<text x="1194" y="184" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">DNA / CATALOG</text>'
        f'<text x="1318" y="184" fill="#58A6FF" font-size="9.2" font-family="DejaVu Sans,sans-serif">{d["dna"]} · OPO 5,000,000 UNIFIED HD CATALOG</text>'
        f'<rect x="1386" y="1006" width="486" height="148" fill="#081C36" fill-opacity="0.96" stroke="#EBF4FF" stroke-width="1.6"/>'
        f'<rect x="1386" y="1006" width="486" height="28" fill="#133863" stroke="#EBF4FF" stroke-width="1.0"/>'
        f'<text x="1629" y="1025" text-anchor="middle" fill="#EBF4FF" font-size="11" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(sec_id)} — {esc(fid)} ({esc(arch.upper())})</text>'
        f'{tsvg}'
        f'<text x="1629" y="{sub_y}" text-anchor="middle" fill="#9FC7F0" font-size="9.4" font-family="DejaVu Sans,sans-serif">{esc(rhd._wrap(cat, 68, 1)[0])}</text>'
        f'<line x1="1386" y1="1089" x2="1872" y2="1089" stroke="#DCEEFF" stroke-width="1.0"/>'
        f'<text x="1398" y="1107" fill="#A8CFEF" font-size="9.6" font-family="DejaVu Sans,sans-serif">DWG NO: <tspan fill="#FFFFFF" font-weight="700">OPO-5M-{esc(fid)}-{esc(sec_id)}</tspan></text>'
        f'<text x="1788" y="1107" fill="#A8CFEF" font-size="9.6" font-family="DejaVu Sans,sans-serif">REV: <tspan fill="#FFFFFF" font-weight="700">B-HD</tspan></text>'
        f'<text x="1398" y="1127" fill="#A8CFEF" font-size="9.2" font-family="DejaVu Sans,sans-serif">RES: <tspan fill="#FFFFFF">1920×1200</tspan></text>'
        f'<text x="1558" y="1127" fill="#A8CFEF" font-size="9.2" font-family="DejaVu Sans,sans-serif">UNITS: <tspan fill="#FFFFFF">{esc(d["unit"])}</tspan></text>'
        f'<text x="1728" y="1127" fill="#A8CFEF" font-size="9.2" font-family="DejaVu Sans,sans-serif">SHEET: <tspan fill="#FFFFFF">HD-BP01</tspan></text>'
        f'<text x="1398" y="1146" fill="#A8CFEF" font-size="8.9" font-family="DejaVu Sans,sans-serif">DRAWN: <tspan fill="#FFFFFF">OPO 5M HD ENGINE</tspan></text>'
        f'<text x="1558" y="1146" fill="#A8CFEF" font-size="8.9" font-family="DejaVu Sans,sans-serif">DNA: <tspan fill="#FFFFFF">{d["dna"]}</tspan></text>'
        f'<text x="1728" y="1146" fill="#A8CFEF" font-size="8.9" font-family="DejaVu Sans,sans-serif">DATE: <tspan fill="#FFFFFF">2026-12-26</tspan></text>'
        f'</svg>'
    )


def _pack_x_family(args: tuple) -> tuple[str, int, int, float]:
    fid, start_id, count, overlay = args
    t0 = time.perf_counter()
    info = wt2.WAVE2_FAMILIES[fid]
    cat, arch = info["category"], info["archetype"]
    zpath = PACK_DIR / f"{fid}.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as zf:
        for i in range(count):
            sec_id = f"SEC-{start_id + i:07d}"
            d = wt2.synthesize_wave2_sector(fid, i)
            svg = _render_hd_svg(sec_id, fid, cat, arch, d, overlay)
            zf.writestr(f"{sec_id}_BP01.svg", svg)
    return (fid, count, zpath.stat().st_size, round(time.perf_counter() - t0, 2))


def main():
    t0 = time.perf_counter()
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    ARCH_DIR.mkdir(parents=True, exist_ok=True)

    # Symlink Wave 1 _archetypes + packs locally so zero 7.8 GB duplication on disk!
    for p in (W1_ROOT / "_archetypes").iterdir():
        dst = ARCH_DIR / p.name
        if p.is_file() and not dst.exists():
            dst.symlink_to(p.resolve())
    for p in (W1_ROOT / "packs").glob("*.zip"):
        dst = PACK_DIR / p.name
        if not dst.exists():
            dst.symlink_to(p.resolve())

    # 1. Build unified 5,000,000-row SQLite DB
    print("[5M_FACTORY] Creating unified sectors_5m.db (2.5M Wave 1 + 2.5M Wave 2 HD)...", flush=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode=OFF")
    cur.execute("PRAGMA synchronous=OFF")
    cur.execute("PRAGMA cache_size=-250000")
    cur.execute("""
      CREATE TABLE sectors (
        sector_id TEXT PRIMARY KEY,
        family_id TEXT,
        category TEXT,
        archetype TEXT,
        product_name TEXT,
        materials TEXT,
        condition_tag TEXT,
        width REAL,
        depth REAL,
        height REAL,
        unit TEXT,
        density_kg_m3 REAL,
        config_tag TEXT,
        standard_code TEXT,
        surface_finish TEXT,
        temp_range_c TEXT,
        rating_spec TEXT,
        mass_est_kg REAL,
        lod_tris INTEGER,
        dna_hash TEXT,
        data_source TEXT,
        pack_rel_path TEXT,
        svg_member TEXT
      )
    """)

    fam_counts = Counter()
    cat_counts = Counter()
    src_counts = Counter()

    # Copy all 2,500,000 Wave 1 rows cleanly in 100K chunks
    w1_conn = sqlite3.connect(str(W1_DB))
    buf = []
    n_w1 = 0
    for r in w1_conn.execute(
        "SELECT sector_id,family_id,category,archetype,product_name,materials,condition_tag,width,depth,height,unit,density_kg_m3,config_tag,data_source,pack_rel_path,svg_member FROM sectors"
    ):
        sec_id, fid, cat, arch, name, mats, cond, wv, dv, hv, unit, dens, cfg, src, prp, sm = r
        buf.append((sec_id, fid, cat, arch, name, mats, cond, wv, dv, hv, unit, dens, cfg, "OPO-V4-REF", "PBR/Freestyle Master", "Ambient/Spec", "Wave-1 Core", 0.0, 2400, "", src, prp, sm))
        fam_counts[fid] += 1
        cat_counts[cat] += 1
        src_counts[src] += 1
        n_w1 += 1
        if len(buf) >= 100_000:
            cur.executemany("INSERT INTO sectors VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", buf)
            buf.clear()
    if buf:
        cur.executemany("INSERT INTO sectors VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", buf)
        buf.clear()
    w1_conn.close()
    print(f"  -> Merged {n_w1:,} Wave 1 sectors (S01-S25 + W01-W32).", flush=True)

    # Insert 2,500,000 NEW high-detail Wave 2 sectors (X01-X32, 78,125 each!)
    per_fam = 78_125
    next_id = 2_500_001
    jobs = []
    for i in range(1, 33):
        fid = f"X{i:02d}"
        info = wt2.WAVE2_FAMILIES[fid]
        cat, arch = info["category"], info["archetype"]
        jobs.append((fid, next_id, per_fam, _overlay_hd(fid, OUT_ROOT / "_raw" / f"anchors_{fid}.json")))
        rows = []
        for li in range(per_fam):
            sec_id = f"SEC-{next_id + li:07d}"
            d = wt2.synthesize_wave2_sector(fid, li)
            rows.append((
                sec_id, fid, cat, arch, d["name"], d["materials"], d["cond"],
                d["w"], d["d"], d["h"], d["unit"], d["density"], d["cfg"],
                d["std"], d["finish"], d["temp"], d["rating"], d["mass_kg"],
                d["lod_tris"], d["dna"], "PROCEDURAL_UNIVERSE_V3_HD",
                f"packs/{fid}.zip", f"{sec_id}_BP01.svg",
            ))
        cur.executemany("INSERT INTO sectors VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        fam_counts[fid] += per_fam
        cat_counts[cat] += per_fam
        src_counts["PROCEDURAL_UNIVERSE_V3_HD"] += per_fam
        next_id += per_fam
        if i % 8 == 0:
            print(f"  -> DB progress: {2_500_000 + i * per_fam:,} / 5,000,000 rows inserted...", flush=True)

    print("[5M_FACTORY] Building SQLite indexes on 5,000,000 rows...", flush=True)
    cur.execute("CREATE INDEX idx_fam ON sectors(family_id)")
    cur.execute("CREATE INDEX idx_cat ON sectors(category)")
    cur.execute("CREATE INDEX idx_src ON sectors(data_source)")
    conn.commit()
    conn.close()
    db_dt = round(time.perf_counter() - t0, 2)
    print(f"  -> sectors_5m.db complete ({DB_PATH.stat().st_size/(1024*1024):.1f} MB in {db_dt}s).", flush=True)

    # 2. Pack ALL 2,500,000 new HD 1920x1200 SVGs into 32 ZIP archives (4 workers)
    print("[5M_FACTORY] Packing 2,500,000 NEW HD 1920x1200 SVGs into X01..X32.zip (4 workers)...", flush=True)
    t_pk = time.perf_counter()
    pack_stats = {}
    new_svgs = 0
    new_bytes = 0
    with ProcessPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(_pack_x_family, j) for j in jobs]
        done = 0
        for fu in as_completed(futs):
            fid, cnt, zb, sc = fu.result()
            pack_stats[fid] = {"svgs": cnt, "zip_mb": round(zb / (1024 * 1024), 2), "seconds": sc}
            new_svgs += cnt
            new_bytes += zb
            done += 1
            if done % 8 == 0 or done == 32:
                print(f"  -> Wave 2 packs done: {done}/32 ({new_svgs:,} HD SVGs packed, {new_bytes/(1024*1024):.1f} MB)", flush=True)

    w1_manifest = json.loads((W1_ROOT / "factory_2p5m_manifest.json").read_text())
    dt = round(time.perf_counter() - t0, 2)
    manifest = {
        "total_sectors": sum(fam_counts.values()),
        "total_svg_blueprints_packed": w1_manifest["total_svg_blueprints_packed"] + new_svgs,
        "wave2_hd_svgs_packed": new_svgs,
        "total_families": len(fam_counts),
        "wave1_families": 57,
        "wave2_hd_families": 32,
        "showcases": ["W00_C01/BP01 (Living World)", "X00_C01/BP01 (Mega-City HD)"],
        "data_source_counts": dict(src_counts),
        "category_counts": dict(cat_counts.most_common()),
        "family_counts": dict(sorted(fam_counts.items())),
        "wave2_packs_mb": round(new_bytes / (1024 * 1024), 2),
        "combined_packs_mb": round(w1_manifest["packs_total_mb"] + new_bytes / (1024 * 1024), 2),
        "sqlite_5m_db_mb": round(DB_PATH.stat().st_size / (1024 * 1024), 2),
        "db_build_seconds": db_dt,
        "pack_build_seconds": round(time.perf_counter() - t_pk, 2),
        "total_elapsed_seconds": dt,
        "sectors_per_second_wave2": round(new_svgs / max(0.01, dt), 1),
        "pack_stats_wave2": dict(sorted(pack_stats.items())),
    }
    (OUT_ROOT / "factory_5m_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("pack_stats_wave2", "family_counts")}, indent=2))


if __name__ == "__main__":
    main()
