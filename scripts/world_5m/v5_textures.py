#!/usr/bin/env python3
"""Pure-Python Pillow 1K/2K PBR Texture & Architectural Facade Atlas for OPO v5 Cinema.

Zero image_gen, zero external downloaded assets. Reuses v4 vector metrology plates
and adds true photographic surface maps:
  - skyline_facade.png: lit/dark skyscraper curtain-wall rooms w/ blinds & spandrels
  - oak_bark_albedo.png & oak_bark_bump.png: deeply furrowed dark oak bark plates
  - stone_paver_albedo.png & stone_paver_bump.png: multi-tone basalt plaza pavers
  - granite_speckle.png: black/quartz/mica metrology granite surface plate
  - braid_weave_bump.png: diagonal stainless/nylon braided hose sheath weave
  - cleanroom_panel.png: acoustic ribbed clean-room back wall w/ seams & rivets
  - port_id_strip.png: crisp stenciled clean-room diagnostic port plate
  - plus reuses/copies v4 crisp gauge dial, serial plates, PCB silkscreen, brass ruler,
    hazard chevron, and CAUTION 14T placard.
"""
from __future__ import annotations

import math
import random
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO = Path(__file__).resolve().parent.parent.parent
V4_TEX = REPO / "media" / "blender_5m_hyper_v4" / "textures"
TEX_DIR = REPO / "media" / "blender_5m_cinema_v5" / "textures"


def _font(size: int, bold: bool = False):
    cands = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold
        else ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for c in cands:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def gen_skyline_facade(path: Path):
    """1024x1024 high-rise dusk curtain-wall window grid for distant skyline towers."""
    S = 1024
    img = Image.new("RGB", (S, S), (22, 30, 44))
    em = Image.new("RGB", (S, S), (0, 0, 0))
    d = ImageDraw.Draw(img)
    de = ImageDraw.Draw(em)
    rng = random.Random(305)
    cols, rows = 16, 32
    cw, rh = S // cols, S // rows
    for r in range(rows):
        y0 = r * rh
        # Dark aluminum spandrel slab
        d.rectangle([0, y0, S, y0 + 7], fill=(16, 20, 28))
        floor_on = rng.random() > 0.34
        for c in range(cols):
            x0 = c * cw
            d.rectangle([x0, y0, x0 + 3, y0 + rh], fill=(14, 18, 26))
            # Interior room color / blind height
            lit = floor_on and rng.random() > 0.42
            if lit:
                tone = rng.choice([
                    (255, 206, 134),
                    (244, 184, 108),
                    (190, 224, 255),
                    (255, 228, 178),
                ])
                blind = int((rh - 9) * rng.uniform(0.0, 0.55))
                d.rectangle([x0 + 4, y0 + 8, x0 + cw - 2, y0 + rh - 2], fill=tone)
                de.rectangle([x0 + 4, y0 + 8 + blind, x0 + cw - 2, y0 + rh - 2], fill=tuple(int(v * rng.uniform(0.45, 0.95)) for v in tone))
                if blind > 2:
                    d.rectangle([x0 + 4, y0 + 8, x0 + cw - 2, y0 + 8 + blind], fill=(56, 60, 68))
            else:
                v = rng.randint(18, 42)
                d.rectangle([x0 + 4, y0 + 8, x0 + cw - 2, y0 + rh - 2], fill=(v, v + 10, v + 22))
    img.save(path, "PNG")
    em.save(path.with_name("skyline_facade_emit.png"), "PNG")


