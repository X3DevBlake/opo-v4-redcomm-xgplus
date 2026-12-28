#!/usr/bin/env python3
"""OPO 2.5M Unified Universe Factory — merges the 100K OPO hardware catalog (S01-S25)
with 2,400,000 zero-collision procedural world/infra/nature/material/FX sectors (W01-W32)
into ONE unified SQLite database (`sectors_2p5m.db`) + 57 sharded ZIP archives holding
ALL 2,500,000 real individual Prussian-navy #0B2545 SVG blueprint files!

Zero GPU, zero image_gen, zero inode exhaustion (~57 packfiles instead of 2.5M loose files).
"""
from __future__ import annotations

import hashlib
import html
import json
import re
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
SRC_100K_ROOT = REPO / "media" / "code_cad_studio" / "all_100k_blueprints"
SRC_100K_DB = SRC_100K_ROOT / "sectors_100k.db"
OUT_ROOT = REPO / "media" / "universe_2p5m"
ARCH_DIR = OUT_ROOT / "_archetypes"
PACK_DIR = OUT_ROOT / "packs"
DB_PATH = OUT_ROOT / "sectors_2p5m.db"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "cad_studio"))
import world_taxonomy as wt


def _build_compact_chrome(w: int = 1600, h: int = 1000) -> str:
    """Identical Prussian-navy #0B2545 24x13 engineering blueprint frame using SVG <pattern>
    for crisp vector grid lines and ~4x smaller, faster-deflating 2.5M SVG sheets."""
    m = 26
    ix, iy, iw, ih = m, m, w - 2 * m, h - 2 * m
    cw, ch = iw / 24.0, ih / 13.0
    cxm, cym = ix + iw * 0.5, iy + ih * 0.5
    lx, ly = ix + iw - 665, iy + ih - 104
    cols_txt = "".join(
        f'<text x="{ix + (c + 0.5) * cw:.1f}" y="{iy - 8}" text-anchor="middle" fill="#C9E0F7" font-size="10">{c+1}</text>'
        f'<text x="{ix + (c + 0.5) * cw:.1f}" y="{iy + ih + 16}" text-anchor="middle" fill="#C9E0F7" font-size="10">{c+1}</text>'
        for c in range(24)
    )
    rows_txt = "".join(
        f'<text x="{ix - 12}" y="{iy + (r + 0.5) * ch + 3:.1f}" text-anchor="middle" fill="#C9E0F7" font-size="10">{chr(65+r)}</text>'
        f'<text x="{ix + iw + 12}" y="{iy + (r + 0.5) * ch + 3:.1f}" text-anchor="middle" fill="#C9E0F7" font-size="10">{chr(65+r)}</text>'
        for r in range(13)
    )
    return (
        f'<defs>'
        f'<radialGradient id="g" cx="46%" cy="50%" r="68%"><stop offset="0%" stop-color="#143A68"/><stop offset="60%" stop-color="#0B2545"/><stop offset="100%" stop-color="#071930"/></radialGradient>'
        f'<pattern id="gr" x="{ix}" y="{iy}" width="{cw*2:.3f}" height="{ch*2:.3f}" patternUnits="userSpaceOnUse">'
        f'<path d="M{cw:.3f},0 V{ch*2:.3f} M0,{ch:.3f} H{cw*2:.3f}" stroke="#6898C8" stroke-width="0.55" stroke-opacity="0.11" fill="none"/>'
        f'<path d="M0,0 V{ch*2:.3f} M0,0 H{cw*2:.3f}" stroke="#6898C8" stroke-width="0.65" stroke-opacity="0.25" fill="none"/>'
        f'</pattern>'
        f'<pattern id="ht" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="#9FC7F0" stroke-width="0.9" stroke-opacity="0.65"/></pattern>'
        f'</defs>'
        f'<rect width="{w}" height="{h}" fill="url(#g)"/>'
        f'<rect x="{ix}" y="{iy}" width="{iw}" height="{ih}" fill="url(#gr)"/>'
        f'<g font-family="DejaVu Sans,sans-serif">{cols_txt}{rows_txt}</g>'
        f'<rect x="{ix}" y="{iy}" width="{iw}" height="{ih}" fill="none" stroke="#EBF4FF" stroke-width="1.8"/>'
        f'<rect x="{ix-18}" y="{iy-18}" width="{iw+36}" height="{ih+36}" fill="none" stroke="#9FC7F0" stroke-width="0.9"/>'
        f'<polygon points="{cxm-7},{iy-1} {cxm+7},{iy-1} {cxm},{iy+9}" fill="#EBF4FF"/>'
        f'<polygon points="{cxm-7},{iy+ih+1} {cxm+7},{iy+ih+1} {cxm},{iy+ih-9}" fill="#EBF4FF"/>'
        f'<polygon points="{ix-1},{cym-7} {ix-1},{cym+7} {ix+9},{cym}" fill="#EBF4FF"/>'
        f'<polygon points="{ix+iw+1},{cym-7} {ix+iw+1},{cym+7} {ix+iw-9},{cym}" fill="#EBF4FF"/>'
        f'<rect x="{ix+30}" y="{iy+ih-206}" width="204" height="156" fill="#081C36" stroke="#7BA6D4" stroke-width="0.8"/>'
        f'<rect x="{ix+64}" y="{iy+ih-154}" width="136" height="18" fill="url(#ht)" stroke="#EBF4FF" stroke-width="1.2"/>'
        f'<rect x="{ix+80}" y="{iy+ih-136}" width="104" height="22" fill="#0F2E54" stroke="#8EC5FC" stroke-width="1.1"/>'
        f'<rect x="{ix+64}" y="{iy+ih-114}" width="136" height="14" fill="url(#ht)" stroke="#EBF4FF" stroke-width="1.2"/>'
        f'<text x="{ix+132}" y="{iy+ih-32}" text-anchor="middle" fill="#EBF4FF" font-size="9.6" font-weight="700" font-family="DejaVu Sans,sans-serif">DETAIL A — SECTION</text>'
        f'<text x="{ix+132}" y="{iy+ih-19}" text-anchor="middle" fill="#9FC7F0" font-size="8.4" font-family="DejaVu Sans,sans-serif">SCALE 2:1 · ISO 128 HATCH</text>'
        f'<rect x="{lx}" y="{ly}" width="240" height="92" fill="#081C36" fill-opacity="0.93" stroke="#DCEEFF" stroke-width="1.1"/>'
        f'<text x="{lx+120}" y="{ly+14}" text-anchor="middle" fill="#FFFFFF" font-size="9" font-weight="700" font-family="DejaVu Sans,sans-serif">LEGEND / SYMBOLS</text>'
        f'<line x1="{lx}" y1="{ly+19}" x2="{lx+240}" y2="{ly+19}" stroke="#7FA8D1" stroke-width="0.8"/>'
        f'<text x="{lx+10}" y="{ly+34}" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">THIRD ANGLE PROJECTION</text>'
        f'<circle cx="{lx+32}" cy="{ly+60}" r="14" fill="none" stroke="#EBF4FF" stroke-width="1.1"/>'
        f'<circle cx="{lx+32}" cy="{ly+60}" r="7" fill="none" stroke="#EBF4FF" stroke-width="1.1"/>'
        f'<polygon points="{lx+60},{ly+53} {lx+94},{ly+46} {lx+94},{ly+74} {lx+60},{ly+67}" fill="none" stroke="#EBF4FF" stroke-width="1.1"/>'
        f'<text x="{lx+132}" y="{ly+37}" fill="#DCEEFF" font-size="8.0" font-family="DejaVu Sans,sans-serif">— VISIBLE</text>'
        f'<text x="{lx+132}" y="{ly+53}" fill="#DCEEFF" font-size="8.0" font-family="DejaVu Sans,sans-serif">-- HIDDEN</text>'
        f'<text x="{lx+132}" y="{ly+69}" fill="#DCEEFF" font-size="8.0" font-family="DejaVu Sans,sans-serif">-. CENTER</text>'
        f'<text x="{lx+132}" y="{ly+84}" fill="#EBF4FF" font-size="7.9" font-family="DejaVu Sans,sans-serif">▱ FLAT ⊥ PERP ⌖ POS</text>'
    )


