#!/usr/bin/env python3
"""OPO 100K Blueprint Factory — generates all 100,000 individual Prussian-navy SVG blueprints
and an indexed SQLite catalog on CPU in seconds (zero GPU, zero image_gen).

Combines:
  - All 50,000 REAL named sectors exported from OPO_50K_Sectors_Vol01..Vol10 Google Sheets
    (tagged data_source = 'DRIVE_CATALOG_V01')
  - 50,000 queued 100K expansion slots SEC-50001..SEC-100000 across S01-S25
    (tagged data_source = 'QUEUED_SLOT_100K')
  - Our 25 real ray-traced Blender 4.0 Cycles + Freestyle master underlays (_archetypes/ul_Sxx.png)
    and exact projected 3D anchor coordinates (domains_25/_raw/Sxx/anchors_C01.json)
"""
from __future__ import annotations

import csv
import glob
import hashlib
import html
import json
import re
import shutil
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DOM_ROOT = REPO / "media" / "code_cad_studio" / "domains_25"
OUT_ROOT = REPO / "media" / "code_cad_studio" / "all_100k_blueprints"

sys.path.insert(0, str(HERE))
import sector_xlsx_parser as sxp

# Map Drive parent_pillar text + product keywords -> master Blender archetype domain (S01-S25)
DOMAIN_INFO = {
    "S01": ("neural_cube", "Compute / Silicon / Quantum"),
    "S02": ("rack_enclosure", "Networking / Comms / Space"),
    "S03": ("outdoor_cabinet", "Energy / Grid / Storage"),
    "S04": ("wafer_chamber", "Materials / Metamaterials / Nanotech"),
    "S05": ("sensor_pod", "Nanotech / Surface Eng / Chemistry"),
    "S06": ("trifold_phone", "Flagship Consumer / Edge Hardware"),
    "S07": ("headset", "Wearables / Audio / Optics / XR"),
    "S08": ("laptop", "Flagship Consumer / Edge Electronics"),
    "S09": ("optical_rig", "Optics / Displays / Cameras"),
    "S10": ("smartwatch", "Wearables / Smart Eyewear / Haptics"),
    "S11": ("bio_capsule", "Non-Clinical Bio / Micro-Nodes R&D"),
    "S12": ("aero_sedan", "Ground Mobility"),
    "S13": ("aero_pod", "Rail, Transit & Ground Pods"),
    "S14": ("marine_hull", "Marine / Surface Boats / PWC"),
    "S15": ("subsea_auv", "Subsea / Pressure Hulls"),
    "S16": ("drone", "Atmospheric & Multi-Domain Flight"),
    "S17": ("orbital_craft", "Orbital & Hover-Craft R&D"),
    "S18": ("utility_tower", "Civil / Smart Infrastructure"),
    "S19": ("smart_habitat", "Smart Buildings / Habitats"),
    "S20": ("cnc_gantry", "Manufacturing / CNC / Tooling"),
    "S21": ("water_unit", "Agri / Water / Env Tech"),
    "S22": ("smart_appliance", "Smart Home / Appliances / HVAC"),
    "S23": ("rack_enclosure", "Defensive Security / RF Audit"),
    "S24": ("agv_pallet", "Logistics / Packaging / AMR"),
    "S25": ("metrology_bench", "Lab / Metrology / ESD / Edu"),
}


PILLAR_TO_DOMAIN = {
    "P01": "S01", "P02": "S09", "P03": "S02", "P04": "S03", "P05": "S04",
    "P06": "S05", "P07": "S08", "P08": "S09", "P09": "S10", "P10": "S06",
    "P11": "S11", "P12": "S11", "P13": "S12", "P14": "S13", "P15": "S14",
    "P16": "S15", "P17": "S16", "P18": "S17", "P19": "S18", "P20": "S19",
    "P21": "S20", "P22": "S21", "P23": "S22", "P24": "S23", "P25": "S24",
    "P26": "S25",
}


