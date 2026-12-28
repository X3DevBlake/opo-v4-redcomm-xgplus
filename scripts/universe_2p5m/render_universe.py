#!/usr/bin/env python3
"""Parallel batch renderer + cyclorama/blueprint compositor for W00 + W01..W32.

Runs 2 concurrent Blender 4.0 workers (2 threads each on 4 vCPU), composites
studio concept JPGs (`C01`), creates transparent Cycles+Freestyle underlays
(`ul_Wxx.png`), emits Prussian-navy #0B2545 SVG blueprints (`BP01`), and
rasterizes all 33 blueprint sheets via Playwright Chromium.
"""
from __future__ import annotations

import html
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT_ROOT = REPO / "media" / "universe_2p5m"
RAW_DIR = OUT_ROOT / "_raw"
MASTER_DIR = OUT_ROOT / "masters"
ARCH_DIR = OUT_ROOT / "_archetypes"

sys.path.insert(0, str(REPO / "scripts" / "cad_studio"))
sys.path.insert(0, str(HERE))
import blueprint_compositor as bc
import build_100k_factory as f100
import world_taxonomy as wt


def build_blueprint_svg(fid: str, title: str, cat: str, dims_txt: str, mat_txt: str,
                        ul_name: str, anchors_path: Path, ul_path: Path, out_svg: Path):
    static = f100.build_grid_template(1600, 1000)
    ad = json.loads(anchors_path.read_text())
    arx, ary = ad["res"]
    raw_a = ad["anchors"]
    m, w, h = 26, 1600, 1000
    ix, iy, iw, ih = m, m, w - 2 * m, h - 2 * m
    ph = ih * 0.72
    pw = ph * (arx / ary)
    px = ix + (iw - pw) * 0.44
    py = iy + ih * 0.16
    sxp, syp = pw / arx, ph / ary
    mid_cx = px + pw * 0.50

    overlay = [f'<image href="../_archetypes/{ul_name}" x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" preserveAspectRatio="xMidYMid meet"/>']
    placed = {"start": [], "end": []}
    for key, lbl, pref_y in [("crown", "APEX / CROWN FEATURE", iy + ih * 0.29), ("mid", "PRIMARY STRUCTURE / SUB", iy + ih * 0.52), ("base", "BASE / GROUND DATUM", iy + ih * 0.71)]:
        if key not in raw_a:
            continue
        rx, ry = f100._snap_to_opaque(ul_path, raw_a[key][0], raw_a[key][1]) if ul_path.exists() else raw_a[key]
        sx, sy = px + rx * sxp, py + ry * syp
        if not (ix + 20 <= sx <= ix + iw - 20 and iy + 20 <= sy <= iy + ih - 20):
            continue
        al = "end" if sx < mid_cx - 25 else "start"
        if key == "base":
            al = "end" if sx <= mid_cx + 45 else "start"
        ty = pref_y
        for oy in placed[al]:
            if abs(ty - oy) < 44:
                ty = oy + 46
        placed[al].append(ty)
        tx = ix + iw * (0.22 if al == "end" else 0.75)
        ex = tx + (18 if al == "end" else -18)
        xt = tx - 5 if al == "end" else tx + 5
        overlay.append(
            f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="3.4" fill="#FFFFFF" stroke="#0B2545" stroke-width="1.2"/>'
            f'<polyline points="{sx:.1f},{sy:.1f} {ex:.1f},{ty:.1f} {tx:.1f},{ty:.1f}" fill="none" stroke="#E4F2FF" stroke-width="1.15"/>'
            f'<text x="{xt:.1f}" y="{ty+3.5:.1f}" text-anchor="{al}" fill="#FFFFFF" font-size="9.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{lbl}</text>'
        )

    esc = html.escape
    m_lines = f100._ww(f"3. MATERIALS: {mat_txt}", 118, 2) if hasattr(f100, "_ww") else [f"3. MATERIALS: {mat_txt}"]
    # Inline wrap fallback so render_universe.py never depends on internal scope
    def _wrap_l(s: str, mc: int) -> list[str]:
        out, cur = [], ""
        for w in s.split():
            cand = w if not cur else f"{cur} {w}"
            if len(cand) <= mc:
                cur = cand
            else:
                if cur:
                    out.append(cur)
                cur = w
        if cur:
            out.append(cur)
        return out[:2]
    ml = _wrap_l(f"3. MATERIALS: {mat_txt}", 116)
    msvg = f'<text x="44" y="94" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">{esc(ml[0])}</text>'
    if len(ml) > 1:
        msvg += f'<text x="56" y="106" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">{esc(ml[1])}</text>'
        n4, n5 = "120", "134"
    else:
        n4, n5 = "108", "122"
    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1000" viewBox="0 0 1600 1000">'
        f'{static}{"".join(overlay)}'
        f'<text x="44" y="48" fill="#FFFFFF" font-size="11" font-weight="700" font-family="DejaVu Sans,sans-serif">ENGINEERING TECHNICAL NOTES:</text>'
        f'<text x="44" y="66" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">1. FAMILY: {esc(fid)} — {esc(cat)} (OPO 2.5M UNIFIED UNIVERSE).</text>'
        f'<text x="44" y="80" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">2. PROCEDURAL 3D GEOMETRY: BLENDER 4.0 CYCLES + FREESTYLE MASTER UNDERLAY.</text>'
        f'{msvg}'
        f'<text x="44" y="{n4}" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">4. ZERO IMAGE_GEN · DETERMINISTIC CODE ASSET · 75,000 UNIQUE SECTOR VARIANTS.</text>'
        f'<text x="44" y="{n5}" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">5. CONCEPT / MASTER TEMPLATE SHEET — VERIFY STRUCTURAL DFM BEFORE RELEASE.</text>'
        f'<rect x="986" y="40" width="576" height="108" fill="#081C36" fill-opacity="0.93" stroke="#DCEEFF" stroke-width="1.1"/>'
        f'<rect x="986" y="40" width="576" height="24" fill="#133863" stroke="#DCEEFF" stroke-width="0.9"/>'
        f'<text x="1274" y="56" text-anchor="middle" fill="#FFFFFF" font-size="10.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(fid)} — UNIVERSE FAMILY MASTER</text>'
        f'<text x="996" y="82" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">ENVELOPE</text>'
        f'<text x="1082" y="82" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{esc(dims_txt)}</text>'
        f'<text x="996" y="102" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">CATEGORY</text>'
        f'<text x="1082" y="102" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{esc(cat)}</text>'
        f'<text x="996" y="122" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">COVERAGE</text>'
        f'<text x="1082" y="122" fill="#A8CFEF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{"Composite Showcase (All Categories)" if fid == "W00" else "75,000 Unique Parametric Sectors Mapped"}</text>'
        f'<rect x="1159" y="840" width="405" height="124" fill="#081C36" fill-opacity="0.96" stroke="#EBF4FF" stroke-width="1.4"/>'
        f'<rect x="1159" y="840" width="405" height="24" fill="#133863" stroke="#EBF4FF" stroke-width="0.9"/>'
        f'<text x="1361" y="856" text-anchor="middle" fill="#EBF4FF" font-size="9.4" font-weight="700" font-family="DejaVu Sans,sans-serif">OPO UNIVERSE — {esc(fid)}</text>'
        f'<text x="1361" y="886" text-anchor="middle" fill="#FFFFFF" font-size="11.0" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(title)}</text>'
        f'<text x="1361" y="901" text-anchor="middle" fill="#9FC7F0" font-size="8.2" font-family="DejaVu Sans,sans-serif">{esc(cat)}</text>'
        f'<line x1="1159" y1="909" x2="1564" y2="909" stroke="#DCEEFF" stroke-width="0.9"/>'
        f'<text x="1167" y="922" fill="#A8CFEF" font-size="8.6" font-family="DejaVu Sans,sans-serif">DWG NO: <tspan fill="#FFFFFF" font-weight="700">OPO-UNI-{esc(fid)}-BP01</tspan></text>'
        f'<text x="1492" y="922" fill="#A8CFEF" font-size="8.6" font-family="DejaVu Sans,sans-serif">REV: <tspan fill="#FFFFFF" font-weight="700">A</tspan></text>'
        f'<text x="1167" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">SCALE: <tspan fill="#FFFFFF">NTS</tspan></text>'
        f'<text x="1302" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">ENGINE: <tspan fill="#FFFFFF">BLENDER 4.0</tspan></text>'
        f'<text x="1437" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">SHEET: <tspan fill="#FFFFFF">MASTER</tspan></text>'
        f'<text x="1167" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">DRAWN: <tspan fill="#FFFFFF">OPO 2.5M ENGINE</tspan></text>'
        f'<text x="1302" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">TOTAL: <tspan fill="#FFFFFF">2,500,000</tspan></text>'
        f'<text x="1437" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">DATE: <tspan fill="#FFFFFF">2026-12-26</tspan></text>'
        f'</svg>'
    )
    out_svg.write_text(svg, encoding="utf-8")