STATIC_CHROME = _build_compact_chrome(1600, 1000)


def _overlay_for_family(fid: str, label: str, ul_name: str, anchors_path: Path, ul_path: Path) -> str:
    m, w, h = 26, 1600, 1000
    ix, iy, iw, ih = m, m, w - 2 * m, h - 2 * m
    if not anchors_path.exists():
        return f'<image href="../_archetypes/{ul_name}" x="240" y="180" width="1100" height="680" preserveAspectRatio="xMidYMid meet"/>'
    ad = json.loads(anchors_path.read_text(encoding="utf-8"))
    arx, ary = ad["res"]
    raw_a = ad["anchors"]
    ph = ih * 0.72
    pw = ph * (arx / ary)
    px = ix + (iw - pw) * 0.44
    py = iy + ih * 0.16
    sxp, syp = pw / arx, ph / ary
    mid_cx = px + pw * 0.50

    out = [f'<image href="../_archetypes/{ul_name}" x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" preserveAspectRatio="xMidYMid meet"/>']
    if fid.startswith("W"):
        keys = [("crown", "APEX / CROWN FEATURE", iy + ih * 0.29), ("mid", "PRIMARY STRUCTURE / SUB", iy + ih * 0.52), ("base", "BASE / GROUND DATUM", iy + ih * 0.71)]
    else:
        ck = "louver_ring" if (fid == "S01" and "louver_ring" in raw_a) else "top_cfrp"
        bk = "bbox_w_l" if (fid == "S01" and "bbox_w_l" in raw_a) else "base_collar"
        ml = "DPST KILL-SWITCH" if fid == "S01" else "CONTROL / INTERFACE"
        keys = [(ck, f"{label.upper()[:24]} CROWN", iy + ih * 0.30), ("kill_switch", ml, iy + ih * 0.52), (bk, "BASE / MOUNTING DATUM", iy + ih * 0.71)]

    placed = {"start": [], "end": []}
    for k, lbl, py_t in keys:
        if k not in raw_a:
            continue
        rx, ry = raw_a[k][0], raw_a[k][1]
        sx, sy = px + rx * sxp, py + ry * syp
        if not (ix + 20 <= sx <= ix + iw - 20 and iy + 20 <= sy <= iy + ih - 20):
            continue
        al = "end" if sx < mid_cx - 25 else "start"
        if "BASE" in lbl:
            al = "end" if sx <= mid_cx + 45 else "start"
        ty = py_t
        for oy in placed[al]:
            if abs(ty - oy) < 44:
                ty = oy + 46
        placed[al].append(ty)
        tx = ix + iw * (0.22 if al == "end" else 0.75)
        ex = tx + (18 if al == "end" else -18)
        xt = tx - 5 if al == "end" else tx + 5
        out.append(
            f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="3.4" fill="#FFFFFF" stroke="#0B2545" stroke-width="1.2"/>'
            f'<polyline points="{sx:.1f},{sy:.1f} {ex:.1f},{ty:.1f} {tx:.1f},{ty:.1f}" fill="none" stroke="#E4F2FF" stroke-width="1.15"/>'
            f'<text x="{xt:.1f}" y="{ty+3.5:.1f}" text-anchor="{al}" fill="#FFFFFF" font-size="9.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{html.escape(lbl)}</text>'
        )
    return "".join(out)


