#!/usr/bin/env python3
"""Composites v4 Hyper-Real vs v5 Cinema comparison sheet, packs OPO_5M_CINEMA_V5_HEROES.zip,
calculates BOTH packed AND shared-library 5M Drive projections, and uploads to Drive folder
`09_5M_Blender_Mesh_Test_Review` (1LzCM_i8YfL1tZXxYVcQGWWkQi7D2VpJg).
"""
from __future__ import annotations

import json
import subprocess
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent.parent
V4_DIR = REPO / "media" / "blender_5m_hyper_v4"
V5_DIR = REPO / "media" / "blender_5m_cinema_v5"
RND_DIR = V5_DIR / "renders"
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
    v4_map = {r["code"]: r for r in json.loads((V4_DIR / "v4_manifest.json").read_text())}
    v5_rows = json.loads((V5_DIR / "v5_manifest.json").read_text())

    for r in v5_rows:
        dst = RND_DIR / f"{r['sid']}_{r['code']}_V5.jpg"
        with Image.open(REPO / r["raw_png"]) as im:
            im.convert("RGB").save(dst, "JPEG", quality=93, optimize=True)
        r["jpg_path"] = str(dst.relative_to(REPO))

    cw, ch = 820, 546
    pad, cap_h, row_h, top_h = 24, 58, 36, 98
    W = pad + 2 * (cw + pad)
    H = top_h + len(v5_rows) * (row_h + ch + cap_h + pad) + 24

    sheet = Image.new("RGB", (W, H), (5, 13, 25))
    draw = ImageDraw.Draw(sheet)
    f_h1, f_sub, f_row, f_cb, f_c = _font(26, True), _font(15), _font(18, True), _font(16, True), _font(14)

    draw.text((pad, 22), "OPO 5M — Realism Escalation: v4 Hyper-Real vs v5 Cinema (Cloud-Nishita + Skyline + Clean-Room + PBR)", fill=(237, 243, 251), font=f_h1)
    draw.text((pad, 62), "Zero image_gen  ·  Lit dusk skyscraper facades, basalt wet pavers, furrowed bark PBR, organic moss humus, clean-room bay, braided hoses & Starrett granite", fill=(152, 174, 200), font=f_sub)

    y = top_h
    for r5 in v5_rows:
        r4 = v4_map[r5["code"]]
        draw.rectangle([pad, y, W - pad, y + row_h - 4], fill=(14, 34, 62))
        draw.text((pad + 12, y + 7), f"{r5['code']}  ·  {r5['sid']}  —  {r5['label']}", fill=(230, 169, 75), font=f_row)
        y += row_h

        for ci, (lbl, jpg_p, tris, bl_kb, sh_kb, glb_kb, rnd_s, accent) in enumerate((
            ("v4 Hyper-Real (1080×720, 56 spp)", V4_DIR / "renders" / f"{r4['sid']}_{r4['code']}_V4.jpg", r4["tris"], r4["blend_kb"], None, r4["glb_kb"], r4["render_s"], (152, 174, 200)),
            ("v5 Cinema (1152×768, 64 spp, Shared-Atlas PBR)", REPO / r5["jpg_path"], r5["tris"], r5["blend_kb"], r5.get("blend_shared_kb"), r5["glb_kb"], r5["render_s"], (99, 197, 218)),
        )):
            x = pad + ci * (cw + pad)
            with Image.open(jpg_p) as im:
                im = im.convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
                sheet.paste(im, (x, y))
            draw.rectangle([x, y, x + cw, y + ch], outline=accent if ci == 1 else (58, 96, 140), width=2 if ci == 1 else 1)
            draw.rectangle([x, y + ch, x + cw, y + ch + cap_h], fill=(11, 27, 49), outline=(42, 74, 112), width=1)
            draw.text((x + 10, y + ch + 8), lbl, fill=(237, 243, 251) if ci == 1 else (176, 194, 216), font=f_cb)
            sz_txt = f".blend {bl_kb} KB (shared {sh_kb} KB)" if sh_kb is not None else f".blend {bl_kb} KB"
            draw.text((x + 10, y + ch + 32), f"{tris:,} tris   |   {sz_txt}   |   .glb {glb_kb} KB   |   render {rnd_s}s", fill=accent, font=f_c)
        y += ch + cap_h + pad

    sheet_p = V5_DIR / "v4_vs_v5_cinema_sheet.jpg"
    sheet.save(sheet_p, "JPEG", quality=92, optimize=True)
    sheet.save(ART_DIR / "v4_vs_v5_cinema_sheet.jpg", "JPEG", quality=92, optimize=True)

    zip_p = V5_DIR / "OPO_5M_CINEMA_V5_HEROES.zip"
    raw_b = 0
    with zipfile.ZipFile(zip_p, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as zf:
        for r in v5_rows:
            for k in ("blend_path", "glb_path", "jpg_path"):
                fp = REPO / r[k]
                raw_b += fp.stat().st_size
                zf.write(fp, str(fp.relative_to(V5_DIR)))
        zf.write(sheet_p, sheet_p.name)
        zf.write(V5_DIR / "v5_manifest.json", "v5_manifest.json")

    avg_bl = sum(r["blend_kb"] for r in v5_rows) / len(v5_rows)
    avg_sh = sum(r["blend_shared_kb"] for r in v5_rows) / len(v5_rows)
    avg_glb = sum(r["glb_kb"] for r in v5_rows) / len(v5_rows)
    avg_t = sum(r["tris"] for r in v5_rows) / len(v5_rows)
    avg_b = sum(r["build_s"] for r in v5_rows) / len(v5_rows)
    avg_r = sum(r["render_s"] for r in v5_rows) / len(v5_rows)
    ratio = zip_p.stat().st_size / max(1, raw_b)
    proj = {
        "v5_heroes": len(v5_rows),
        "avg_tris": round(avg_t, 1),
        "avg_blend_packed_kb": round(avg_bl, 1),
        "avg_blend_shared_kb": round(avg_sh, 1),
        "avg_glb_kb": round(avg_glb, 1),
        "avg_build_s": round(avg_b, 3),
        "avg_render_s": round(avg_r, 2),
        "zip_mb": round(zip_p.stat().st_size / (1024 * 1024), 2),
        "zip_ratio": round(ratio, 3),
        "projected_5m_blend_packed_tb": round(avg_bl * 5_000_000 / (1024 ** 3), 2),
        "projected_5m_blend_shared_tb": round(avg_sh * 5_000_000 / (1024 ** 3), 2),
        "projected_5m_glb_zip_tb": round(avg_glb * 0.492 * 5_000_000 / (1024 ** 3), 2),
        "projected_5m_cpu_hrs_4cores_blend_only": round(avg_b * 5_000_000 / (4 * 3600), 1),
    }
    proj_p = V5_DIR / "v5_projections_5m.json"
    proj_p.write_text(json.dumps(proj, indent=2), encoding="utf-8")

    ids = json.loads(IDS_PATH.read_text())
    f_rev = ids["wave4_subfolders"]["09_5M_Blender_Mesh_Test_Review"]
    for fp in (sheet_p, zip_p, proj_p):
        subprocess.run(["gdrive", "mutate", "upload", str(fp), "--parent", f_rev], check=True)
    print(json.dumps(proj, indent=2))


if __name__ == "__main__":
    main()
