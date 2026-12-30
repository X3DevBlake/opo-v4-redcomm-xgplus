#!/usr/bin/env python3
"""Zero-dependency parser for OPO 100K sector Excel (.xlsx), CSV, and JSON catalogs.

Converts real Drive sector workbooks (e.g., SEC-01865_RevA_BOM_AVL.xlsx) or the
OPO_100K_Unified_Summary_Rollup_v2 CSV into normalized parametric CAD Studio specs.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List


_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_xlsx_sheets(xlsx_path: Path) -> Dict[str, List[List[str]]]:
    """Read all worksheets from an .xlsx file using Python stdlib only."""
    sheets: Dict[str, List[List[str]]] = {}
    with zipfile.ZipFile(xlsx_path, "r") as z:
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", _NS):
                shared_strings.append("".join(t.text or "" for t in si.findall(".//m:t", _NS)))

        # Map workbook sheet names when present
        sheet_names: List[str] = []
        if "xl/workbook.xml" in z.namelist():
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            sheet_names = [s.attrib.get("name", f"sheet{i+1}") for i, s in enumerate(wb.findall(".//m:sheets/m:sheet", _NS))]

        sheet_files = sorted(
            n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)
        )
        for idx, sfile in enumerate(sheet_files):
            name = sheet_names[idx] if idx < len(sheet_names) else Path(sfile).stem
            root = ET.fromstring(z.read(sfile))
            rows_out: List[List[str]] = []
            for row in root.findall(".//m:sheetData/m:row", _NS):
                vals: List[str] = []
                for cell in row.findall("m:c", _NS):
                    ctype = cell.attrib.get("t")
                    v = cell.find("m:v", _NS)
                    isel = cell.find(".//m:t", _NS)
                    if ctype == "s" and v is not None and v.text is not None:
                        vals.append(shared_strings[int(v.text)].strip())
                    elif ctype == "inlineStr" and isel is not None:
                        vals.append((isel.text or "").strip())
                    elif v is not None and v.text is not None:
                        vals.append(v.text.strip())
                    else:
                        vals.append("")
                if any(vals):
                    rows_out.append(vals)
            sheets[name] = rows_out
    return sheets


DOMAIN_ARCHETYPE_MAP = {
    "S01": "neural_cube",
    "S02": "rack_enclosure",
    "S03": "outdoor_cabinet",
    "S04": "wafer_chamber",
    "S05": "sensor_pod",
    "S06": "trifold_phone",
    "S07": "headset",
    "S08": "laptop",
    "S09": "optical_rig",
    "S10": "smartwatch",
    "S11": "bio_capsule",
    "S12": "aero_sedan",
    "S13": "aero_pod",
    "S14": "marine_hull",
    "S15": "subsea_auv",
    "S16": "drone",
    "S17": "orbital_craft",
    "S18": "utility_tower",
    "S19": "smart_habitat",
    "S20": "cnc_gantry",
    "S21": "water_unit",
    "S22": "smart_appliance",
    "S23": "rack_enclosure",
    "S24": "agv_pallet",
    "S25": "metrology_bench",
}


def _choose_archetype(text: str, sector_id: str | None = None) -> str:
    if sector_id and sector_id in DOMAIN_ARCHETYPE_MAP:
        return DOMAIN_ARCHETYPE_MAP[sector_id]
    low = text.lower()
    if any(k in low for k in ["drone", "quad", "uav", "flight", "rotor"]):
        return "drone"
    if any(k in low for k in ["cabinet", "inverter", "charger", "depot", "grid", "pad-mount", "bess", "transformer"]):
        return "outdoor_cabinet"
    if any(k in low for k in ["laptop", "notebook"]):
        return "laptop"
    if any(k in low for k in ["phone", "trifold", "slate", "fold"]):
        return "trifold_phone"
    if any(k in low for k in ["watch", "chrono", "wearable"]):
        return "smartwatch"
    if any(k in low for k in ["headset", "headphone", "audio", "vr", "xr"]):
        return "headset"
    if any(k in low for k in ["camera", "cinema", "optics", "lens"]):
        return "optical_rig"
    if any(k in low for k in ["rack", "2u", "4u", "switch", "server", "router", "qkd", "blade"]):
        return "rack_enclosure"
    if any(k in low for k in ["subsea", "auv", "underwater"]):
        return "subsea_auv"
    if any(k in low for k in ["marine", "boat", "catamaran", "hull", "pwc"]):
        return "marine_hull"
    if any(k in low for k in ["sensor", "pod", "capsule", "bio", "node", "beacon", "probe"]):
        return "sensor_pod"
    return "neural_cube"


def _deterministic_dims(archetype: str, seed_key: str) -> Dict[str, Any]:
    h = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:8], 16)
    jitter = ((h % 100) / 100.0) - 0.5
    presets = {
        "outdoor_cabinet": {"width": round(900 + jitter * 120, 1), "depth": round(680 + jitter * 80, 1), "height": round(1650 + jitter * 180, 1), "wall_thickness": 3.0, "corner_radius": 16.0, "base_collar_height": 110.0},
        "rack_enclosure":  {"width": 482.6, "depth": round(420 + jitter * 60, 1), "height": 88.9 if "S23" in seed_key else 177.8, "wall_thickness": 2.0, "corner_radius": 4.0, "base_collar_height": 8.0},
        "sensor_pod":      {"width": round(96 + jitter * 24, 1), "depth": round(96 + jitter * 24, 1), "height": round(140 + jitter * 40, 1), "wall_thickness": 4.0, "corner_radius": 38.0, "base_collar_height": 16.0},
        "drone":           {"width": 460.0, "depth": 460.0, "height": 148.0, "wall_thickness": 2.2, "corner_radius": 12.0, "base_collar_height": 8.0},
        "trifold_phone":   {"width": 234.0, "depth": 158.0, "height": 6.4, "wall_thickness": 1.2, "corner_radius": 10.0, "base_collar_height": 1.5},
        "headset":         {"width": 192.0, "depth": 108.0, "height": 208.0, "wall_thickness": 2.6, "corner_radius": 18.0, "base_collar_height": 6.0},
        "laptop":          {"width": 318.0, "depth": 224.0, "height": 17.8, "wall_thickness": 2.0, "corner_radius": 12.0, "base_collar_height": 3.0},
        "optical_rig":     {"width": 164.0, "depth": 248.0, "height": 142.0, "wall_thickness": 3.0, "corner_radius": 10.0, "base_collar_height": 8.0},
        "smartwatch":      {"width": 46.0, "depth": 50.0, "height": 12.8, "wall_thickness": 2.0, "corner_radius": 10.0, "base_collar_height": 2.0},
        "wafer_chamber":   {"width": 320.0, "depth": 320.0, "height": 160.0, "wall_thickness": 4.0, "corner_radius": 18.0, "base_collar_height": 24.0},
        "bio_capsule":     {"width": 128.0, "depth": 128.0, "height": 220.0, "wall_thickness": 3.5, "corner_radius": 44.0, "base_collar_height": 18.0},
        "aero_sedan":      {"width": 1940.0, "depth": 4820.0, "height": 1340.0, "wall_thickness": 3.0, "corner_radius": 120.0, "base_collar_height": 145.0},
        "aero_pod":        {"width": 1820.0, "depth": 3600.0, "height": 2150.0, "wall_thickness": 3.0, "corner_radius": 180.0, "base_collar_height": 180.0},
        "marine_hull":     {"width": 1650.0, "depth": 3400.0, "height": 980.0, "wall_thickness": 4.0, "corner_radius": 80.0, "base_collar_height": 120.0},
        "subsea_auv":      {"width": 420.0, "depth": 2200.0, "height": 420.0, "wall_thickness": 12.0, "corner_radius": 180.0, "base_collar_height": 40.0},
        "orbital_craft":   {"width": 2400.0, "depth": 2400.0, "height": 840.0, "wall_thickness": 6.0, "corner_radius": 240.0, "base_collar_height": 120.0},
        "utility_tower":   {"width": 920.0, "depth": 920.0, "height": 4200.0, "wall_thickness": 4.0, "corner_radius": 24.0, "base_collar_height": 220.0},
        "smart_habitat":   {"width": 4800.0, "depth": 3600.0, "height": 3200.0, "wall_thickness": 8.0, "corner_radius": 20.0, "base_collar_height": 240.0},
        "cnc_gantry":      {"width": 780.0, "depth": 680.0, "height": 860.0, "wall_thickness": 8.0, "corner_radius": 14.0, "base_collar_height": 65.0},
        "water_unit":      {"width": 960.0, "depth": 640.0, "height": 1320.0, "wall_thickness": 3.5, "corner_radius": 16.0, "base_collar_height": 80.0},
        "smart_appliance": {"width": 360.0, "depth": 340.0, "height": 1180.0, "wall_thickness": 2.8, "corner_radius": 24.0, "base_collar_height": 50.0},
        "agv_pallet":      {"width": 740.0, "depth": 1060.0, "height": 260.0, "wall_thickness": 3.5, "corner_radius": 42.0, "base_collar_height": 42.0},
        "metrology_bench": {"width": 620.0, "depth": 480.0, "height": 420.0, "wall_thickness": 18.0, "corner_radius": 8.0, "base_collar_height": 36.0},
        "neural_cube":     {"width": 188.0, "depth": 188.0, "height": 92.0, "wall_thickness": 3.2, "corner_radius": 18.0, "base_collar_height": 12.0, "base_collar_inset": 3.5, "top_plate_thickness": 4.0, "louver_outer_dia": 148.0, "louver_inner_dia": 118.0, "louver_count": 120, "foot_height": 2.5},
    }
    return presets.get(archetype, presets["neural_cube"])


def sector_spec_from_xlsx(xlsx_path: Path, forced_archetype: str | None = None) -> Dict[str, Any]:
    """Convert a real SEC-XXXXX BOM/AVL Excel workbook into a CAD Studio spec dict."""
    sheets = read_xlsx_sheets(xlsx_path)
    sheet_names = list(sheets.keys())
    primary = sheets[sheet_names[0]] if sheet_names else []
    title_line = primary[0][0] if primary and primary[0] else xlsx_path.stem
    meta_line = primary[1][0] if len(primary) > 1 and primary[1] else ""

    m_sec = re.search(r"(SEC-\d+)", title_line + " " + xlsx_path.name)
    device_id = m_sec.group(1) if m_sec else xlsx_path.stem.upper()
    parts = [p.strip() for p in re.split(r"[—|]", title_line) if p.strip()]
    product_name = parts[1] if len(parts) > 1 else title_line
    product_name = re.sub(r"\s*\([^)]*$", "", product_name).strip()
    if len(product_name) > 54:
        product_name = product_name[:54].rsplit(" ", 1)[0].rstrip(",;:-")

    bom_rows: List[List[str]] = []
    if len(primary) > 3:
        for row in primary[3:]:
            if not row or not row[0].startswith("BOM"):
                continue
            line_id = row[0]
            subsys = row[1] if len(row) > 1 else ""
            mfr = row[2] if len(row) > 2 else ""
            mpn = row[3] if len(row) > 3 else ""
            qty = row[6] if len(row) > 6 else "1"
            bom_rows.append([line_id.replace("BOM-", ""), mpn, subsys, mfr, qty])
            if len(bom_rows) >= 9:
                break

    checks: List[List[str]] = []
    if len(sheet_names) > 1:
        ver_sheet = sheets[sheet_names[1]]
        for row in ver_sheet[2:]:
            if row and row[0].startswith("CHK"):
                cid = row[0]
                tname = row[1] if len(row) > 1 else ""
                val = row[2] if len(row) > 2 else ""
                lim = row[3] if len(row) > 3 else ""
                st = row[4] if len(row) > 4 else ""
                checks.append([cid, tname, val, lim, st])
                if len(checks) >= 6:
                    break

    archetype = forced_archetype or _choose_archetype(title_line)
    dims = _deterministic_dims(archetype, device_id)

    specs_table = [
        ["ENVELOPE", "Powder-Coat Al / Steel", f"{dims['width']} × {dims['depth']} × {dims['height']} mm", f"Archetype: {archetype}"],
        ["WALL / IP", "3.0 mm Sheet / Extrusion", "IP65 Gasketed Seam", "Outdoor NEMA 3R/4 align"],
    ]
    for chk in checks[:4]:
        spec_val = f"{chk[2]} ({chk[3]})" if chk[3] else f"{chk[2]}"
        specs_table.append([chk[0], chk[4] or "LOG", spec_val, chk[1]])

    notes = [
        f"1. SOURCE WORKBOOK: {xlsx_path.name} ({device_id}).",
        f"2. META: {meta_line[:94]}" if meta_line else "2. GENERATED FROM SECTOR BOM/AVL SPREADSHEET.",
        "3. ALL DIMENSIONS IN MILLIMETERS (mm); CONCEPT ENVELOPE — VERIFY DFM BEFORE RELEASE.",
        "4. GENERATED DETERMINISTICALLY BY BLENDER CYCLES + SVG COMPOSITOR (ZERO IMAGE_GEN).",
        "5. BOM & VERIFICATION ROWS POPULATED DIRECTLY FROM EXCEL XML CELLS.",
        "6. CNSA 2.0 / TPM 2.0 REFERENCES REPRESENT DESIGN ALIGNMENT ONLY.",
    ]

    return {
        "device_id": device_id,
        "gen": "Rev A",
        "name": product_name,
        "subtitle": f"Spreadsheet-Driven CAD Archetype ({archetype})",
        "dwg_prefix": f"{device_id}-A",
        "rev": "A",
        "date": "2026-12-26",
        "drawn_by": "OPO BATCH STUDIO",
        "checked_by": "SECTOR VERIFIER",
        "archetype": archetype,
        "dimensions_mm": dims,
        "bom": bom_rows or [["1", device_id, "Primary Assembly", "See Workbook", "1"]],
        "specs_table": specs_table,
        "notes": notes,
        "shots": [
            {"idx": "01", "code": "C01", "bp_code": "BP01", "slug": "Hero_3Q", "title": "HERO 3/4 ENVELOPE", "mode": "hero_3q", "bg": "light", "scale": "1:10", "detail": "wall"},
            {"idx": "02", "code": "C02", "bp_code": "BP02", "slug": "Front_Elevation", "title": "FRONT SERVICE DOORS & HMI", "mode": "front", "bg": "light", "scale": "1:10", "detail": "collar"},
            {"idx": "03", "code": "C03", "bp_code": "BP03", "slug": "Cutaway_Internals", "title": "INTERNAL POWER STACK CUTAWAY", "mode": "cutaway", "bg": "light", "scale": "1:10", "detail": "pcb"},
        ],
        "exploded_shot": {"idx": "13", "code": "EXP01", "slug": "Exploded_Assembly", "title": "EXPLODED CABINET STACK", "mode": "exploded", "bg": "light"},
    }


def read_rollup_sectors(csv_path: Path) -> List[Dict[str, str]]:
    """Read S01-S25 rows from OPO_100K_Unified_Summary_Rollup_v2 CSV export."""
    out: List[Dict[str, str]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.reader(f):
            if len(row) >= 10 and re.match(r"^S\d{2}$", row[1].strip()):
                out.append({
                    "sector_id": row[1].strip(),
                    "macro_domain": row[2].strip(),
                    "swarm_owner": row[3].strip(),
                    "tier": row[4].strip(),
                    "completed": row[6].strip(),
                    "total_target": row[7].strip(),
                    "remaining": row[8].strip(),
                    "pct_complete": row[9].strip(),
                })
    return out


def spec_from_rollup_row(row: Dict[str, str]) -> Dict[str, Any]:
    """Generate a parametric CAD Studio spec from a single S01-S25 domain rollup row."""
    sid = row["sector_id"]
    domain = re.sub(r"\s*\([^)]*\)\s*", "", row["macro_domain"]).strip()
    archetype = _choose_archetype(domain, sector_id=sid)
    dims = _deterministic_dims(archetype, f"{sid}:{domain}")
    return {
        "device_id": f"OPO-{sid}",
        "gen": "Batch v1",
        "name": domain[:44],
        "subtitle": f"{row['tier']} ({row['completed']}/{row['total_target']} sectors)",
        "dwg_prefix": f"OPO-{sid}-V1",
        "rev": "A",
        "date": "2026-12-26",
        "drawn_by": "OPO 100K STUDIO",
        "checked_by": row["swarm_owner"][:18],
        "archetype": archetype,
        "dimensions_mm": dims,
        "bom": [
            ["1", f"{sid}-01", "Primary Chassis", "Ti-6Al-4V / Al-6061", "1"],
            ["2", f"{sid}-02", "Thermal Core", "C11000 Copper Stack", "1"],
            ["3", f"{sid}-03", "Control Electronics", "12-Layer FR-4 PCB", "1"],
            ["4", f"{sid}-04", "I/O & Kill-Switch", "Anodized Crimson DPST", "1"],
        ],
        "specs_table": [
            ["DOMAIN", sid, f"{row['completed']} / {row['total_target']} done", f"{row['pct_complete']} complete"],
            ["ARCHETYPE", archetype, f"{dims['width']}×{dims['depth']}×{dims['height']} mm", "Parametric Blender 4.0"],
            ["SWARM", row["swarm_owner"][:16], f"{row['remaining']} remaining", row["tier"].split("(")[0].strip()],
            ["MATERIALS", "Ti-6Al-4V / CFRP", "Navy #0B2545 + Crimson", "Zero image_gen pipeline"],
        ],
        "notes": [
            f"1. SECTOR GROUP: {sid} — {domain}",
            f"2. OWNER: {row['swarm_owner']} | COMPLETED: {row['completed']} / {row['total_target']} | REMAINING: {row['remaining']}.",
            f"3. PARAMETRIC ARCHETYPE: {archetype.upper()} ({dims['width']} × {dims['depth']} × {dims['height']} mm).",
            "4. ZERO IMAGE_GEN — DETERMINISTIC BLENDER 4.0 CYCLES + FREESTYLE + SVG BLUEPRINT.",
            "5. REFERENCE CONCEPT ENVELOPE — VERIFY DFM TOLERANCES PRIOR TO MANUFACTURING.",
        ],
        "shots": [
            {"idx": "01", "code": "C01", "bp_code": "BP01", "slug": "Hero_3Q", "title": f"{sid}: {archetype.replace('_', ' ').upper()}", "mode": "hero_3q", "bg": "light", "scale": "NTS", "detail": "wall"},
        ],
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: sector_xlsx_parser.py <file.xlsx|rollup.csv> [out.json]")
        raise SystemExit(1)
    inp = Path(sys.argv[1])
    if inp.suffix.lower() == ".xlsx":
        data = sector_spec_from_xlsx(inp)
    else:
        rows = read_rollup_sectors(inp)
        data = [spec_from_rollup_row(r) for r in rows]
    if len(sys.argv) >= 3:
        Path(sys.argv[2]).write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"Wrote {sys.argv[2]}")
    else:
        print(json.dumps(data, indent=2)[:2000])