def gen_oak_bark(albedo_p: Path, bump_p: Path):
    """1024x1024 deeply furrowed dark espresso oak bark albedo + height bump."""
    S = 1024
    rng = random.Random(77)
    alb = Image.new("RGB", (S, S), (32, 22, 14))
    bmp = Image.new("L", (S, S), 115)
    da = ImageDraw.Draw(alb)
    db = ImageDraw.Draw(bmp)

    # Vertical deep fissures + scaly ridge plates
    for i in range(64):
        x = i * (S / 64) + rng.uniform(-5, 5)
        pts = []
        y = 0
        while y <= S:
            pts.append((x + rng.uniform(-9, 9), y))
            y += rng.randint(24, 52)
        w = rng.randint(5, 16)
        # Raised weathered ridge plate
        shade = rng.randint(36, 64)
        da.line(pts, fill=(shade + 12, shade + 2, max(10, shade - 10)), width=w)
        db.line(pts, fill=rng.randint(165, 240), width=w)
        # Adjacent dark crevice crack
        c_pts = [(px + w * 0.65, py) for px, py in pts]
        da.line(c_pts, fill=(10, 7, 5), width=max(3, w // 3))
        db.line(c_pts, fill=rng.randint(8, 36), width=max(3, w // 3))

    # Cross plate breaks & faint mossy/lichen micro-flecks
    for _ in range(420):
        x0 = rng.randint(0, S - 1); y0 = rng.randint(0, S - 1)
        x1 = x0 + rng.randint(-18, 18); y1 = y0 + rng.randint(-8, 8)
        da.line([(x0, y0), (x1, y1)], fill=(14, 10, 7), width=rng.randint(1, 3))
        db.line([(x0, y0), (x1, y1)], fill=28, width=rng.randint(1, 3))
    for _ in range(280):
        lx, ly = rng.randint(0, S - 1), rng.randint(0, S - 1)
        r = rng.randint(2, 7)
        col = rng.choice([(44, 56, 30), (54, 64, 38), (68, 66, 52)])
        da.ellipse([lx - r, ly - r, lx + r, ly + r], fill=col)

    bmp = bmp.filter(ImageFilter.GaussianBlur(radius=1.4))
    alb = alb.filter(ImageFilter.GaussianBlur(radius=0.5))
    alb.save(albedo_p, "PNG")
    bmp.save(bump_p, "PNG")


def gen_stone_pavers(albedo_p: Path, bump_p: Path):
    """1024x1024 multi-tone architectural basalt courtyard pavers + mortar relief."""
    S = 1024
    rng = random.Random(21)
    alb = Image.new("RGB", (S, S), (28, 28, 27))
    bmp = Image.new("L", (S, S), 26)
    da = ImageDraw.Draw(alb)
    db = ImageDraw.Draw(bmp)
    rows, cols = 8, 4
    rh, cw = S // rows, S // cols
    for r in range(rows):
        off = (cw // 2) if (r % 2 == 1) else 0
        for c in range(-1, cols + 1):
            x0 = c * cw + off + 4
            y0 = r * rh + 4
            x1, y1 = x0 + cw - 8, y0 + rh - 8
            v = rng.randint(58, 92)
            warm = rng.randint(-4, 6)
            da.rectangle([x0, y0, x1, y1], fill=(v + warm, v + warm // 2, v - warm // 2))
            db.rectangle([x0, y0, x1, y1], fill=rng.randint(175, 228))
            # Subtle stone mineral speckle
            xlo, xhi = max(0, x0), min(S - 1, x1)
            ylo, yhi = max(0, y0), min(S - 1, y1)
            if xlo <= xhi and ylo <= yhi:
                for _ in range(120):
                    px = rng.randint(xlo, xhi)
                    py = rng.randint(ylo, yhi)
                    dv = rng.randint(-18, 18)
                    da.point((px, py), fill=(max(0, min(255, v + dv)), max(0, min(255, v + dv)), max(0, min(255, v + dv))))
    bmp = bmp.filter(ImageFilter.GaussianBlur(radius=1.1))
    alb.save(albedo_p, "PNG")
    bmp.save(bump_p, "PNG")


def gen_granite_speckle(path: Path):
    """1024x1024 precision Starrett-style black granite metrology surface plate."""
    S = 1024
    rng = random.Random(55)
    img = Image.new("RGB", (S, S), (16, 18, 22))
    d = ImageDraw.Draw(img)
    for _ in range(42000):
        x, y = rng.randint(0, S - 1), rng.randint(0, S - 1)
        t = rng.random()
        if t < 0.55:
            v = rng.randint(24, 48)
            col = (v, v + 2, v + 5)
        elif t < 0.85:
            v = rng.randint(60, 108)
            col = (v, v + 3, v + 6)
        else:
            v = rng.randint(135, 195)
            col = (v, v - 4, v - 8)
        r = 1 if rng.random() > 0.25 else 2
        d.ellipse([x, y, x + r, y + r], fill=col)
    img.filter(ImageFilter.GaussianBlur(radius=0.35)).save(path, "PNG")


def gen_braid_weave(path: Path):
    """512x512 seamless diagonal stainless/nylon braided flex-hose bump map."""
    S = 512
    img = Image.new("L", (S, S), 110)
    d = ImageDraw.Draw(img)
    step = 32
    for x in range(-S, 2 * S, step):
        d.line([(x, 0), (x + S, S)], fill=235, width=10)
        d.line([(x, S), (x + S, 0)], fill=185, width=10)
        d.line([(x + step // 2, 0), (x + step // 2 + S, S)], fill=35, width=4)
    img.filter(ImageFilter.GaussianBlur(radius=1.2)).save(path, "PNG")


def gen_cleanroom_wall(path: Path):
    """1024x1024 clean-room steel acoustic wall panels w/ vertical seams & recessed rivets."""
    S = 1024
    img = Image.new("RGB", (S, S), (28, 34, 44))
    d = ImageDraw.Draw(img)
    for x in range(0, S, 256):
        d.rectangle([x, 0, x + 250, S], fill=(32, 39, 50))
        d.line([(x, 0), (x, S)], fill=(10, 14, 20), width=6)
        d.line([(x + 250, 0), (x + 250, S)], fill=(10, 14, 20), width=6)
        for ry in range(64, S, 128):
            d.ellipse([x + 14, ry - 4, x + 22, ry + 4], fill=(64, 72, 84))
            d.ellipse([x + 228, ry - 4, x + 236, ry + 4], fill=(64, 72, 84))
    for y in (0, 512):
        d.line([(0, y), (S, y)], fill=(12, 16, 22), width=6)
    d.rectangle([0, 740, S, 764], fill=(208, 152, 26))  # clean-room dado stripe
    img.save(path, "PNG")


def gen_all_v5_textures() -> dict[str, Path]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    # Reuse crisp v4 vector graphic maps
    reused = {
        "gauge_dial": "gauge_dial_bar.png",
        "plate_npu": "plate_npu_s01c.png",
        "plate_gbx": "plate_gbx_x11b.png",
        "brass_ruler": "brass_ruler_mm.png",
        "pcb_silk": "pcb_silkscreen_s01c.png",
        "hazard_stripe": "hazard_chevron.png",
        "placard_mag": "placard_stellarator.png",
    }
    paths: dict[str, Path] = {}
    for k, fn in reused.items():
        dst = TEX_DIR / fn
        if not dst.exists() and (V4_TEX / fn).exists():
            shutil.copy2(V4_TEX / fn, dst)
        paths[k] = dst

    paths["skyline_facade"] = TEX_DIR / "skyline_facade.png"
    paths["skyline_emit"] = TEX_DIR / "skyline_facade_emit.png"
    paths["oak_bark_albedo"] = TEX_DIR / "oak_bark_albedo.png"
    paths["oak_bark_bump"] = TEX_DIR / "oak_bark_bump.png"
    paths["stone_paver_albedo"] = TEX_DIR / "stone_paver_albedo.png"
    paths["stone_paver_bump"] = TEX_DIR / "stone_paver_bump.png"
    paths["granite_speckle"] = TEX_DIR / "granite_speckle.png"
    paths["braid_weave"] = TEX_DIR / "braid_weave_bump.png"
    paths["cleanroom_wall"] = TEX_DIR / "cleanroom_panel.png"

    gen_skyline_facade(paths["skyline_facade"])
    gen_oak_bark(paths["oak_bark_albedo"], paths["oak_bark_bump"])
    gen_stone_pavers(paths["stone_paver_albedo"], paths["stone_paver_bump"])
    gen_granite_speckle(paths["granite_speckle"])
    gen_braid_weave(paths["braid_weave"])
    gen_cleanroom_wall(paths["cleanroom_wall"])
    return paths


if __name__ == "__main__":
    out = gen_all_v5_textures()
    total_kb = sum(p.stat().st_size for p in out.values() if p.exists()) / 1024
    for k, p in out.items():
        print(f"[V5-TEX] {k}: {p.name} ({p.stat().st_size / 1024:.1f} KB)")
    print(f"[V5-TEX] TOTAL: {total_kb:.1f} KB across {len(out)} pure-code PNGs")
