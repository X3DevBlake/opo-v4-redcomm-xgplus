#!/usr/bin/env python3
"""Parallel HD renderer & 1920x1200 Prussian-navy blueprint compositor for X00 + X01..X32."""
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
OUT_ROOT = REPO / "media" / "universe_5m"
RAW_DIR = OUT_ROOT / "_raw"
MASTER_DIR = OUT_ROOT / "masters"
ARCH_DIR = OUT_ROOT / "_archetypes"

sys.path.insert(0, str(REPO / "scripts" / "cad_studio"))
sys.path.insert(0, str(HERE))
import blueprint_compositor as bc
import build_100k_factory as f100
import wave2_taxonomy as wt2


def build_hd_chrome(w: int = 1920, h: int = 1200) -> str:
    """High-detail 1920x1200 Prussian-navy #0B2545 CAD frame with 24x15 pattern grid + dual ISO 128 Detail A/B."""
    m = 30
    ix, iy, iw, ih = m, m, w - 2 * m, h - 2 * m
    cw, ch = iw / 24.0, ih / 15.0
    cxm, cym = ix + iw * 0.5, iy + ih * 0.5
    lx, ly = ix + iw - 790, iy + ih - 126
    cols = "".join(
        f'<text x="{ix+(c+0.5)*cw:.1f}" y="{iy-10}" text-anchor="middle" fill="#C9E0F7" font-size="11">{c+1}</text>'
        f'<text x="{ix+(c+0.5)*cw:.1f}" y="{iy+ih+18}" text-anchor="middle" fill="#C9E0F7" font-size="11">{c+1}</text>'
        for c in range(24)
    )
    rows = "".join(
        f'<text x="{ix-14}" y="{iy+(r+0.5)*ch+4:.1f}" text-anchor="middle" fill="#C9E0F7" font-size="11">{chr(65+r)}</text>'
        f'<text x="{ix+iw+14}" y="{iy+(r+0.5)*ch+4:.1f}" text-anchor="middle" fill="#C9E0F7" font-size="11">{chr(65+r)}</text>'
        for r in range(15)
    )
    return (
        f'<defs>'
        f'<radialGradient id="g" cx="46%" cy="50%" r="70%"><stop offset="0%" stop-color="#143A68"/><stop offset="60%" stop-color="#0B2545"/><stop offset="100%" stop-color="#06162B"/></radialGradient>'
        f'<pattern id="gr" x="{ix}" y="{iy}" width="{cw*2:.3f}" height="{ch*2:.3f}" patternUnits="userSpaceOnUse">'
        f'<path d="M{cw:.3f},0 V{ch*2:.3f} M0,{ch:.3f} H{cw*2:.3f}" stroke="#6898C8" stroke-width="0.6" stroke-opacity="0.11" fill="none"/>'
        f'<path d="M0,0 V{ch*2:.3f} M0,0 H{cw*2:.3f}" stroke="#6898C8" stroke-width="0.7" stroke-opacity="0.26" fill="none"/>'
        f'</pattern>'
        f'<pattern id="ht" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="#9FC7F0" stroke-width="0.9" stroke-opacity="0.68"/></pattern>'
        f'</defs>'
        f'<rect width="{w}" height="{h}" fill="url(#g)"/>'
        f'<rect x="{ix}" y="{iy}" width="{iw}" height="{ih}" fill="url(#gr)"/>'
        f'<g font-family="DejaVu Sans,sans-serif">{cols}{rows}</g>'
        f'<rect x="{ix}" y="{iy}" width="{iw}" height="{ih}" fill="none" stroke="#EBF4FF" stroke-width="2.0"/>'
        f'<rect x="{ix-20}" y="{iy-20}" width="{iw+40}" height="{ih+40}" fill="none" stroke="#9FC7F0" stroke-width="1.0"/>'
        f'<polygon points="{cxm-8},{iy-1} {cxm+8},{iy-1} {cxm},{iy+10}" fill="#EBF4FF"/>'
        f'<polygon points="{cxm-8},{iy+ih+1} {cxm+8},{iy+ih+1} {cxm},{iy+ih-10}" fill="#EBF4FF"/>'
        f'<polygon points="{ix-1},{cym-8} {ix-1},{cym+8} {ix+10},{cym}" fill="#EBF4FF"/>'
        f'<polygon points="{ix+iw+1},{cym-8} {ix+iw+1},{cym+8} {ix+iw-10},{cym}" fill="#EBF4FF"/>'
        # Detail A (Wall/Section Hatch) + Detail B (Surface Roughness / Profile)
        f'<rect x="{ix+30}" y="{iy+ih-222}" width="218" height="172" fill="#081C36" stroke="#7BA6D4" stroke-width="0.9"/>'
        f'<rect x="{ix+66}" y="{iy+ih-164}" width="146" height="20" fill="url(#ht)" stroke="#EBF4FF" stroke-width="1.3"/>'
        f'<rect x="{ix+84}" y="{iy+ih-144}" width="110" height="26" fill="#0F2E54" stroke="#8EC5FC" stroke-width="1.2"/>'
        f'<rect x="{ix+66}" y="{iy+ih-118}" width="146" height="16" fill="url(#ht)" stroke="#EBF4FF" stroke-width="1.3"/>'
        f'<text x="{ix+139}" y="{iy+ih-74}" text-anchor="middle" fill="#EBF4FF" font-size="10.2" font-weight="700" font-family="DejaVu Sans,sans-serif">DETAIL A — SECTION</text>'
        f'<text x="{ix+139}" y="{iy+ih-59}" text-anchor="middle" fill="#9FC7F0" font-size="8.8" font-family="DejaVu Sans,sans-serif">SCALE 2:1 · ISO 128 HATCH</text>'
        f'<rect x="{ix+262}" y="{iy+ih-172}" width="194" height="122" fill="#081C36" stroke="#7BA6D4" stroke-width="0.9"/>'
        f'<path d="M{ix+282},{iy+ih-112} l16,-16 16,16 16,-16 16,16 16,-16 16,16 16,-16 16,16" fill="none" stroke="#58A6FF" stroke-width="1.6"/>'
        f'<line x1="{ix+280}" y1="{iy+ih-92}" x2="{ix+438}" y2="{iy+ih-92}" stroke="#EBF4FF" stroke-width="0.9" stroke-dasharray="4 3"/>'
        f'<text x="{ix+359}" y="{iy+ih-72}" text-anchor="middle" fill="#EBF4FF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">DETAIL B — PROFILE</text>'
        f'<text x="{ix+359}" y="{iy+ih-58}" text-anchor="middle" fill="#9FC7F0" font-size="8.5" font-family="DejaVu Sans,sans-serif">GD&amp;T: ▱ 0.05 | ⊥ 0.08 | A B</text>'
        # Legend Box
        f'<rect x="{lx}" y="{ly}" width="268" height="110" fill="#081C36" fill-opacity="0.94" stroke="#DCEEFF" stroke-width="1.2"/>'
        f'<text x="{lx+134}" y="{ly+17}" text-anchor="middle" fill="#FFFFFF" font-size="10" font-weight="700" font-family="DejaVu Sans,sans-serif">LEGEND / SYMBOLS (HD)</text>'
        f'<line x1="{lx}" y1="{ly+23}" x2="{lx+268}" y2="{ly+23}" stroke="#7FA8D1" stroke-width="0.9"/>'
        f'<text x="{lx+12}" y="{ly+40}" fill="#DCEEFF" font-size="8.8" font-family="DejaVu Sans,sans-serif">THIRD ANGLE PROJECTION</text>'
        f'<circle cx="{lx+36}" cy="{ly+72}" r="16" fill="none" stroke="#EBF4FF" stroke-width="1.2"/>'
        f'<circle cx="{lx+36}" cy="{ly+72}" r="8" fill="none" stroke="#EBF4FF" stroke-width="1.2"/>'
        f'<polygon points="{lx+68},{ly+64} {lx+106},{ly+56} {lx+106},{ly+88} {lx+68},{ly+80}" fill="none" stroke="#EBF4FF" stroke-width="1.2"/>'
        f'<text x="{lx+142}" y="{ly+42}" fill="#DCEEFF" font-size="8.8" font-family="DejaVu Sans,sans-serif">— VISIBLE EDGE</text>'
        f'<text x="{lx+142}" y="{ly+60}" fill="#DCEEFF" font-size="8.8" font-family="DejaVu Sans,sans-serif">-- HIDDEN LINE</text>'
        f'<text x="{lx+142}" y="{ly+78}" fill="#DCEEFF" font-size="8.8" font-family="DejaVu Sans,sans-serif">-. CENTER AXIS</text>'
        f'<text x="{lx+142}" y="{ly+96}" fill="#EBF4FF" font-size="8.6" font-family="DejaVu Sans,sans-serif">▱ FLAT ⊥ PERP ⌖ POS</text>'
    )