def _ww(s: str, max_c: int, max_l: int) -> list[str]:
    s = " ".join(s.split())
    if len(s) <= max_c:
        return [s]
    out: list[str] = []
    cur = ""
    for w in s.split(" "):
        cand = w if not cur else f"{cur} {w}"
        if len(cand) <= max_c:
            cur = cand
        else:
            if cur:
                out.append(cur)
            if len(out) >= max_l:
                out[-1] = out[-1][: max(0, max_c - 1)].rstrip(" ,;-—/") + "…"
                return out
            cur = w
    if cur:
        out.append(cur[: max(0, max_c - 1)].rstrip(" ,;-—/") + "…" if len(cur) > max_c else cur)
    return out


def _render_svg(sec_id: str, fid: str, cat: str, arch: str, name: str, mats: str, cond: str,
                wv: float, dv: float, hv: float, unit: str, density: float, cfg: str,
                data_src: str, overlay: str) -> str:
    esc = html.escape
    t_lines = _ww(name, 46, 1) if len(name) <= 46 else _ww(name, 58, 2)
    if len(t_lines) == 1:
        tsvg = f'<text x="1361" y="886" text-anchor="middle" fill="#FFFFFF" font-size="10.8" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[0])}</text>'
        sub_y = "901"
    else:
        tsvg = (
            f'<text x="1361" y="877" text-anchor="middle" fill="#FFFFFF" font-size="9.0" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[0])}</text>'
            f'<text x="1361" y="889" text-anchor="middle" fill="#FFFFFF" font-size="9.0" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[1])}</text>'
        )
        sub_y = "903"
    ml = _ww(f"3. MATERIALS: {mats}", 118, 2)
    m_svg = f'<text x="44" y="94" fill="#DCEEFF" font-size="8.3" font-family="DejaVu Sans,sans-serif">{esc(ml[0])}</text>'
    if len(ml) > 1:
        m_svg += f'<text x="56" y="106" fill="#DCEEFF" font-size="8.3" font-family="DejaVu Sans,sans-serif">{esc(ml[1])}</text>'
        n4, n5 = "120", "134"
    else:
        n4, n5 = "108", "122"
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1000" viewBox="0 0 1600 1000">'
        f'{STATIC_CHROME}{overlay}'
        f'<text x="44" y="48" fill="#FFFFFF" font-size="11" font-weight="700" font-family="DejaVu Sans,sans-serif">ENGINEERING TECHNICAL NOTES:</text>'
        f'<text x="44" y="66" fill="#DCEEFF" font-size="8.3" font-family="DejaVu Sans,sans-serif">1. SECTOR: {esc(sec_id)} ({esc(data_src)}) — {esc(fid)} {esc(cat)}.</text>'
        f'<text x="44" y="80" fill="#DCEEFF" font-size="8.3" font-family="DejaVu Sans,sans-serif">2. UNITS: {esc(unit)} · ARCHETYPE MASTER ({esc(arch.upper())}) · CONFIG: {esc(cfg)}.</text>'
        f'{m_svg}'
        f'<text x="44" y="{n4}" fill="#DCEEFF" font-size="8.3" font-family="DejaVu Sans,sans-serif">4. ZERO IMAGE_GEN — BLENDER 4.0 CYCLES MASTER + DETERMINISTIC CODE SVG.</text>'
        f'<text x="44" y="{n5}" fill="#DCEEFF" font-size="8.3" font-family="DejaVu Sans,sans-serif">5. CNSA 2.0 / CONCEPT NOTICE: DESIGN ALIGNMENT ONLY — VERIFY DFM BEFORE RELEASE.</text>'
        f'<rect x="986" y="40" width="576" height="124" fill="#081C36" fill-opacity="0.93" stroke="#DCEEFF" stroke-width="1.1"/>'
        f'<rect x="986" y="40" width="576" height="24" fill="#133863" stroke="#DCEEFF" stroke-width="0.9"/>'
        f'<text x="1274" y="56" text-anchor="middle" fill="#FFFFFF" font-size="10.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(sec_id)} — SECTOR SPECIFICATIONS</text>'
        f'<text x="996" y="82" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">ENVELOPE</text>'
        f'<text x="1082" y="82" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{wv} × {dv} × {hv} {esc(unit)} ({esc(arch)})</text>'
        f'<text x="996" y="102" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">CATEGORY</text>'
        f'<text x="1082" y="102" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{esc(_ww(cat, 72, 1)[0])}</text>'
        f'<text x="996" y="122" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">CONDITION / CFG</text>'
        f'<text x="1082" y="122" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{esc(_ww(f"{cond} · {cfg} · ρ={density} kg/m³", 72, 1)[0])}</text>'
        f'<text x="996" y="142" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">SOURCE</text>'
        f'<text x="1082" y="142" fill="#A8CFEF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{esc(data_src)} · OPO 2.5M UNIFIED CATALOG</text>'
        f'<rect x="1159" y="840" width="405" height="124" fill="#081C36" fill-opacity="0.96" stroke="#EBF4FF" stroke-width="1.4"/>'
        f'<rect x="1159" y="840" width="405" height="24" fill="#133863" stroke="#EBF4FF" stroke-width="0.9"/>'
        f'<text x="1361" y="856" text-anchor="middle" fill="#EBF4FF" font-size="9.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(sec_id)} — {esc(fid)} ({esc(arch.upper())})</text>'
        f'{tsvg}'
        f'<text x="1361" y="{sub_y}" text-anchor="middle" fill="#9FC7F0" font-size="8.1" font-family="DejaVu Sans,sans-serif">{esc(_ww(cat, 66, 1)[0])}</text>'
        f'<line x1="1159" y1="909" x2="1564" y2="909" stroke="#DCEEFF" stroke-width="0.9"/>'
        f'<text x="1167" y="922" fill="#A8CFEF" font-size="8.6" font-family="DejaVu Sans,sans-serif">DWG NO: <tspan fill="#FFFFFF" font-weight="700">OPO-{esc(fid)}-{esc(sec_id)}-BP01</tspan></text>'
        f'<text x="1492" y="922" fill="#A8CFEF" font-size="8.6" font-family="DejaVu Sans,sans-serif">REV: <tspan fill="#FFFFFF" font-weight="700">A</tspan></text>'
        f'<text x="1167" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">SCALE: <tspan fill="#FFFFFF">NTS</tspan></text>'
        f'<text x="1302" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">UNITS: <tspan fill="#FFFFFF">{esc(unit)}</tspan></text>'
        f'<text x="1437" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">SHEET: <tspan fill="#FFFFFF">BP01</tspan></text>'
        f'<text x="1167" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">DRAWN: <tspan fill="#FFFFFF">OPO 2.5M ENGINE</tspan></text>'
        f'<text x="1302" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">FAM: <tspan fill="#FFFFFF">{esc(fid)}</tspan></text>'
        f'<text x="1437" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">DATE: <tspan fill="#FFFFFF">2026-12-26</tspan></text>'
        f'</svg>'
    )


