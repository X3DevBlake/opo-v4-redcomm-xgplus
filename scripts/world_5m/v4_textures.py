#!/usr/bin/env python3
"""Pure-Python Pillow procedural graphic & metrology texture generator for OPO v4 Hyper-Real.

Zero image_gen, zero external downloaded assets. Generates crisp vector-like PNG maps
for laser-etched serial nameplates, PCB silkscreen traces, 0-120 BAR pressure gauge dial,
metric brass calibration ruler, hazard chevron floor tape, safety placards, and port IDs.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent.parent
TEX_DIR = REPO / "media" / "blender_5m_hyper_v4" / "textures"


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


def gen_gauge_dial(path: Path):
    """1024x1024 ultra-crisp oil pressure gauge dial (0-120 BAR, needle at 78 BAR)."""
    S = 1024
    cx = cy = S // 2
    img = Image.new("RGB", (S, S), (236, 232, 220))
    d = ImageDraw.Draw(img)

    # Subtle paper radial tint & inner bevel ring
    for r in range(490, 440, -1):
        v = int(236 - (490 - r) * 1.1)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(v, v - 4, v - 12))
    d.ellipse([36, 36, S - 36, S - 36], outline=(42, 46, 52), width=12)
    d.ellipse([64, 64, S - 64, S - 64], outline=(110, 108, 100), width=4)

    # Red danger zone arc (90-120 BAR)
    a_start, a_span = 135.0, 270.0
    for deg_i in range(202, 271):
        a0 = math.radians(a_start + deg_i)
        p0 = (cx + 392 * math.cos(a0), cy + 392 * math.sin(a0))
        p1 = (cx + 422 * math.cos(a0), cy + 422 * math.sin(a0))
        d.line([p0, p1], fill=(196, 34, 28), width=8)

    # Minor and major ticks
    f_num = _font(54, True)
    f_lbl = _font(42, True)
    f_sm = _font(28, False)
    for val in range(0, 121, 2):
        frac = val / 120.0
        ang = math.radians(a_start + frac * a_span)
        ca, sa = math.cos(ang), math.sin(ang)
        is_maj = val % 20 == 0
        is_mid = val % 10 == 0
        r_out = 424
        r_in = 356 if is_maj else (378 if is_mid else 396)
        col = (182, 28, 22) if val >= 90 else (20, 24, 30)
        w = 9 if is_maj else (5 if is_mid else 3)
        d.line([(cx + r_in * ca, cy + r_in * sa), (cx + r_out * ca, cy + r_out * sa)], fill=col, width=w)
        if is_maj:
            tx, ty = cx + 292 * ca, cy + 292 * sa
            tw = d.textlength(str(val), font=f_num)
            d.text((tx - tw / 2, ty - 28), str(val), fill=col, font=f_num)

    # Labels
    for txt, fnt, yy, col in (
        ("BAR", f_lbl, 610, (24, 30, 38)),
        ("OPO HYDRO", f_sm, 340, (28, 62, 108)),
        ("ISO-46 OIL · CL 1.0", f_sm, 672, (92, 90, 84)),
        ("SEC-3281252", f_sm, 718, (118, 52, 34)),
    ):
        tw = d.textlength(txt, font=fnt)
        d.text((cx - tw / 2, yy), txt, fill=col, font=fnt)

    # Needle pointing to 78 BAR (with counterweight tail + red tip!)
    ang_n = math.radians(a_start + (78.0 / 120.0) * a_span)
    ca, sa = math.cos(ang_n), math.sin(ang_n)
    pa, pb = -sa, ca
    # Drop shadow
    sh = 10
    d.polygon([
        (cx + sh - 105 * ca + 18 * pa, cy + sh - 105 * sa + 18 * pb),
        (cx + sh - 105 * ca - 18 * pa, cy + sh - 105 * sa - 18 * pb),
        (cx + sh + 392 * ca - 4 * pa, cy + sh + 392 * sa - 4 * pb),
        (cx + sh + 392 * ca + 4 * pa, cy + sh + 392 * sa + 4 * pb),
    ], fill=(165, 160, 148))
    d.polygon([
        (cx - 105 * ca + 18 * pa, cy - 105 * sa + 18 * pb),
        (cx - 105 * ca - 18 * pa, cy - 105 * sa - 18 * pb),
        (cx + 392 * ca - 5 * pa, cy + 392 * sa - 5 * pb),
        (cx + 392 * ca + 5 * pa, cy + 392 * sa + 5 * pb),
    ], fill=(18, 22, 26))
    d.line([(cx + 260 * ca, cy + 260 * sa), (cx + 392 * ca, cy + 392 * sa)], fill=(208, 36, 26), width=10)
    d.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], fill=(32, 36, 42), outline=(180, 184, 190), width=6)
    d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(196, 156, 62))
    img.save(path, "PNG")


def gen_serial_plate(path: Path, title: str, code: str, spec1: str, spec2: str, accent=(230, 169, 75)):
    """1024x512 laser-etched brushed dark anodized aluminum serial nameplate."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (14, 22, 34))
    d = ImageDraw.Draw(img)
    rng = random.Random(hash(code))
    # Subtle brushed horizontal aluminum micro-grain
    for y in range(H):
        off = rng.randint(-4, 5)
        d.line([(0, y), (W, y)], fill=(14 + off, 22 + off, 34 + off))
    # Crisp etched outer frame & corner rivet holes
    d.rectangle([20, 20, W - 20, H - 20], outline=(215, 224, 236), width=6)
    d.rectangle([34, 34, W - 34, 134], fill=accent)
    for rx, ry in ((58, 58), (W - 58, 58), (58, H - 58), (W - 58, H - 58)):
        d.ellipse([rx - 14, ry - 14, rx + 14, ry + 14], fill=(185, 192, 202), outline=(40, 48, 60), width=3)
    d.text((92, 54), title, fill=(10, 16, 26), font=_font(54, True))
    d.text((64, 174), code, fill=(242, 246, 250), font=_font(68, True))
    d.line([(64, 268), (W - 64, 268)], fill=(120, 142, 168), width=3)
    d.text((64, 294), spec1, fill=(208, 222, 238), font=_font(38, True))
    d.text((64, 356), spec2, fill=(154, 176, 200), font=_font(32, False))
    # Fake crisp barcode / QR-style micro block
    bx = 738
    for i in range(34):
        bw = 4 if rng.random() > 0.45 else 2
        if rng.random() > 0.35:
            d.rectangle([bx, 294, bx + bw, 420], fill=(228, 236, 244))
        bx += bw + 3
    img.save(path, "PNG")