def _wrap(s: str, max_c: int, max_l: int) -> list[str]:
    out, cur = [], ""
    for w in " ".join(s.split()).split(" "):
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


def build_hd_master_svg(fid: str, title: str, cat: str, dims_txt: str, std_txt: str, finish_txt: str,
                        temp_txt: str, rating_txt: str, ul_name: str, anchors_path: Path, ul_path: Path, out_svg: Path):
    w, h, m = 1920, 1200, 30
    ix, iy, iw, ih = m, m, w - 2 * m, h - 2 * m
    static = build_hd_chrome(w, h)
    ad = json.loads(anchors_path.read_text())
    arx, ary = ad["res"]
    raw_a = ad["anchors"]
    ph = ih * 0.72
    pw = ph * (arx / ary)
    px = ix + (iw - pw) * 0.44
    py = iy + ih * 0.16
    sxp, syp = pw / arx, ph / ary
    mid_cx = px + pw * 0.50

    overlay = [f'<image href="../_archetypes/{ul_name}" x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" preserveAspectRatio="xMidYMid meet"/>']
    placed = {"start": [], "end": []}
    for key, lbl, pref_y in [("crown", "APEX / CROWN ASSEMBLY", iy + ih * 0.28), ("mid", "PRIMARY HIGH-DETAIL SUB", iy + ih * 0.51), ("base", "BASE / DATUM INTERFACE", iy + ih * 0.70)]:
        if key not in raw_a:
            continue
        rx, ry = f100._snap_to_opaque(ul_path, raw_a[key][0], raw_a[key][1]) if ul_path.exists() else raw_a[key]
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
        overlay.append(
            f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="3.8" fill="#FFFFFF" stroke="#0B2545" stroke-width="1.3"/>'
            f'<polyline points="{sx:.1f},{sy:.1f} {ex:.1f},{ty:.1f} {tx:.1f},{ty:.1f}" fill="none" stroke="#E4F2FF" stroke-width="1.25"/>'
            f'<text x="{xt:.1f}" y="{ty+4:.1f}" text-anchor="{al}" fill="#FFFFFF" font-size="10.8" font-weight="700" font-family="DejaVu Sans,sans-serif">{lbl}</text>'
        )

    esc = html.escape
    ml = _wrap(f"3. SPEC / FINISH: {std_txt} · {finish_txt} · {temp_txt}", 120, 2)
    msvg = f'<text x="50" y="110" fill="#DCEEFF" font-size="9.6" font-family="DejaVu Sans,sans-serif">{esc(ml[0])}</text>'
    if len(ml) > 1:
        msvg += f'<text x="64" y="124" fill="#DCEEFF" font-size="9.6" font-family="DejaVu Sans,sans-serif">{esc(ml[1])}</text>'
        n4, n5 = "140", "156"
    else:
        n4, n5 = "126", "142"

    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'{static}{"".join(overlay)}'
        f'<text x="50" y="56" fill="#FFFFFF" font-size="13" font-weight="700" font-family="DejaVu Sans,sans-serif">HIGH-DETAIL ENGINEERING NOTES (1920×1200 HD):</text>'
        f'<text x="50" y="76" fill="#DCEEFF" font-size="9.6" font-family="DejaVu Sans,sans-serif">1. WAVE 2 FAMILY: {esc(fid)} — {esc(cat)} (OPO 5,000,000 UNIFIED UNIVERSE).</text>'
        f'<text x="50" y="93" fill="#DCEEFF" font-size="9.6" font-family="DejaVu Sans,sans-serif">2. 3D MASTER: BLENDER 4.0 CYCLES ({arx}×{ary} HD) + FREESTYLE CAD EDGE PASS.</text>'
        f'{msvg}'
        f'<text x="50" y="{n4}" fill="#DCEEFF" font-size="9.6" font-family="DejaVu Sans,sans-serif">4. ZERO IMAGE_GEN · DETERMINISTIC CODE · 78,125 UNIQUE HD SECTORS IN FAMILY.</text>'
        f'<text x="50" y="{n5}" fill="#DCEEFF" font-size="9.6" font-family="DejaVu Sans,sans-serif">5. CNSA 2.0 / CONCEPT NOTICE: DESIGN ALIGNMENT ONLY — VERIFY DFM BEFORE RELEASE.</text>'
        f'<rect x="1180" y="48" width="692" height="148" fill="#081C36" fill-opacity="0.94" stroke="#DCEEFF" stroke-width="1.2"/>'
        f'<rect x="1180" y="48" width="692" height="28" fill="#133863" stroke="#DCEEFF" stroke-width="1.0"/>'
        f'<text x="1526" y="67" text-anchor="middle" fill="#FFFFFF" font-size="12" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(fid)} — HIGH-DETAIL FAMILY SPECIFICATIONS</text>'
        f'<text x="1194" y="96" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">ENVELOPE</text>'
        f'<text x="1310" y="96" fill="#DCEEFF" font-size="9.3" font-family="DejaVu Sans,sans-serif">{esc(dims_txt)}</text>'
        f'<text x="1194" y="118" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">STANDARD</text>'
        f'<text x="1310" y="118" fill="#DCEEFF" font-size="9.3" font-family="DejaVu Sans,sans-serif">{esc(std_txt)}</text>'
        f'<text x="1194" y="140" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">FINISH / TEMP</text>'
        f'<text x="1310" y="140" fill="#DCEEFF" font-size="9.3" font-family="DejaVu Sans,sans-serif">{esc(_wrap(f"{finish_txt} · {temp_txt}", 82, 1)[0])}</text>'
        f'<text x="1194" y="162" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">RATING</text>'
        f'<text x="1310" y="162" fill="#A8CFEF" font-size="9.3" font-family="DejaVu Sans,sans-serif">{esc(rating_txt)}</text>'
        f'<text x="1194" y="184" fill="#FFFFFF" font-size="9.5" font-weight="700" font-family="DejaVu Sans,sans-serif">COVERAGE</text>'
        f'<text x="1310" y="184" fill="#58A6FF" font-size="9.3" font-family="DejaVu Sans,sans-serif">{"Composite Mega-City Showcase" if fid=="X00" else "78,125 Unique HD Parametric Sectors"}</text>'
        f'<rect x="1386" y="1006" width="486" height="148" fill="#081C36" fill-opacity="0.96" stroke="#EBF4FF" stroke-width="1.6"/>'
        f'<rect x="1386" y="1006" width="486" height="28" fill="#133863" stroke="#EBF4FF" stroke-width="1.0"/>'
        f'<text x="1629" y="1025" text-anchor="middle" fill="#EBF4FF" font-size="11" font-weight="700" font-family="DejaVu Sans,sans-serif">OPO 5M UNIVERSE HD — {esc(fid)}</text>'
        f'<text x="1629" y="1060" text-anchor="middle" fill="#FFFFFF" font-size="13.2" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(title)}</text>'
        f'<text x="1629" y="1079" text-anchor="middle" fill="#9FC7F0" font-size="9.6" font-family="DejaVu Sans,sans-serif">{esc(cat)}</text>'
        f'<line x1="1386" y1="1089" x2="1872" y2="1089" stroke="#DCEEFF" stroke-width="1.0"/>'
        f'<text x="1398" y="1107" fill="#A8CFEF" font-size="9.8" font-family="DejaVu Sans,sans-serif">DWG NO: <tspan fill="#FFFFFF" font-weight="700">OPO-5M-{esc(fid)}-HD-BP01</tspan></text>'
        f'<text x="1788" y="1107" fill="#A8CFEF" font-size="9.8" font-family="DejaVu Sans,sans-serif">REV: <tspan fill="#FFFFFF" font-weight="700">B-HD</tspan></text>'
        f'<text x="1398" y="1127" fill="#A8CFEF" font-size="9.4" font-family="DejaVu Sans,sans-serif">RES: <tspan fill="#FFFFFF">1920×1200</tspan></text>'
        f'<text x="1558" y="1127" fill="#A8CFEF" font-size="9.4" font-family="DejaVu Sans,sans-serif">ENGINE: <tspan fill="#FFFFFF">BLENDER 4.0</tspan></text>'
        f'<text x="1728" y="1127" fill="#A8CFEF" font-size="9.4" font-family="DejaVu Sans,sans-serif">SHEET: <tspan fill="#FFFFFF">HD MASTER</tspan></text>'
        f'<text x="1398" y="1146" fill="#A8CFEF" font-size="9.0" font-family="DejaVu Sans,sans-serif">DRAWN: <tspan fill="#FFFFFF">OPO 5M HD ENGINE</tspan></text>'
        f'<text x="1558" y="1146" fill="#A8CFEF" font-size="9.0" font-family="DejaVu Sans,sans-serif">TOTAL: <tspan fill="#FFFFFF">5,000,000</tspan></text>'
        f'<text x="1728" y="1146" fill="#A8CFEF" font-size="9.0" font-family="DejaVu Sans,sans-serif">DATE: <tspan fill="#FFFFFF">2026-12-26</tspan></text>'
        f'</svg>'
    )
    out_svg.write_text(svg, encoding="utf-8")