def map_sector_to_domain(name: str, pillar: str, legacy_id: str) -> str:
    if re.match(r"^S(0[1-9]|1\d|2[0-5])$", legacy_id or ""):
        return legacy_id
    m_anc = re.search(r"\[anchor\s+(S(?:0[1-9]|1\d|2[0-5]))\]", pillar or "", re.I)
    if m_anc:
        return m_anc.group(1).upper()
    m_pil = re.match(r"^(P(?:0[1-9]|1\d|2[0-6]))\b", (pillar or "").strip())
    nl = (name or "").lower()
    if m_pil:
        pcode = m_pil.group(1)
        # Safe sub-archetype refinements inside broad consumer/HVAC/wearable pillars
        if pcode == "P07":
            if any(k in nl for k in ["phone", "handset", "trifold", "smartphone", "foldable"]):
                return "S06"
            if any(k in nl for k in ["headset", "headphone", "earbud", "audio", "glasses", "xr "]):
                return "S07"
            if any(k in nl for k in ["watch", "ring", "wrist", "band"]):
                return "S10"
        elif pcode == "P09":
            if any(k in nl for k in ["headset", "headphone", "earbud", "spatial audio", "hmd", "visor"]):
                return "S07"
        elif pcode == "P20":
            if any(k in nl for k in ["hydronic", "heat pump", "hvac", "valve", "ventilator", "dehumidif", "air purifier", "chiller", "furnace", "boiler"]):
                return "S22"
        elif pcode == "P19":
            if any(k in nl for k in ["water", "filtration", "desalin", "ro ", "membrane", "irrigation", "hydroponic"]):
                return "S21"
        elif pcode == "P10":
            if any(k in nl for k in ["gantry", "cnc", "mill", "lathe", "actuator", "spindle"]):
                return "S20"
            if any(k in nl for k in ["amr", "agv", "pallet", "forklift", "warehouse"]):
                return "S24"
        return PILLAR_TO_DOMAIN[pcode]
    # Fallback keyword matching only when pillar code is absent
    txt = f"{name} {pillar}".lower()
    if any(k in txt for k in ["inverter", "charger", "battery", "grid", "energy", "bess", "transformer"]):
        return "S03"
    if any(k in txt for k in ["drone", "uav", "quadcopter", "vtol", "aircraft"]):
        return "S16"
    if any(k in txt for k in ["orbital", "spacecraft", "satellite", "hover"]):
        return "S17"
    if any(k in txt for k in ["subsea", "underwater", "hadal", "auv", "pressure hull"]):
        return "S15"
    if any(k in txt for k in ["marine", "boat", "vessel", "catamaran", "pwc"]):
        return "S14"
    if any(k in txt for k in ["rail", "transit", "shuttle", "autonomous pod"]):
        return "S13"
    if any(k in txt for k in ["sedan", "vehicle", "ground mobility", "ev chassis"]):
        return "S12"
    if any(k in txt for k in ["phone", "trifold", "handset", "smartphone"]):
        return "S06"
    if any(k in txt for k in ["laptop", "notebook", "workstation", "ultrabook"]):
        return "S08"
    if any(k in txt for k in ["watch", "chrono", "wrist"]):
        return "S10"
    if any(k in txt for k in ["headset", "headphone", "earbud", "audio", "xr", "vr"]):
        return "S07"
    if any(k in txt for k in ["camera", "lens", "cinema", "display", "photonics", "laser"]):
        return "S09"
    if any(k in txt for k in ["bio", "organ", "ectogenesis", "medical"]):
        return "S11"
    if any(k in txt for k in ["wafer", "metamaterial", "crystal", "semiconductor"]):
        return "S04"
    if any(k in txt for k in ["nanotech", "surface", "coating", "chem", "sensor", "catalyst"]):
        return "S05"
    if any(k in txt for k in ["hydronic", "hvac", "heat pump", "ventilator", "appliance"]):
        return "S22"
    if any(k in txt for k in ["water", "agri", "filtration", "irrigation", "hydroponic"]):
        return "S21"
    if any(k in txt for k in ["tower", "mast", "substation", "civil", "utility"]):
        return "S18"
    if any(k in txt for k in ["building", "habitat", "facade", "curtain-wall"]):
        return "S19"
    if any(k in txt for k in ["cnc", "foundry", "mill", "lathe", "additive", "tooling", "gantry"]):
        return "S20"
    if any(k in txt for k in ["security", "rf audit", "crypto", "firewall"]):
        return "S23"
    if any(k in txt for k in ["logistics", "pallet", "amr", "agv", "warehouse", "packaging"]):
        return "S24"
    if any(k in txt for k in ["metrology", "lab", "esd", "calibrat", "oscilloscope"]):
        return "S25"
    if any(k in txt for k in ["telecom", "router", "switch", "network", "scion", "rack", "qkd"]):
        return "S02"
    return "S01"


