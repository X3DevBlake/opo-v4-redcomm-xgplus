#!/usr/bin/env python3
"""Composites the 12-hero New OPO CAD v5+ Cinema showcase contact sheet (3x4 grid)
and ZIPs all 110 .blend assets + manifest + showcase sheet into NEW_OPO_CAD_ALL_110_V5P_BLENDS.zip.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent.parent
OUT = REPO / "media" / "new_opo_cad_110_v5p"
RAW_DIR = OUT / "raw"
BLEND_DIR = OUT / "blend"

HEROES = [
    ("OPO-PHN-07_Gen11_TriFold_Command_Slate", "TriFold Command Slate"),
    ("OPO-LAP-01_Gen5_DualOLED_Field", "DualOLED Field Laptop"),
    ("OPO-CAM-10_Gen4_Cinema_Modular", "Cinema Modular Camera"),
    ("OPO-HDP-04_Gen6_Audiophile_Carbon", "Audiophile Carbon HDP"),
    ("OPO-VR-01_Gen5_Prism_Tactical", "Prism Tactical XR"),
    ("OPO-WCH-02_Gen3_Dive_Chrono", "Dive Chrono Watch"),
    ("OPO-AUG-01_Gen3_Precision", "Precision Bionic Hand"),
    ("OPO-MOB-CAR-04_Gen2_ApexGT", "ApexGT Aero EV"),
    ("OPO-MAR-BOT-01_Gen2_SportTourer", "SportTourer V-Hull"),
    ("OPO-MOB-BIK-02_Gen2_AeroGravel", "AeroGravel E-Bike"),
    ("OPO-ROB-01_Gen2_HeavyManipulator", "6-Axis Heavy Robot"),
    ("OPO-INF-SAT-06", "LEO Solar Satellite"),
]


def _font(sz: int, bold: bool = False):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_sheet(out_jpg: Path):
    tw, th = 640, 426
    cols, rows = 3, 4
    pad = 16
    hdr_h = 104
    cap_h = 46
    W = cols * tw + (cols + 1) * pad
    H = hdr_h + rows * (th + cap_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (10, 14, 22))
    d = ImageDraw.Draw(canvas)

    # Header bar (unclipped, generous padding)
    d.rectangle((0, 0, W, hdr_h), fill=(13, 22, 38))
    d.line((0, hdr_h - 2, W, hdr_h - 2), fill=(62, 186, 232), width=3)
    d.text((pad + 6, 36), "NEW OPO CAD  ·  110-PRODUCT V5+ CINEMA SHOWCASE", fill=(238, 245, 255), font=_font(32, True), anchor="lm")
    d.text((pad + 6, 74), "12 Representative Hero Generations  ·  Pure Python + Blender 4.0.2 Cycles CPU  ·  AgX Punchy  ·  Zero image_gen  ·  Shared PBR Atlas", fill=(142, 188, 224), font=_font(18, False), anchor="lm")

    man_p = OUT / "new_opo_cad_110_manifest.json"
    kb_map = {}
    if man_p.exists():
        for row in json.loads(man_p.read_text(encoding="utf-8")):
            kb_map[row["folder"]] = row["blend_kb"]

    for idx, (folder, label) in enumerate(HEROES):
        r, c = divmod(idx, cols)
        x0 = pad + c * (tw + pad)
        y0 = hdr_h + pad + r * (th + cap_h + pad)
        src = RAW_DIR / f"{folder}.png"
        if src.exists():
            im = Image.open(src).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0, y0))
        else:
            d.rectangle((x0, y0, x0 + tw, y0 + th), fill=(30, 34, 44))
            d.text((x0 + tw // 2, y0 + th // 2), f"MISSING: {folder}", fill=(255, 110, 110), font=_font(18, True), anchor="mm")
        d.rectangle((x0, y0, x0 + tw, y0 + th + cap_h), outline=(44, 68, 98), width=2)
        d.rectangle((x0, y0 + th, x0 + tw, y0 + th + cap_h), fill=(15, 23, 36))
        kb = kb_map.get(folder, 0.0)
        d.text((x0 + 12, y0 + th + 23), f"{idx + 1:02d}. {label}", fill=(235, 242, 250), font=_font(17, True), anchor="lm")
        d.text((x0 + tw - 12, y0 + th + 23), f"{folder.split('_')[0]}  ·  {kb:.1f} KB", fill=(104, 212, 240), font=_font(14, False), anchor="rm")

    canvas.save(out_jpg, quality=92, optimize=True)
    print(f"[SHEET] {out_jpg} ({out_jpg.stat().st_size / 1024:.1f} KB, {W}x{H})")


def build_zip(sheet_jpg: Path, zip_path: Path):
    blends = sorted(BLEND_DIR.glob("*.blend"))
    assert len(blends) == 110, f"Expected 110 .blend files, got {len(blends)}"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for bp in blends:
            zf.write(bp, arcname=f"blend/{bp.name}")
        zf.write(OUT / "new_opo_cad_110_manifest.json", arcname="new_opo_cad_110_manifest.json")
        zf.write(sheet_jpg, arcname=sheet_jpg.name)
    print(f"[ZIP] {zip_path} ({zip_path.stat().st_size / (1024 * 1024):.2f} MB, {len(blends)} .blend files)")


def main():
    sheet_jpg = OUT / "new_opo_cad_12_heroes_v5p.jpg"
    zip_path = OUT / "NEW_OPO_CAD_ALL_110_V5P_BLENDS.zip"
    build_sheet(sheet_jpg)
    build_zip(sheet_jpg, zip_path)


if __name__ == "__main__":
    main()
