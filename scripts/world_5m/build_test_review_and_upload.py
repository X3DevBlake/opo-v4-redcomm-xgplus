#!/usr/bin/env python3
"""Composites the 6x3 side-by-side contact sheet from the 18-variant Blender test,
packs OPO_5M_BLENDER_TEST_SHARD_001.zip, uploads it into Drive subfolder
`09_5M_Blender_Mesh_Test_Review` inside `$OPO_UNIVERSE_DRIVE_FOLDER_ID`,
and records exact measured compression + Drive throughput + full-5M projections.
"""
from __future__ import annotations

import json
import subprocess
import time
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent.parent
TEST_DIR = REPO / "media" / "blender_5m_test"
RND_DIR = TEST_DIR / "renders"
IDS_PATH = REPO / "media" / "universe_2p5m_drive_ids.json"
ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/bfb606f4-72d3-40e9-af0b-b4e3c56cc6ff")


def _font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def make_contact_sheet(manifest: list[dict]) -> Path:
    RND_DIR.mkdir(parents=True, exist_ok=True)
    # Convert raw PNGs to crisp JPGs
    for r in manifest:
        src = REPO / r["raw_png"]
        dst = RND_DIR / f"{r['sid']}_{r['fid']}{r['variant']}.jpg"
        with Image.open(src) as im:
            im.convert("RGB").save(dst, "JPEG", quality=88, optimize=True)
        r["jpg_path"] = str(dst.relative_to(REPO))

    fams = ["S01", "W07", "W11", "W21", "X02", "X11"]
    fam_titles = {
        "S01": "S01 · Neural Cube (OPO Hardware Core)",
        "W07": "W07 · Air Bridge for Flying Vehicles",
        "W11": "W11 · Procedural Trees (Distinct Species)",
        "W21": "W21 · Skyscrapers (Distinct Architectures)",
        "X02": "X02 · Fusion Reactors (Tokamak / Spherical / Stellarator)",
        "X11": "X11 · Precision Gearboxes (Epicyclic / 2-Stage / Harmonic)",
    }

    cw, ch = 560, 368
    pad, cap_h, row_hdr_h, top_h = 20, 56, 36, 92
    W = pad + 3 * (cw + pad)
    H = top_h + len(fams) * (row_hdr_h + ch + cap_h + pad) + 20

    sheet = Image.new("RGB", (W, H), (7, 19, 36))
    draw = ImageDraw.Draw(sheet)
    ft_h1 = _font(32, True)
    ft_sub = _font(17, False)
    ft_row = _font(20, True)
    ft_cap_b = _font(16, True)
    ft_cap = _font(14, False)

    draw.text((pad, 20), "OPO 5M — Multi-Topology Native Blender 4.0 Mesh Test (6 Families x 3 Variants = 18 Real Assets)", fill=(237, 243, 251), font=ft_h1)
    draw.text((pad, 60), "Zero image_gen  ·  Every variant is a distinct native .blend (asset_mark'd) + PBR .glb + Cycles 16 spp render", fill=(152, 174, 200), font=ft_sub)

    by_key = {(r["fid"], r["variant"]): r for r in manifest}
    y = top_h
    for fid in fams:
        draw.rectangle([pad, y, W - pad, y + row_hdr_h - 4], fill=(14, 34, 62))
        draw.text((pad + 12, y + 6), fam_titles[fid], fill=(230, 169, 75), font=ft_row)
        y += row_hdr_h
        for col_i, var in enumerate(("A", "B", "C")):
            r = by_key[(fid, var)]
            x = pad + col_i * (cw + pad)
            with Image.open(REPO / r["jpg_path"]) as im:
                im = im.resize((cw, ch), Image.Resampling.LANCZOS)
                sheet.paste(im, (x, y))
            draw.rectangle([x, y, x + cw, y + ch], outline=(58, 96, 140), width=1)
            draw.rectangle([x, y + ch, x + cw, y + ch + cap_h], fill=(11, 27, 49), outline=(42, 74, 112), width=1)
            draw.text((x + 10, y + ch + 8), f"Var {var} · {r['sid']} — {r['label']}", fill=(237, 243, 251), font=ft_cap_b)
            draw.text(
                (x + 10, y + ch + 31),
                f"{r['tris']:,} tris  |  .blend {r['blend_kb']} KB  |  .glb {r['glb_kb']} KB  |  SHA {r['glb_sha256']}",
                fill=(99, 197, 218),
                font=ft_cap,
            )
        y += ch + cap_h + pad

    out_p = TEST_DIR / "blender_5m_test_contact_sheet.jpg"
    sheet.save(out_p, "JPEG", quality=89, optimize=True)
    # Also copy into artifact directory for markdown embedding
    sheet.save(ART_DIR / "blender_5m_test_contact_sheet.jpg", "JPEG", quality=89, optimize=True)
    print(f"[SHEET] Saved {out_p} ({W}x{H}, {out_p.stat().st_size//1024} KB)")
    return out_p