def build_grid_template(w: int = 1600, h: int = 1000) -> str:
    """Precompute the shared Prussian-navy #0B2545 24x13 grid, border, center marks & legend."""
    m = 26
    ix, iy, iw, ih = m, m, w - 2 * m, h - 2 * m
    cols, rows = 24, 13
    cw, ch = iw / cols, ih / rows
    parts = [
        f'<defs>'
        f'<radialGradient id="g" cx="46%" cy="50%" r="68%"><stop offset="0%" stop-color="#143A68"/><stop offset="60%" stop-color="#0B2545"/><stop offset="100%" stop-color="#071930"/></radialGradient>'
        f'<pattern id="ht" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="#9FC7F0" stroke-width="0.9" stroke-opacity="0.65"/></pattern>'
        f'</defs>',
        f'<rect width="{w}" height="{h}" fill="url(#g)"/>',
    ]
    for c in range(cols + 1):
        gx = ix + c * cw
        op = "0.24" if c % 2 == 0 else "0.10"
        parts.append(f'<line x1="{gx:.1f}" y1="{iy}" x2="{gx:.1f}" y2="{iy+ih}" stroke="#6898C8" stroke-width="0.6" stroke-opacity="{op}"/>')
        if c < cols:
            lx = gx + cw * 0.5
            parts.append(f'<text x="{lx:.1f}" y="{iy-8}" text-anchor="middle" fill="#C9E0F7" font-size="10" font-family="DejaVu Sans,sans-serif">{c+1}</text>')
            parts.append(f'<text x="{lx:.1f}" y="{iy+ih+16}" text-anchor="middle" fill="#C9E0F7" font-size="10" font-family="DejaVu Sans,sans-serif">{c+1}</text>')
    for r in range(rows + 1):
        gy = iy + r * ch
        op = "0.24" if r % 2 == 0 else "0.10"
        parts.append(f'<line x1="{ix}" y1="{gy:.1f}" x2="{ix+iw}" y2="{gy:.1f}" stroke="#6898C8" stroke-width="0.6" stroke-opacity="{op}"/>')
        if r < rows:
            cl = chr(65 + r)
            ly = gy + ch * 0.5 + 3
            parts.append(f'<text x="{ix-12}" y="{ly:.1f}" text-anchor="middle" fill="#C9E0F7" font-size="10" font-family="DejaVu Sans,sans-serif">{cl}</text>')
            parts.append(f'<text x="{ix+iw+12}" y="{ly:.1f}" text-anchor="middle" fill="#C9E0F7" font-size="10" font-family="DejaVu Sans,sans-serif">{cl}</text>')
    cxm, cym = ix + iw * 0.5, iy + ih * 0.5
    parts.append(
        f'<rect x="{ix}" y="{iy}" width="{iw}" height="{ih}" fill="none" stroke="#EBF4FF" stroke-width="1.8"/>'
        f'<rect x="{ix-18}" y="{iy-18}" width="{iw+36}" height="{ih+36}" fill="none" stroke="#9FC7F0" stroke-width="0.9"/>'
        f'<polygon points="{cxm-7},{iy-1} {cxm+7},{iy-1} {cxm},{iy+9}" fill="#EBF4FF"/>'
        f'<polygon points="{cxm-7},{iy+ih+1} {cxm+7},{iy+ih+1} {cxm},{iy+ih-9}" fill="#EBF4FF"/>'
        f'<polygon points="{ix-1},{cym-7} {ix-1},{cym+7} {ix+9},{cym}" fill="#EBF4FF"/>'
        f'<polygon points="{ix+iw+1},{cym-7} {ix+iw+1},{cym+7} {ix+iw-9},{cym}" fill="#EBF4FF"/>'
    )
    # Detail A inset + Legend box (static across sheets)
    lx, ly = ix + iw - 665, iy + ih - 104
    parts.append(
        f'<rect x="{ix+30}" y="{iy+ih-206}" width="204" height="156" fill="#081C36" stroke="#7BA6D4" stroke-width="0.8"/>'
        f'<rect x="{ix+64}" y="{iy+ih-154}" width="136" height="18" fill="url(#ht)" stroke="#EBF4FF" stroke-width="1.2"/>'
        f'<rect x="{ix+80}" y="{iy+ih-136}" width="104" height="22" fill="#0F2E54" stroke="#8EC5FC" stroke-width="1.1"/>'
        f'<rect x="{ix+64}" y="{iy+ih-114}" width="136" height="14" fill="url(#ht)" stroke="#EBF4FF" stroke-width="1.2"/>'
        f'<text x="{ix+132}" y="{iy+ih-32}" text-anchor="middle" fill="#EBF4FF" font-size="9.6" font-weight="700" font-family="DejaVu Sans,sans-serif">DETAIL A — WALL SECTION</text>'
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
    return "".join(parts)


def _snap_to_opaque(img_path: Path, rx: float, ry: float, search_r: int = 75) -> tuple[float, float]:
    """Snap projected anchor point onto nearest non-transparent pixel of ul_Sxx.png so dots never float."""
    try:
        from PIL import Image
        im = Image.open(img_path).convert("RGBA")
        w, h = im.size
        px = im.load()
        ix, iy = max(0, min(w - 1, int(round(rx)))), max(0, min(h - 1, int(round(ry))))
        if px[ix, iy][3] > 60:
            return (rx, ry)
        for r in range(2, search_r, 3):
            best = None
            for dy in (-r, 0, r):
                for dx in (-r, 0, r):
                    nx, ny = ix + dx, iy + dy
                    if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] > 100:
                        best = (float(nx), float(ny))
                        break
                if best:
                    return best
    except Exception:
        pass
    return (rx, ry)