def _pack_world_family(args: tuple) -> tuple[str, int, int, float]:
    """Worker: writes 75,000 real uniquely-named SVG blueprints into packs/Wxx.zip."""
    fid, start_id, count, overlay = args
    t0 = time.perf_counter()
    info = wt.WORLD_FAMILIES[fid]
    cat = info["category"]
    arch = info["archetype"]
    zpath = PACK_DIR / f"{fid}.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for i in range(count):
            sec_id = f"SEC-{start_id + i:07d}"
            name, mats, cond, wv, dv, hv, unit, density, cfg = wt.synthesize_world_sector(fid, i)
            svg = _render_svg(sec_id, fid, cat, arch, name, mats, cond, wv, dv, hv, unit, density, cfg, "PROCEDURAL_UNIVERSE_V2", overlay)
            zf.writestr(f"{sec_id}_BP01.svg", svg)
    return (fid, count, zpath.stat().st_size, round(time.perf_counter() - t0, 2))


def _pack_opo_family(args: tuple) -> tuple[str, int, int, float]:
    """Worker: packs migrated 100K OPO hardware SVG blueprints into packs/Sxx.zip."""
    fid, rows, overlay = args
    t0 = time.perf_counter()
    zpath = PACK_DIR / f"{fid}.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for r in rows:
            sec_id, arch, name, pillar, swarm, tier, mats, wv, dv, hv, data_src, status = r
            svg = _render_svg(
                sec_id, fid, "OPO Hardware & Core Systems", arch, name, mats,
                f"{pillar} ({swarm})", wv, dv, hv, "mm", 4430.0,
                tier.split("(")[0].strip(), data_src, overlay
            )
            zf.writestr(f"{sec_id}_BP01.svg", svg)
    return (fid, len(rows), zpath.stat().st_size, round(time.perf_counter() - t0, 2))