def ensure_subfolder(name: str, parent: str) -> str:
    r = subprocess.run(["gdrive", "readonly", "ls", parent, "--json"], capture_output=True, text=True, check=True)
    for it in json.loads(r.stdout):
        if it["name"] == name:
            return it["id"]
    subprocess.run(["gdrive", "mutate", "mkdir", name, "--parent", parent], capture_output=True, text=True, check=True)
    r2 = subprocess.run(["gdrive", "readonly", "ls", parent, "--json"], capture_output=True, text=True, check=True)
    for it in json.loads(r2.stdout):
        if it["name"] == name:
            return it["id"]
    raise RuntimeError(f"Could not find subfolder {name}")


def main():
    manifest = json.loads((TEST_DIR / "test_manifest.json").read_text(encoding="utf-8"))
    sheet_p = make_contact_sheet(manifest)

    # Check SHA-256 uniqueness
    glb_shas = {r["glb_sha256"] for r in manifest}
    bl_shas = {r["blend_sha256"] for r in manifest}

    # Pack test shard ZIP
    shard_zip = TEST_DIR / "OPO_5M_BLENDER_TEST_SHARD_001.zip"
    t_zip = time.perf_counter()
    raw_bytes = 0
    with zipfile.ZipFile(shard_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as zf:
        for r in manifest:
            for key in ("blend_path", "glb_path", "jpg_path"):
                fp = REPO / r[key]
                raw_bytes += fp.stat().st_size
                zf.write(fp, str(fp.relative_to(TEST_DIR)))
        zf.write(sheet_p, sheet_p.name)
        zf.write(TEST_DIR / "test_manifest.json", "test_manifest.json")
    zip_s = time.perf_counter() - t_zip
    zip_bytes = shard_zip.stat().st_size

    # Compute exact measured averages & full-5M projections
    avg_blend_kb = sum(r["blend_kb"] for r in manifest) / len(manifest)
    avg_glb_kb = sum(r["glb_kb"] for r in manifest) / len(manifest)
    avg_build_s = sum(r["build_s"] for r in manifest) / len(manifest)
    avg_glb_s = sum(r["glb_s"] for r in manifest) / len(manifest)
    avg_tris = sum(r["tris"] for r in manifest) / len(manifest)
    comp_ratio = zip_bytes / max(1, raw_bytes)

    proj = {
        "tested_assets": len(manifest),
        "unique_glb_sha256": len(glb_shas),
        "unique_blend_sha256": len(bl_shas),
        "avg_tris": round(avg_tris, 1),
        "avg_blend_kb": round(avg_blend_kb, 1),
        "avg_glb_kb": round(avg_glb_kb, 1),
        "avg_build_s_single_core": round(avg_build_s, 3),
        "avg_glb_export_s_single_core": round(avg_glb_s, 3),
        "raw_shard_mb": round(raw_bytes / (1024 * 1024), 2),
        "zip_shard_mb": round(zip_bytes / (1024 * 1024), 2),
        "zip_compression_ratio": round(comp_ratio, 3),
        "projected_5m_glb_raw_gb": round(avg_glb_kb * 5_000_000 / (1024 * 1024), 1),
        "projected_5m_blend_raw_gb": round(avg_blend_kb * 5_000_000 / (1024 * 1024), 1),
        "projected_5m_both_zipped_tb": round((avg_glb_kb + avg_blend_kb) * comp_ratio * 5_000_000 / (1024 ** 3), 2),
        "projected_5m_glb_zipped_gb": round(avg_glb_kb * comp_ratio * 5_000_000 / (1024 * 1024), 1),
        "projected_5m_cpu_hrs_4cores_glb_only": round(((avg_build_s + avg_glb_s) * 5_000_000) / (4 * 3600), 1),
    }

    # Upload contact sheet + shard ZIP + metrics to Drive subfolder 09_5M_Blender_Mesh_Test_Review
    ids = json.loads(IDS_PATH.read_text(encoding="utf-8"))
    f_test = ensure_subfolder("09_5M_Blender_Mesh_Test_Review", ids["root_id"])
    t_up = time.perf_counter()
    for fp in (sheet_p, shard_zip):
        subprocess.run(["gdrive", "mutate", "upload", str(fp), "--parent", f_test], check=True)
    up_s = time.perf_counter() - t_up
    proj["drive_subfolder_id"] = f_test
    proj["drive_upload_s"] = round(up_s, 2)
    proj["drive_upload_mb_s"] = round((zip_bytes + sheet_p.stat().st_size) / (1024 * 1024) / max(0.1, up_s), 2)
    (TEST_DIR / "projections_5m.json").write_text(json.dumps(proj, indent=2), encoding="utf-8")

    # Upload projections JSON too
    subprocess.run(["gdrive", "mutate", "upload", str(TEST_DIR / "projections_5m.json"), "--parent", f_test], check=True)

    ids.setdefault("wave4_subfolders", {})["09_5M_Blender_Mesh_Test_Review"] = f_test
    IDS_PATH.write_text(json.dumps(ids, indent=2), encoding="utf-8")
    print(json.dumps(proj, indent=2))


if __name__ == "__main__":
    main()