def make_domain_overlay(sid: str, arch: str, anchors_path: Path, w: int = 1600, h: int = 1000) -> str:
    """Precompute shared underlay <image> placement + clean non-crossing leader polylines per domain S01..S25."""
    m = 26
    ix, iy, iw, ih = m, m, w - 2 * m, h - 2 * m
    adata = json.loads(anchors_path.read_text(encoding="utf-8"))
    arx, ary = adata["res"]
    raw_a = adata["anchors"]
    ph = ih * 0.72
    pw = ph * (arx / ary)
    px = ix + (iw - pw) * 0.44
    py = iy + ih * 0.16
    sxp, syp = pw / arx, ph / ary
    ul_path = OUT_ROOT / "_archetypes" / f"ul_{sid}.png"

    def pt_raw(k: str):
        if k not in raw_a:
            return None
        rx, ry = raw_a[k][0], raw_a[k][1]
        if ul_path.exists():
            rx, ry = _snap_to_opaque(ul_path, rx, ry)
        return (px + rx * sxp, py + ry * syp)

    # Choose lowest-front anchor for base datum (avoid S01 base_collar which sits near kill_switch)
    base_key = "base_collar"
    if sid == "S01" and "bbox_w_l" in raw_a:
        base_key = "bbox_w_l"
    elif "bbox_w_l" in raw_a and "base_collar" in raw_a and raw_a["bbox_w_l"][1] > raw_a["base_collar"][1] + 25:
        base_key = "bbox_w_l"

    mid_lbl = (
        "DPST KILL-SWITCH"
        if sid == "S01"
        else ("CONTROL / SERVICE PORT" if sid in ("S02", "S03", "S18", "S19", "S20", "S21", "S22", "S23", "S24", "S25") else "SUBSYSTEM / INTERFACE")
    )
    crown_key = "louver_ring" if (sid == "S01" and "louver_ring" in raw_a) else "top_cfrp"

    mid_cx = px + pw * 0.50
    lines = [f'<image href="../../_archetypes/ul_{sid}.png" x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" preserveAspectRatio="xMidYMid meet"/>']

    placed_ys = {"start": [], "end": []}
    for key, pref_al, pref_ty, lbl in [
        (crown_key, "start", iy + ih * 0.30, f"{arch.upper().replace('_',' ')} CROWN"),
        ("kill_switch", "start", iy + ih * 0.52, mid_lbl),
        (base_key, "end", iy + ih * 0.71, "BASE / MOUNTING DATUM"),
    ]:
        p = pt_raw(key)
        if not p or not (ix + 20 <= p[0] <= ix + iw - 20 and iy + 20 <= p[1] <= iy + ih - 20):
            continue
        # Auto-route to the closer side so leader lines never cut across the product body
        al = "end" if p[0] < mid_cx - 28 else ("start" if p[0] > mid_cx + 28 else pref_al)
        if key == crown_key:
            al = "start" if p[0] >= mid_cx - 60 else "end"
        if key == base_key:
            al = "end" if p[0] <= mid_cx + 45 else "start"
        ty = pref_ty
        # Avoid vertical label collision on the same side
        for oy in placed_ys[al]:
            if abs(ty - oy) < 42:
                ty = oy + 46
        placed_ys[al].append(ty)
        tx = ix + iw * (0.23 if al == "end" else 0.75)
        # Elbow sits BETWEEN anchor and text label (never past tx into text!)
        ex = tx + (18 if al == "end" else -18)
        xt = tx - 5 if al == "end" else tx + 5
        lines.append(
            f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="3.4" fill="#FFFFFF" stroke="#0B2545" stroke-width="1.2"/>'
            f'<polyline points="{p[0]:.1f},{p[1]:.1f} {ex:.1f},{ty:.1f} {tx:.1f},{ty:.1f}" fill="none" stroke="#E4F2FF" stroke-width="1.15"/>'
            f'<text x="{xt:.1f}" y="{ty+3.5:.1f}" text-anchor="{al}" fill="#FFFFFF" font-size="9.6" font-weight="700" font-family="DejaVu Sans,sans-serif">{lbl}</text>'
        )
    return "".join(lines)