def run_blender_chunk(fids: list[str], res: str, samples: int, threads: int):
    cmd = [
        "blender", "--background", "--python-exit-code", "1",
        "--python", str(HERE / "blender_universe.py"), "--",
        "--fids", ",".join(fids), "--out", str(RAW_DIR),
        "--res", res, "--samples", str(samples), "--threads", str(threads),
    ]
    subprocess.run(cmd, check=True)


def main():
    t0 = time.perf_counter()
    for d in (RAW_DIR, MASTER_DIR, ARCH_DIR):
        d.mkdir(parents=True, exist_ok=True)

    fids = [f"W{i:02d}" for i in range(1, 33)]
    chunk_a, chunk_b = fids[:16], fids[16:]
    print(f"[RENDER_UNIVERSE] Rendering W00 Hero Diorama (1024x640 @ 16spp) + W01..W32 in 2 parallel workers...", flush=True)
    with ThreadPoolExecutor(max_workers=2) as ex:
        fa = ex.submit(run_blender_chunk, chunk_a, "800x500", 10, 2)
        fb = ex.submit(run_blender_chunk, chunk_b, "800x500", 10, 2)
        fa.result()
        fb.result()
    run_blender_chunk(["W00"], "1024x640", 16, 4)

    # Composite studio concepts + transparent underlays + Prussian-navy SVGs
    pairs = []
    all_fids = ["W00"] + fids
    for fid in all_fids:
        raw_p = RAW_DIR / f"raw_{fid}.png"
        line_p = RAW_DIR / f"lines_{fid}.png"
        anc_p = RAW_DIR / f"anchors_{fid}.json"
        ad = json.loads(anc_p.read_text())
        bg = ad.get("bg", "light")

        c01_p = ARCH_DIR / f"C01_{fid}.jpg"
        ul_p = ARCH_DIR / f"ul_{fid}.png"
        bc.composite_concept(raw_p, c01_p, bg_style=bg)
        bc.make_blueprint_underlay(raw_p, line_p, ul_p, opacity=0.58)
        # Also copy C01 into masters/ for easy browsing/upload
        (MASTER_DIR / f"{fid}_C01.jpg").write_bytes(c01_p.read_bytes())

        if fid == "W00":
            title, cat, dims_txt, mat_txt = (
                "Living World Diorama — All Systems Integrated",
                "Composite Showcase (Terrain + Air-Bridge + FX)",
                "680 × 540 × 380 m (Diorama Scale)",
                "Terrain, Water, Road, Bridge, Air-Bridge, eVTOL, Cars, Skyscraper, House, Trees, Fire, Cloud, Lightning",
            )
        else:
            info = wt.WORLD_FAMILIES[fid]
            bw, bd, bh = info["base_dims"]
            title = info["label"]
            cat = info["category"]
            dims_txt = f"{bw} × {bd} × {bh} {info['unit']} (base archetype: {info['archetype']})"
            mat_txt = " · ".join(info["materials"][:4])

        svg_p = MASTER_DIR / f"{fid}_BP01.svg"
        jpg_p = MASTER_DIR / f"{fid}_BP01.jpg"
        build_blueprint_svg(fid, title, cat, dims_txt, mat_txt, f"ul_{fid}.png", anc_p, ul_p, svg_p)
        pairs.append((svg_p, jpg_p))

    bc.rasterize_svgs_with_playwright(pairs, w=1600, h=1000)
    dt = time.perf_counter() - t0
    print(f"[RENDER_UNIVERSE] COMPLETE: 33 families (66 JPG plates + 33 SVGs + 33 underlays) in {dt:.1f}s!", flush=True)


if __name__ == "__main__":
    main()
