#!/usr/bin/env python3
"""Composites v2 Photoreal vs v3 Ultra-Photoreal comparison sheet (no title clipping!),
packs OPO_5M_ULTRA_V3_HEROES.zip, calculates 5M Drive projections, and uploads to Drive
folder `09_5M_Blender_Mesh_Test_Review` (1LzCM_i8YfL1tZXxYVcQGWWkQi7D2VpJg).
"""
from __future__ import annotations

import json
import subprocess
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent.parent
V2_DIR = REPO / "media" / "blender_5m_photoreal_v2"
V3_DIR = REPO / "media" / "blender_5m_photoreal_v3"
RND_DIR = V3_DIR / "renders"
IDS_PATH = REPO / "media" / "universe_2p5m_drive_ids.json"
ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/bfb606f4-72d3-40e9-af0b-b4e3c56cc6ff")


def _font(size: int, bold: bool = False):
    for c in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def main():
    RND_DIR.mkdir(parents=True, exist_ok=True)
    v2_map = {r["code"]: r for r in json.loads((V2_DIR / "v2_manifest.json").read_text())}
    v3_rows = json.loads((V3_DIR / "v3_manifest.json").read_text())

    for r in v3_rows:
        dst = RND_DIR / f"{r['sid']}_{r['code']}_V3.jpg"
        with Image.open(REPO / r["raw_png"]) as im:
            im.convert("RGB").save(dst, "JPEG", quality=93, optimize=True)
        r["jpg_path"] = str(dst.relative_to(REPO))

    cw, ch = 780, 518
    pad, cap_h, row_h, top_h = 24, 58, 36, 98
    W = pad + 2 * (cw + pad)
    H = top_h + len(v3_rows) * (row_h + ch + cap_h + pad) + 24

    sheet = Image.new("RGB", (W, H), (5, 13, 25))
    draw = ImageDraw.Draw(sheet)
    f_h1, f_sub, f_row, f_cb, f_c = _font(28, True), _font(16), _font(19, True), _font(16, True), _font(14)

    draw.text((pad, 22), "OPO 5M — Realism Escalation: v2 Photoreal vs v3 Ultra-Real (AgX Punchy + Glare + DoF)", fill=(237, 243, 251), font=f_h1)
    draw.text((pad, 62), "Zero image_gen  ·  Edge wear, oil smudges, optical breadboard, ~10K cupped leaves, bellows, C-brackets, brass ball cage & wet puddles", fill=(152, 174, 200), font=f_sub)

    y = top_h
    for r3 in v3_rows:
        r2 = v2_map[r3["code"]]
        draw.rectangle([pad, y, W - pad, y + row_h - 4], fill=(14, 34, 62))
        draw.text((pad + 12, y + 7), f"{r3['code']}  ·  {r3['sid']}  —  {r3['label']}", fill=(230, 169, 75), font=f_row)
        y += row_h

        for ci, (lbl, jpg_p, tris, bl_kb, glb_kb, rnd_s, accent) in enumerate((
            ("v2 Photoreal (AgX, 40 spp)", V2_DIR / "renders" / f"{r2['sid']}_{r2['code']}_V2.jpg", r2["tris"], r2["blend_kb"], r2["glb_kb"], r2["render_s"], (152, 174, 200)),
            ("v3 Ultra-Real (AgX Punchy, 48 spp, Glare + DoF)", REPO / r3["jpg_path"], r3["tris"], r3["blend_kb"], r3["glb_kb"], r3["render_s"], (99, 197, 218)),
        )):
            x = pad + ci * (cw + pad)
            with Image.open(jpg_p) as im:
                im = im.convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
                sheet.paste(im, (x, y))
            draw.rectangle([x, y, x + cw, y + ch], outline=accent if ci == 1 else (58, 96, 140), width=2 if ci == 1 else 1)
            draw.rectangle([x, y + ch, x + cw, y + ch + cap_h], fill=(11, 27, 49), outline=(42, 74, 112), width=1)
            draw.text((x + 10, y + ch + 8), lbl, fill=(237, 243, 251) if ci == 1 else (176, 194, 216), font=f_cb)
            draw.text((x + 10, y + ch + 32), f"{tris:,} tris   |   .blend {bl_kb} KB   |   .glb {glb_kb} KB   |   render {rnd_s}s", fill=accent, font=f_c)
        y += ch + cap_h + pad

    sheet_p = V3_DIR / "v2_vs_v3_ultra_sheet.jpg"
    sheet.save(sheet_p, "JPEG", quality=92, optimize=True)
    sheet.save(ART_DIR / "v2_vs_v3_ultra_sheet.jpg", "JPEG", quality=92, optimize=True)

    # Also save individual close-up hero JPGs into ART_DIR for crisp inspection if needed
    zip_p = V3_DIR / "OPO_5M_ULTRA_V3_HEROES.zip"
    raw_b = 0
    with zipfile.ZipFile(zip_p, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as zf:
        for r in v3_rows:
            for k in ("blend_path", "glb_path", "jpg_path"):
                fp = REPO / r[k]
                raw_b += fp.stat().st_size
                zf.write(fp, str(fp.relative_to(V3_DIR)))
        zf.write(sheet_p, sheet_p.name)
        zf.write(V3_DIR / "v3_manifest.json", "v3_manifest.json")

    avg_bl = sum(r["blend_kb"] for r in v3_rows) / len(v3_rows)
    avg_glb = sum(r["glb_kb"] for r in v3_rows) / len(v3_rows)
    avg_t = sum(r["tris"] for r in v3_rows) / len(v3_rows)
    avg_b = sum(r["build_s"] for r in v3_rows) / len(v3_rows)
    ratio = zip_p.stat().st_size / max(1, raw_b)
    proj = {
        "v3_heroes": len(v3_rows),
        "avg_tris": round(avg_t, 1),
        "avg_blend_kb": round(avg_bl, 1),
        "avg_glb_kb": round(avg_glb, 1),
        "avg_build_s": round(avg_b, 3),
        "zip_mb": round(zip_p.stat().st_size / (1024 * 1024), 2),
        "zip_ratio": round(ratio, 3),
        "projected_5m_blend_raw_tb": round(avg_bl * 5_000_000 / (1024 ** 3), 2),
        "projected_5m_cpu_hrs_4cores_blend_only": round(avg_b * 5_000_000 / (4 * 3600), 1),
    }
    proj_p = V3_DIR / "v3_projections_5m.json"
    proj_p.write_text(json.dumps(proj, indent=2), encoding="utf-8")

    ids = json.loads(IDS_PATH.read_text())
    f_rev = ids["wave4_subfolders"]["09_5M_Blender_Mesh_Test_Review"]
    for fp in (sheet_p, zip_p, proj_p):
        subprocess.run(["gdrive", "mutate", "upload", str(fp), "--parent", f_rev], check=True)
    print(json.dumps(proj, indent=2))


if __name__ == "__main__":
    main()