def copy_master_archetypes() -> None:
    arch_dir = OUT_ROOT / "_archetypes"
    arch_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, 26):
        sid = f"S{i:02d}"
        ul_src = DOM_ROOT / "_raw" / sid / f"ul_{sid}.png"
        if ul_src.exists():
            shutil.copy2(ul_src, arch_dir / f"ul_{sid}.png")
        arch, _ = DOMAIN_INFO[sid]
        c_src = DOM_ROOT / "plates" / f"OPO-{sid}_{arch}_C01.jpg"
        if c_src.exists():
            shutil.copy2(c_src, arch_dir / f"C01_{sid}.jpg")


def run_factory(vol_dir: Path, target_total: int = 100_000, write_svgs: bool = True) -> dict:
    t0 = time.perf_counter()
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    bp_root = OUT_ROOT / "blueprints"
    for i in range(1, 26):
        (bp_root / f"S{i:02d}").mkdir(parents=True, exist_ok=True)

    copy_master_archetypes()
    static_chrome = build_grid_template(1600, 1000)
    domain_overlays = {
        f"S{i:02d}": make_domain_overlay(
            f"S{i:02d}",
            DOMAIN_INFO[f"S{i:02d}"][0],
            DOM_ROOT / "_raw" / f"S{i:02d}" / "anchors_C01.json",
        )
        for i in range(1, 26)
    }

    # SQLite catalog for instant search/filtering across all 100K sectors
    db_path = OUT_ROOT / "sectors_100k.db"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode=OFF")
    cur.execute("PRAGMA synchronous=OFF")
    cur.execute("""
      CREATE TABLE sectors (
        sector_id TEXT PRIMARY KEY,
        domain_id TEXT,
        archetype TEXT,
        product_name TEXT,
        pillar TEXT,
        swarm TEXT,
        tier TEXT,
        materials TEXT,
        width_mm REAL,
        depth_mm REAL,
        height_mm REAL,
        data_source TEXT,
        status TEXT,
        svg_rel_path TEXT,
        concept_rel_path TEXT
      )
    """)

    dom_counts = Counter()
    arch_counts = Counter()
    src_counts = Counter()
    db_rows = []
    svg_count = 0
    svg_bytes = 0

    def emit_sector(sec_id, name, pillar, swarm, tier, mats, dom_id, data_src, status):
        nonlocal svg_count, svg_bytes
        arch, dom_label = DOMAIN_INFO[dom_id]
        dims = sxp._deterministic_dims(arch, f"{sec_id}:{name}")
        w_mm, d_mm, h_mm = dims["width"], dims["depth"], dims["height"]
        dom_counts[dom_id] += 1
        arch_counts[arch] += 1
        src_counts[data_src] += 1
        svg_rel = f"blueprints/{dom_id}/{sec_id}_BP01.svg"
        c_rel = f"_archetypes/C01_{dom_id}.jpg"
        db_rows.append((sec_id, dom_id, arch, name, pillar, swarm, tier, mats, w_mm, d_mm, h_mm, data_src, status, svg_rel, c_rel))

        if write_svgs:
            esc = html.escape
            # Word-safe wrap helper (zero mid-word cuts)
            def _ww(s: str, max_c: int, max_l: int) -> list[str]:
                s = " ".join(s.split())
                if len(s) <= max_c:
                    return [s]
                words = s.split(" ")
                out: list[str] = []
                cur = ""
                for w in words:
                    cand = w if not cur else f"{cur} {w}"
                    if len(cand) <= max_c:
                        cur = cand
                    else:
                        if cur:
                            out.append(cur)
                        if len(out) >= max_l:
                            out[-1] = (out[-1][: max(0, max_c - 1)].rstrip(" ,;-—/") + "…")
                            return out
                        cur = w
                if cur:
                    if len(cur) > max_c:
                        cur = cur[: max(0, max_c - 1)].rstrip(" ,;-—/") + "…"
                    out.append(cur)
                return out

            t_lines = _ww(name, 46, 1) if len(name) <= 46 else _ww(name, 56, 2)
            if len(t_lines) == 1:
                title_svg = f'<text x="1361" y="886" text-anchor="middle" fill="#FFFFFF" font-size="11.0" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[0])}</text>'
                sub_y = "901"
            else:
                title_svg = (
                    f'<text x="1361" y="877" text-anchor="middle" fill="#FFFFFF" font-size="9.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[0])}</text>'
                    f'<text x="1361" y="889" text-anchor="middle" fill="#FFFFFF" font-size="9.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(t_lines[1])}</text>'
                )
                sub_y = "903"

            tier_clean = tier.split("(")[0].strip()
            pillar_clean = re.sub(r"\s*\[anchor\s+S\d+\]", "", pillar, flags=re.I).strip()
            sub_lines = _ww(f"{pillar_clean} · {tier_clean}", 74, 1)
            sub_short = esc(sub_lines[0])

            m_lines = _ww(f"3. MATERIALS: {mats}", 118, 2)
            n_mat_svg = f'<text x="44" y="94" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">{esc(m_lines[0])}</text>'
            if len(m_lines) > 1:
                n_mat_svg += f'<text x="56" y="106" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">{esc(m_lines[1])}</text>'
                n4_y, n5_y = "120", "134"
            else:
                n4_y, n5_y = "108", "122"

            pil_spec = esc(_ww(pillar_clean, 78, 1)[0])
            tier_spec = esc(_ww(f"{swarm} · {tier}", 78, 1)[0])
            stat_spec = esc(_ww(f"{status} · {data_src} · 12+12+1 SLOT", 78, 1)[0])
            swarm_short = esc(swarm)

            svg = (
                f'<?xml version="1.0" encoding="UTF-8"?>'
                f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1000" viewBox="0 0 1600 1000">'
                f'{static_chrome}'
                f'{domain_overlays[dom_id]}'
                f'<text x="44" y="48" fill="#FFFFFF" font-size="11" font-weight="700" font-family="DejaVu Sans,sans-serif">ENGINEERING TECHNICAL NOTES:</text>'
                f'<text x="44" y="66" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">1. SECTOR: {esc(sec_id)} ({esc(data_src)}) — {esc(dom_id)} {esc(dom_label)}.</text>'
                f'<text x="44" y="80" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">2. ALL DIMENSIONS IN mm; ARCHETYPE MASTER ({esc(arch.upper())}) + UNIQUE VECTOR SHEET.</text>'
                f'{n_mat_svg}'
                f'<text x="44" y="{n4_y}" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">4. ZERO IMAGE_GEN — BLENDER 4.0 CYCLES MASTER + DETERMINISTIC SVG.</text>'
                f'<text x="44" y="{n5_y}" fill="#DCEEFF" font-size="8.4" font-family="DejaVu Sans,sans-serif">5. CNSA 2.0 / CONCEPT NOTICE: DESIGN ALIGNMENT ONLY — VERIFY DFM BEFORE RELEASE.</text>'
                f'<rect x="986" y="40" width="576" height="124" fill="#081C36" fill-opacity="0.93" stroke="#DCEEFF" stroke-width="1.1"/>'
                f'<rect x="986" y="40" width="576" height="24" fill="#133863" stroke="#DCEEFF" stroke-width="0.9"/>'
                f'<text x="1274" y="56" text-anchor="middle" fill="#FFFFFF" font-size="10.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(sec_id)} — SECTOR SPECIFICATIONS</text>'
                f'<text x="996" y="82" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">ENVELOPE</text>'
                f'<text x="1082" y="82" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{w_mm} × {d_mm} × {h_mm} mm ({esc(arch)})</text>'
                f'<text x="996" y="102" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">PILLAR</text>'
                f'<text x="1082" y="102" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{pil_spec}</text>'
                f'<text x="996" y="122" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">OWNER / TIER</text>'
                f'<text x="1082" y="122" fill="#DCEEFF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{tier_spec}</text>'
                f'<text x="996" y="142" fill="#FFFFFF" font-size="8.4" font-weight="700" font-family="DejaVu Sans,sans-serif">STATUS</text>'
                f'<text x="1082" y="142" fill="#A8CFEF" font-size="8.1" font-family="DejaVu Sans,sans-serif">{stat_spec}</text>'
                f'<rect x="1159" y="840" width="405" height="124" fill="#081C36" fill-opacity="0.96" stroke="#EBF4FF" stroke-width="1.4"/>'
                f'<rect x="1159" y="840" width="405" height="24" fill="#133863" stroke="#EBF4FF" stroke-width="0.9"/>'
                f'<text x="1361" y="856" text-anchor="middle" fill="#EBF4FF" font-size="9.4" font-weight="700" font-family="DejaVu Sans,sans-serif">{esc(sec_id)} — {esc(dom_id)} ({esc(arch.upper())})</text>'
                f'{title_svg}'
                f'<text x="1361" y="{sub_y}" text-anchor="middle" fill="#9FC7F0" font-size="8.1" font-family="DejaVu Sans,sans-serif">{sub_short}</text>'
                f'<line x1="1159" y1="909" x2="1564" y2="909" stroke="#DCEEFF" stroke-width="0.9"/>'
                f'<text x="1167" y="922" fill="#A8CFEF" font-size="8.6" font-family="DejaVu Sans,sans-serif">DWG NO: <tspan fill="#FFFFFF" font-weight="700">OPO-{esc(dom_id)}-{esc(sec_id)}-BP01</tspan></text>'
                f'<text x="1492" y="922" fill="#A8CFEF" font-size="8.6" font-family="DejaVu Sans,sans-serif">REV: <tspan fill="#FFFFFF" font-weight="700">A</tspan></text>'
                f'<text x="1167" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">SCALE: <tspan fill="#FFFFFF">NTS</tspan></text>'
                f'<text x="1302" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">UNITS: <tspan fill="#FFFFFF">METRIC (mm)</tspan></text>'
                f'<text x="1437" y="940" fill="#A8CFEF" font-size="8.3" font-family="DejaVu Sans,sans-serif">SHEET: <tspan fill="#FFFFFF">BP01 / 12</tspan></text>'
                f'<text x="1167" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">DRAWN: <tspan fill="#FFFFFF">OPO 100K FACTORY</tspan></text>'
                f'<text x="1302" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">SWARM: <tspan fill="#FFFFFF">{swarm_short}</tspan></text>'
                f'<text x="1437" y="958" fill="#A8CFEF" font-size="8.0" font-family="DejaVu Sans,sans-serif">DATE: <tspan fill="#FFFFFF">2026-12-26</tspan></text>'
                f'</svg>'
            )
            out_p = OUT_ROOT / svg_rel
            out_p.write_text(svg, encoding="utf-8")
            svg_count += 1
            svg_bytes += len(svg.encode("utf-8"))

    # 1. Ingest all 50,000 REAL Drive sectors from Vol01..Vol10 CSVs
    print("[100K_FACTORY] Ingesting Vol01..Vol10 real Drive sector sheets...", flush=True)
    for csv_p in sorted(glob.glob(str(vol_dir / "vol*.csv"))):
        with open(csv_p, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                sec_id = (r.get("sector_id") or "").strip()
                if not sec_id:
                    continue
                name = (r.get("product_sector_name") or "").strip() or sec_id
                pillar = (r.get("parent_pillar") or "").strip()
                swarm = (r.get("assigned_swarm") or "Swarm").strip()
                tier = (r.get("tier_80_15_5") or "Tier A").strip()
                mats = (r.get("terrestrial_tech_and_materials") or "Ti-6Al-4V / CFRP").strip()
                status = (r.get("round_v01_status") or "queued_v01").strip()
                dom_id = map_sector_to_domain(name, pillar, (r.get("legacy_id") or "").strip())
                emit_sector(sec_id, name, pillar, swarm, tier, mats, dom_id, "DRIVE_CATALOG_V01", status)
        print(f"  -> {Path(csv_p).name} done ({svg_count:,} SVGs)", flush=True)

    # 2. Materialize remaining 50,000 queued expansion slots SEC-50001..SEC-100000 balanced across S01..S25
    existing_n = len(db_rows)
    if existing_n < target_total:
        print(f"[100K_FACTORY] Generating {target_total - existing_n:,} queued 100K expansion slots...", flush=True)
        for idx in range(existing_n + 1, target_total + 1):
            dom_id = f"S{((idx - 1) % 25) + 1:02d}"
            arch, dom_label = DOMAIN_INFO[dom_id]
            tier = "Tier A — Build-First Core (80%)" if dom_id in ("S01", "S02", "S03", "S08", "S09", "S10") else (
                "Tier B — Supporting Modules & Mfg (15%)" if dom_id in ("S04", "S05", "S06", "S07", "S20", "S24", "S25") else "Tier C — Long-Horizon R&D (5%)"
            )
            swarm = f"Swarm {((idx - 1) % 10) + 1:02d}"
            sec_id = f"SEC-{idx:05d}"
            name = f"{dom_label} — Queued Variant #{idx}"
            emit_sector(sec_id, name, dom_label, swarm, tier, "Ti-6Al-4V / 3K Forged CFRP / Navy #0B2545", dom_id, "QUEUED_SLOT_100K", "queued_100k_slot")
            if idx % 10000 == 0:
                print(f"  -> {idx:,} / {target_total:,} SVGs written", flush=True)

    cur.executemany("INSERT INTO sectors VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", db_rows)
    cur.execute("CREATE INDEX idx_dom ON sectors(domain_id)")
    cur.execute("CREATE INDEX idx_arch ON sectors(archetype)")
    cur.execute("CREATE INDEX idx_src ON sectors(data_source)")
    conn.commit()
    conn.close()

    dt = time.perf_counter() - t0
    manifest = {
        "total_sectors": len(db_rows),
        "total_svg_blueprints_written": svg_count,
        "svg_total_mb": round(svg_bytes / (1024 * 1024), 1),
        "sqlite_db_mb": round(db_path.stat().st_size / (1024 * 1024), 2),
        "elapsed_seconds": round(dt, 2),
        "sectors_per_second": round(len(db_rows) / max(0.01, dt), 1),
        "data_source_counts": dict(src_counts),
        "archetype_counts": dict(arch_counts.most_common()),
        "domain_counts": dict(sorted(dom_counts.items())),
        "output_root": str(OUT_ROOT),
    }
    (OUT_ROOT / "factory_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return manifest


if __name__ == "__main__":
    vdir = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/bfb606f4-72d3-40e9-af0b-b4e3c56cc6ff/scratch/vol_csvs")
    run_factory(vdir, target_total=100_000, write_svgs=True)