def run_chunk(fids: list[str], res: str, samples: int, threads: int):
    cmd = [
        "blender", "--background", "--python-exit-code", "1",
        "--python", str(HERE / "blender_wave2_hd.py"), "--",
        "--fids", ",".join(fids), "--out", str(RAW_DIR),
        "--res", res, "--samples", str(samples), "--threads", str(threads),
    ]
    subprocess.run(cmd, check=True)


def main():
    t0 = time.perf_counter()
    for d in (RAW_DIR, MASTER_DIR, ARCH_DIR):
        d.mkdir(parents=True, exist_ok=True)
    fids = [f"X{i:02d}" for i in range(1, 33)]
    print("[RENDER_WAVE2_HD] Rendering X01..X32 at 1024x640 @ 18 spp (2 workers) + X00 at 1280x800 @ 24 spp...", flush=True)
    with ThreadPoolExecutor(max_workers=2) as ex:
        fa = ex.submit(run_chunk, fids[:16], "1024x640", 18, 2)
        fb = ex.submit(run_chunk, fids[16:], "1024x640", 18, 2)
        fa.result()
        fb.result()
    run_chunk(["X00"], "1280x800", 24, 4)

    pairs = []
    for fid in ["X00"] + fids:
        raw_p = RAW_DIR / f"raw_{fid}.png"
        line_p = RAW_DIR / f"lines_{fid}.png"
        anc_p = RAW_DIR / f"anchors_{fid}.json"
        bg = json.loads(anc_p.read_text()).get("bg", "light")
        c01_p = ARCH_DIR / f"C01_{fid}.jpg"
        ul_p = ARCH_DIR / f"ul_{fid}.png"
        bc.composite_concept(raw_p, c01_p, bg_style=bg)
        bc.make_blueprint_underlay(raw_p, line_p, ul_p, opacity=0.60)
        (MASTER_DIR / f"{fid}_C01.jpg").write_bytes(c01_p.read_bytes())

        if fid == "X00":
            title, cat, dims_txt, std_t, fin_t, tmp_t, rat_t = (
                "Mega-City HD Showcase — All Wave 2 Systems",
                "Composite HD Showcase (Port + Maglev + Fusion + Volcano + Aurora)",
                "820 × 620 × 440 m (Showcase Scale)",
                "OPO-HD-2026 · Unified 5M Showcase",
                "PBR Multi-Shader + Freestyle 1.25px",
                "-180 to +1180 °C (multi-zone)",
                "5,000,000 Sectors · 89 Families",
            )
        else:
            info = wt2.WAVE2_FAMILIES[fid]
            bw, bd, bh = info["base_dims"]
            title, cat = info["label"], info["category"]
            dims_txt = f"{bw} × {bd} × {bh} {info['unit']} ({info['archetype']})"
            std_t, fin_t, tmp_t, rat_t = info["std"], info["finish"], info["temp"], info["rating"]

        svg_p = MASTER_DIR / f"{fid}_BP01.svg"
        jpg_p = MASTER_DIR / f"{fid}_BP01.jpg"
        build_hd_master_svg(fid, title, cat, dims_txt, std_t, fin_t, tmp_t, rat_t, f"ul_{fid}.png", anc_p, ul_p, svg_p)
        pairs.append((svg_p, jpg_p))

    bc.rasterize_svgs_with_playwright(pairs, w=1920, h=1200)
    print(f"[RENDER_WAVE2_HD] COMPLETE: 33 HD families (66 JPGs + 33 1920x1200 SVGs) in {time.perf_counter()-t0:.1f}s!", flush=True)


if __name__ == "__main__":
    main()