def gen_brass_ruler(path: Path):
    """2048x256 engraved metric mm brass calibration strip."""
    W, H = 2048, 256
    img = Image.new("RGB", (W, H), (218, 172, 74))
    d = ImageDraw.Draw(img)
    rng = random.Random(42)
    for y in range(H):
        v = rng.randint(-6, 6)
        d.line([(0, y), (W, y)], fill=(min(255, 218 + v), min(255, 172 + v), max(0, 74 + v)))
    f_n = _font(44, True)
    f_s = _font(28, True)
    margin = 64
    span = W - 2 * margin
    for mm in range(0, 101):
        x = margin + span * (mm / 100.0)
        is_cm = mm % 10 == 0
        is_5 = mm % 5 == 0
        h = 104 if is_cm else (72 if is_5 else 46)
        d.line([(x, 0), (x, h)], fill=(38, 28, 12), width=5 if is_cm else 3)
        d.line([(x, H - h // 3), (x, H)], fill=(38, 28, 12), width=3 if is_cm else 2)
        if is_cm:
            txt = str(mm)
            tw = d.textlength(txt, font=f_n)
            d.text((x - tw / 2, 114), txt, fill=(32, 22, 10), font=f_n)
    d.text((W - 220, 184), "MM · 20°C", fill=(42, 30, 12), font=f_s)
    d.text((64, 184), "OPO METROLOGY · CAL-04", fill=(42, 30, 12), font=f_s)
    img.save(path, "PNG")


def gen_pcb_silkscreen(path: Path):
    """1024x1024 emerald solder-mask PCB with gold differential traces, vias & silkscreen labels."""
    S = 1024
    img = Image.new("RGB", (S, S), (9, 68, 38))
    d = ImageDraw.Draw(img)
    rng = random.Random(108)
    # Faint copper pour grid
    for g in range(0, S, 32):
        d.line([(g, 0), (g, S)], fill=(12, 82, 46), width=1)
        d.line([(0, g), (S, g)], fill=(12, 82, 46), width=1)
    # Brighter buried copper trace buses
    for k in range(36):
        x0 = rng.randint(40, S - 40); y0 = rng.randint(40, S - 40)
        x1 = x0 + rng.choice([-1, 1]) * rng.randint(60, 260)
        xm = (x0 + x1) // 2
        y1 = y0 + rng.choice([-1, 1]) * rng.randint(24, 140)
        col = (28, 126, 70) if k % 3 else (196, 160, 58)
        w = 4 if k % 4 else 6
        d.line([(x0, y0), (xm, y0), (xm + 24, y1), (x1, y1)], fill=col, width=w)
        # Gold via rings
        for vx, vy in ((x0, y0), (x1, y1)):
            d.ellipse([vx - 8, vy - 8, vx + 8, vy + 8], fill=(214, 174, 64), outline=(14, 24, 18), width=3)
    # Crisp edge gold fingers along perimeter
    for k in range(28):
        p = 64 + k * ((S - 128) / 27)
        d.rectangle([p - 9, S - 46, p + 9, S - 6], fill=(224, 180, 62))
        d.rectangle([S - 46, p - 9, S - 6, p + 9], fill=(224, 180, 62))
    f_pcb = _font(28, True)
    for txt, x, y in (
        ("OPO-EDGE-00027 REV D", 72, 920),
        ("U1-NPU", 430, 895),
        ("QSFP-400G", 790, 440),
        ("PWR +12V", 120, 954),
        ("J2-SPI", 620, 954),
    ):
        d.text((x, y), txt, fill=(235, 240, 232), font=f_pcb)
    img.save(path, "PNG")


def gen_hazard_chevron(path: Path):
    """1024x1024 clean-room safety yellow-black diagonal chevron hazard ring band."""
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H), (228, 172, 22))
    d = ImageDraw.Draw(img)
    cx = cy = W // 2
    # Radial annulus mapped seamlessly by UV/Object XY: draw sharp diagonal stripes across entire square
    step = 96
    for x in range(-H, W + H, step):
        d.polygon([(x, 0), (x + step // 2, 0), (x + step // 2 + H, H), (x + H, H)], fill=(20, 22, 26))
    # Subtle scuff dirt dots
    rng = random.Random(7)
    for _ in range(900):
        px, py = rng.randint(0, W - 1), rng.randint(0, H - 1)
        d.point((px, py), fill=(110, 95, 58))
    img.save(path, "PNG")


def gen_safety_placard(path: Path):
    """1024x640 CAUTION: 14T SUPERCONDUCTING FIELD clean-room stanchion sign."""
    W, H = 1024, 640
    img = Image.new("RGB", (W, H), (242, 244, 246))
    d = ImageDraw.Draw(img)
    d.rectangle([18, 18, W - 18, H - 18], outline=(24, 28, 34), width=10)
    d.rectangle([38, 38, W - 38, 210], fill=(234, 174, 22))
    d.polygon([(92, 182), (168, 58), (244, 182)], fill=(20, 22, 26))
    d.polygon([(112, 170), (168, 78), (224, 170)], fill=(234, 174, 22))
    d.text((155, 96), "!", fill=(20, 22, 26), font=_font(72, True))
    d.text((284, 78), "CAUTION", fill=(18, 20, 24), font=_font(92, True))
    d.text((64, 252), "14T SUPERCONDUCTING FIELD", fill=(20, 24, 30), font=_font(52, True))
    d.text((64, 338), "HELIUM CRYOSTAT · SEC-2578128", fill=(62, 74, 88), font=_font(38, True))
    d.line([(64, 412), (W - 64, 412)], fill=(180, 186, 194), width=4)
    d.text((64, 444), "AUTHORIZED PERSONNEL ONLY", fill=(182, 32, 26), font=_font(40, True))
    d.text((64, 512), "MAINTAIN 3.5m EXCLUSION PERIMETER", fill=(40, 48, 58), font=_font(34, False))
    img.save(path, "PNG")


def gen_all_v4_textures() -> dict[str, Path]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    paths = {
        "gauge_dial": TEX_DIR / "gauge_dial_bar.png",
        "plate_npu": TEX_DIR / "plate_npu_s01c.png",
        "plate_gbx": TEX_DIR / "plate_gbx_x11b.png",
        "brass_ruler": TEX_DIR / "brass_ruler_mm.png",
        "pcb_silk": TEX_DIR / "pcb_silkscreen_s01c.png",
        "hazard_stripe": TEX_DIR / "hazard_chevron.png",
        "placard_mag": TEX_DIR / "placard_stellarator.png",
    }
    gen_gauge_dial(paths["gauge_dial"])
    gen_serial_plate(paths["plate_npu"], "OPO · EDGE NPU", "SEC-00027", "REV D · 48 TOPS · 400G", "IP67 ANODIZED · 12V 65W", (230, 169, 75))
    gen_serial_plate(paths["plate_gbx"], "OPO · GEARBOX", "SEC-3281252", "RATIO 14:1 · 420 Nm MAX", "ISO-46 OIL · 78 BAR TEST", (99, 197, 218))
    gen_brass_ruler(paths["brass_ruler"])
    gen_pcb_silkscreen(paths["pcb_silk"])
    gen_hazard_chevron(paths["hazard_stripe"])
    gen_safety_placard(paths["placard_mag"])
    return paths


if __name__ == "__main__":
    out = gen_all_v4_textures()
    for k, p in out.items():
        print(f"[V4-TEX] {k}: {p} ({p.stat().st_size / 1024:.1f} KB)")