def copy_all_archetypes() -> None:
    ARCH_DIR.mkdir(parents=True, exist_ok=True)
    # 25 OPO hardware masters from all_100k_blueprints
    src_a = SRC_100K_ROOT / "_archetypes"
    if src_a.exists():
        for p in src_a.iterdir():
            if p.is_file():
                shutil.copy2(p, ARCH_DIR / p.name)
    # W00..W32 already live in ARCH_DIR from render_universe.py


def main():
    t0 = time.perf_counter()
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    copy_all_archetypes()

    # Precompute overlays for all 57 families
    overlays: dict[str, str] = {}
    for i in range(1, 26):
        fid = f"S{i:02d}"
        anc = REPO / "media" / "code_cad_studio" / "domains_25" / "_raw" / fid / "anchors_C01.json"
        ul = ARCH_DIR / f"ul_{fid}.png"
        overlays[fid] = _overlay_for_family(fid, fid, f"ul_{fid}.png", anc, ul)
    for i in range(1, 33):
        fid = f"W{i:02d}"
        anc = OUT_ROOT / "_raw" / f"anchors_{fid}.json"
        ul = ARCH_DIR / f"ul_{fid}.png"
        overlays[fid] = _overlay_for_family(fid, wt.WORLD_FAMILIES[fid]["label"], f"ul_{fid}.png", anc, ul)

    # 1. Build unified 2,500,000-row SQLite DB
    print("[2.5M_FACTORY] Creating unified sectors_2p5m.db (100K OPO + 2.4M World)...", flush=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode=OFF")
    cur.execute("PRAGMA synchronous=OFF")
    cur.execute("PRAGMA cache_size=-200000")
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
        data_source TEXT,
        pack_rel_path TEXT,
        svg_member TEXT
      )
    """)

    fam_counts = Counter()
    cat_counts = Counter()
    src_counts = Counter()

    # Load all 100,000 existing OPO hardware sectors grouped by domain S01..S25
    src_conn = sqlite3.connect(str(SRC_100K_DB))
    opo_rows_by_fam: dict[str, list] = {f"S{i:02d}": [] for i in range(1, 26)}
    batch = []
    for r in src_conn.execute(
        "SELECT sector_id, domain_id, archetype, product_name, pillar, swarm, tier, materials, width_mm, depth_mm, height_mm, data_source, status FROM sectors ORDER BY sector_id"
    ):
        sec_id, dom_id, arch, name, pillar, swarm, tier, mats, wv, dv, hv, data_src, status = r
        opo_rows_by_fam[dom_id].append((sec_id, arch, name, pillar, swarm, tier, mats, wv, dv, hv, data_src, status))
        pillar_clean = re.sub(r"\s*\[anchor\s+S\d+\]", "", pillar or "", flags=re.I).strip()
        cfg = (tier or "Tier A").split("(")[0].strip()
        batch.append((sec_id, dom_id, "OPO Hardware & Core Systems", arch, name, mats, f"{pillar_clean} ({swarm})", wv, dv, hv, "mm", 4430.0, cfg, data_src, f"packs/{dom_id}.zip", f"{sec_id}_BP01.svg"))
        fam_counts[dom_id] += 1
        cat_counts["OPO Hardware & Core Systems"] += 1
        src_counts[data_src] += 1
    src_conn.close()
    cur.executemany("INSERT INTO sectors VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", batch)
    print(f"  -> Merged {len(batch):,} existing OPO hardware sectors (S01-S25).", flush=True)

    # Insert all 2,400,000 world sectors (W01-W32, 75,000 each) in 50K batches
    per_fam = 75_000
    next_id = 100_001
    world_jobs = []
    for i in range(1, 33):
        fid = f"W{i:02d}"
        info = wt.WORLD_FAMILIES[fid]
        cat = info["category"]
        arch = info["archetype"]
        world_jobs.append((fid, next_id, per_fam, overlays[fid]))
        rows_buf = []
        for local_i in range(per_fam):
            sec_id = f"SEC-{next_id + local_i:07d}"
            name, mats, cond, wv, dv, hv, unit, density, cfg = wt.synthesize_world_sector(fid, local_i)
            rows_buf.append((sec_id, fid, cat, arch, name, mats, cond, wv, dv, hv, unit, density, cfg, "PROCEDURAL_UNIVERSE_V2", f"packs/{fid}.zip", f"{sec_id}_BP01.svg"))
        cur.executemany("INSERT INTO sectors VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows_buf)
        fam_counts[fid] += per_fam
        cat_counts[cat] += per_fam
        src_counts["PROCEDURAL_UNIVERSE_V2"] += per_fam
        next_id += per_fam
        if i % 8 == 0:
            print(f"  -> DB progress: {100_000 + i * per_fam:,} / 2,500,000 rows inserted...", flush=True)

    print("[2.5M_FACTORY] Building SQLite indexes...", flush=True)
    cur.execute("CREATE INDEX idx_fam ON sectors(family_id)")
    cur.execute("CREATE INDEX idx_cat ON sectors(category)")
    cur.execute("CREATE INDEX idx_src ON sectors(data_source)")
    conn.commit()
    conn.close()
    db_dt = round(time.perf_counter() - t0, 2)
    print(f"  -> sectors_2p5m.db complete ({DB_PATH.stat().st_size / (1024*1024):.1f} MB in {db_dt}s).", flush=True)

    # 2. Write ALL 2,500,000 real individual SVG blueprints into 57 deflated ZIP shard archives (4 workers)
    print("[2.5M_FACTORY] Packing ALL 2,500,000 real SVG blueprints into 57 ZIP archives (4 workers)...", flush=True)
    t_pack = time.perf_counter()
    pack_stats = {}
    total_svgs = 0
    total_zip_bytes = 0
    opo_jobs = [(f"S{i:02d}", opo_rows_by_fam[f"S{i:02d}"], overlays[f"S{i:02d}"]) for i in range(1, 26)]

    with ProcessPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(_pack_opo_family, j) for j in opo_jobs] + [ex.submit(_pack_world_family, j) for j in world_jobs]
        done = 0
        for fu in as_completed(futs):
            fid, cnt, zbytes, secs = fu.result()
            pack_stats[fid] = {"svgs": cnt, "zip_mb": round(zbytes / (1024 * 1024), 2), "seconds": secs}
            total_svgs += cnt
            total_zip_bytes += zbytes
            done += 1
            if done % 10 == 0 or done == len(futs):
                print(f"  -> Packs done: {done}/{len(futs)} ({total_svgs:,} real SVGs packed, {total_zip_bytes/(1024*1024):.1f} MB)", flush=True)

    dt = round(time.perf_counter() - t0, 2)
    manifest = {
        "total_sectors": sum(fam_counts.values()),
        "total_svg_blueprints_packed": total_svgs,
        "total_families": len(fam_counts),
        "opo_hardware_families": 25,
        "world_universe_families": 32,
        "composite_diorama": "W00_C01.jpg + W00_BP01.jpg",
        "data_source_counts": dict(src_counts),
        "category_counts": dict(cat_counts.most_common()),
        "family_counts": dict(sorted(fam_counts.items())),
        "packs_total_mb": round(total_zip_bytes / (1024 * 1024), 2),
        "sqlite_db_mb": round(DB_PATH.stat().st_size / (1024 * 1024), 2),
        "db_build_seconds": db_dt,
        "pack_build_seconds": round(time.perf_counter() - t_pack, 2),
        "total_elapsed_seconds": dt,
        "sectors_per_second": round(total_svgs / max(0.01, dt), 1),
        "pack_stats": dict(sorted(pack_stats.items())),
        "output_root": str(OUT_ROOT),
    }
    (OUT_ROOT / "factory_2p5m_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("pack_stats", "family_counts")}, indent=2))


if __name__ == "__main__":
    main()
