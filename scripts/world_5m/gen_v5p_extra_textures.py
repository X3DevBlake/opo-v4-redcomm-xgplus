#!/usr/bin/env python3
"""Generates 3 extra pure-code PIL textures for OPO v5+ New OPO CAD showcase:
  - watch_chrono_dial.png (1024x1024)
  - oled_opo_ui.png (1024x640)
  - opo_nameplate_v5p.png (512x256)
Saved directly into media/opo_5m_shared_lib_v5p/textures/.
"""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent.parent
TEX_DIR = REPO / "media" / "opo_5m_shared_lib_v5p" / "textures"


def _font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def gen_watch_dial(out_path: Path):
    s = 1024
    cx = cy = s // 2
    img = Image.new("RGB", (s, s), (8, 16, 30))
    px = img.load()
    # Radial sunburst Prussian-navy dial
    for y in range(s):
        dy = y - cy
        for x in range(s):
            dx = x - cx
            r = math.hypot(dx, dy) / (s * 0.5)
            ang = math.atan2(dy, dx)
            burst = 0.5 + 0.5 * math.sin(ang * 2.0 - 0.7) ** 2
            vig = max(0.28, 1.0 - 0.65 * (r ** 1.6))
            br = (0.045 + 0.08 * burst) * vig
            bg = (0.10 + 0.14 * burst) * vig
            bb = (0.20 + 0.24 * burst) * vig
            px[x, y] = (int(br * 255), int(bg * 255), int(bb * 255))

    d = ImageDraw.Draw(img)
    # Concentric chapter ring & minute rail
    d.ellipse((34, 34, s - 34, s - 34), outline=(28, 48, 78), width=10)
    d.ellipse((58, 58, s - 58, s - 58), outline=(175, 198, 224), width=3)
    for m in range(60):
        a = math.radians(m * 6 - 90)
        ca, sa = math.cos(a), math.sin(a)
        r_out = 452
        r_in = 420 if m % 5 == 0 else 436
        col = (232, 240, 248) if m % 5 == 0 else (130, 155, 185)
        w = 5 if m % 5 == 0 else 2
        d.line((cx + ca * r_in, cy + sa * r_in, cx + ca * r_out, cy + sa * r_out), fill=col, width=w)
        if m % 5 == 0:
            # Luminous baton marker
            r0, r1 = 342, 408
            half_w = 14 if m % 15 == 0 else 10
            nx, ny = -sa * half_w, ca * half_w
            pts = [
                (cx + ca * r0 - nx, cy + sa * r0 - ny),
                (cx + ca * r1 - nx, cy + sa * r1 - ny),
                (cx + ca * r1 + nx, cy + sa * r1 + ny),
                (cx + ca * r0 + nx, cy + sa * r0 + ny),
            ]
            d.polygon(pts, fill=(224, 246, 242), outline=(190, 205, 220))

    # 3 recessed sub-dials (9, 6, 3)
    for sx, sy, sr, lbl, val_ang in (
        (cx - 178, cy + 10, 108, "60", -40),
        (cx, cy + 178, 108, "12", 150),
        (cx + 178, cy + 10, 108, "30", -115),
    ):
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(9, 17, 31), outline=(135, 160, 190), width=4)
        for t in range(12):
            ta = math.radians(t * 30 - 90)
            r0 = sr - (18 if t % 3 == 0 else 11)
            d.line((sx + math.cos(ta) * r0, sy + math.sin(ta) * r0, sx + math.cos(ta) * (sr - 4), sy + math.sin(ta) * (sr - 4)),
                   fill=(205, 220, 236), width=3 if t % 3 == 0 else 2)
        d.text((sx, sy - sr + 28), lbl, fill=(195, 212, 230), font=_font(20, True), anchor="mm")
        va = math.radians(val_ang)
        d.line((sx, sy, sx + math.cos(va) * (sr - 20), sy + math.sin(va) * (sr - 20)), fill=(235, 68, 52), width=4)
        d.ellipse((sx - 7, sy - 7, sx + 7, sy + 7), fill=(210, 220, 232))

    # Date window at 4:30
    d.rectangle((cx + 148, cy + 150, cx + 218, cy + 202), fill=(232, 236, 240), outline=(165, 180, 198), width=4)
    d.text((cx + 183, cy + 176), "27", fill=(18, 24, 34), font=_font(30, True), anchor="mm")

    # Brand typography
    d.text((cx, cy - 196), "OPO", fill=(238, 244, 250), font=_font(56, True), anchor="mm")
    d.text((cx, cy - 144), "CHRONO · 300M", fill=(120, 210, 235), font=_font(22, True), anchor="mm")
    d.text((cx, cy - 114), "AUTOMATIC · TITANIUM", fill=(155, 178, 204), font=_font(16, False), anchor="mm")

    # Hour hand (10:10 iconic pose) & Minute hand
    for ang_deg, length, tail, hw in ((-144, 250, 48, 17), (-30, 358, 62, 13)):
        a = math.radians(ang_deg)
        ca, sa = math.cos(a), math.sin(a)
        nx, ny = -sa, ca
        pts = [
            (cx - ca * tail - nx * (hw * 0.55), cy - sa * tail - ny * (hw * 0.55)),
            (cx + ca * (length - 44) - nx * hw, cy + sa * (length - 44) - ny * hw),
            (cx + ca * length, cy + sa * length),
            (cx + ca * (length - 44) + nx * hw, cy + sa * (length - 44) + ny * hw),
            (cx - ca * tail + nx * (hw * 0.55), cy - sa * tail + ny * (hw * 0.55)),
        ]
        d.polygon(pts, fill=(224, 232, 242), outline=(92, 108, 128))
        # Lume strip
        d.line((cx + ca * 48, cy + sa * 48, cx + ca * (length - 62), cy + sa * (length - 62)), fill=(196, 252, 242), width=max(4, hw - 7))

    # Red chrono seconds hand
    sa_s = math.radians(-88)
    d.line((cx - math.cos(sa_s) * 86, cy - math.sin(sa_s) * 86, cx + math.cos(sa_s) * 412, cy + math.sin(sa_s) * 412), fill=(235, 52, 42), width=5)
    d.ellipse((cx - 18, cy - 18, cx + 18, cy + 18), fill=(225, 232, 240), outline=(80, 96, 118), width=4)
    d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=(235, 52, 42))

    img.save(out_path, optimize=True)


def gen_oled_ui(out_path: Path):
    w, h = 1024, 640
    img = Image.new("RGB", (w, h), (5, 10, 20))
    px = img.load()
    for y in range(h):
        ny = (y / h - 0.5) * 2.0
        for x in range(w):
            nx = (x / w - 0.5) * 2.0
            d0 = math.hypot(nx * 0.9, ny * 1.1)
            glow = math.exp(-d0 * d0 * 3.1)
            glow2 = math.exp(-((nx + 0.55) ** 2 + (ny + 0.35) ** 2) * 3.8)
            r = 5 + 16 * glow + 12 * glow2
            g = 12 + 78 * glow + 34 * glow2
            b = 26 + 138 * glow + 82 * glow2
            px[x, y] = (min(255, int(r)), min(255, int(g)), min(255, int(b)))

    d = ImageDraw.Draw(img)
    # Subtle micro grid
    for gx in range(0, w, 48):
        d.line((gx, 0, gx, h), fill=(16, 40, 68), width=1)
    for gy in range(0, h, 48):
        d.line((0, gy, w, gy), fill=(16, 40, 68), width=1)

    # Top status bar
    d.rectangle((0, 0, w, 52), fill=(8, 18, 34))
    d.line((0, 52, w, 52), fill=(36, 152, 208), width=2)
    d.text((28, 26), "OPO OS v5+  //  REDCOMM XG+  ·  CORE TELEMETRY", fill=(182, 232, 250), font=_font(18, True), anchor="lm")
    d.text((w - 28, 26), "5,000,000 SECTORS  ·  NOMINAL", fill=(94, 240, 198), font=_font(16, True), anchor="rm")

    # Center orbital wireframe rings
    cx, cy = w // 2, h // 2 + 12
    for rr, col, lw in ((210, (24, 118, 178), 2), (168, (48, 186, 232), 3), (124, (84, 224, 242), 2), (76, (255, 176, 68), 2)):
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=col, width=lw)
    for a_deg in range(0, 360, 30):
        a = math.radians(a_deg)
        d.line((cx + math.cos(a) * 124, cy + math.sin(a) * 124, cx + math.cos(a) * 210, cy + math.sin(a) * 210), fill=(32, 130, 180), width=1)
    d.ellipse((cx - 42, cy - 42, cx + 42, cy + 42), fill=(18, 86, 138), outline=(120, 235, 255), width=3)
    d.text((cx, cy), "OPO", fill=(238, 250, 255), font=_font(28, True), anchor="mm")

    # Left & right telemetry cards
    for (x0, y0, x1, y1, title, big, bar_f, bc) in (
        (36, 92, 258, 238, "OPTICAL LINK", "800 GbE", 0.88, (54, 220, 255)),
        (36, 264, 258, 410, "THERMAL CORE", "29.4 °C", 0.62, (94, 242, 184)),
        (36, 436, 258, 582, "CNSA 2.0", "ML-KEM", 0.96, (108, 198, 255)),
        (w - 258, 92, w - 36, 238, "MESH QUALITY", "V5+ CIN", 0.94, (255, 194, 86)),
        (w - 258, 264, w - 36, 410, "SHARED ATLAS", "435 KB", 0.72, (74, 230, 248)),
        (w - 258, 436, w - 36, 582, "NEW CAD", "110 / 110", 1.0, (98, 246, 178)),
    ):
        d.rounded_rectangle((x0, y0, x1, y1), radius=12, fill=(10, 24, 44), outline=(38, 128, 182), width=2)
        d.text((x0 + 18, y0 + 28), title, fill=(122, 186, 224), font=_font(15, True), anchor="lm")
        d.text((x0 + 18, y0 + 78), big, fill=(232, 246, 255), font=_font(34, True), anchor="lm")
        d.rounded_rectangle((x0 + 18, y1 - 30, x1 - 18, y1 - 18), radius=6, fill=(18, 42, 68))
        bx = x0 + 18 + int((x1 - x0 - 36) * bar_f)
        d.rounded_rectangle((x0 + 18, y1 - 30, bx, y1 - 18), radius=6, fill=bc)

    # Bottom spectrum bar
    for i in range(44):
        bx = 282 + i * 10.5
        amp = 10 + 26 * (0.5 + 0.5 * math.sin(i * 0.45)) * (0.6 + 0.4 * math.cos(i * 0.17))
        d.rectangle((bx, 586 - amp, bx + 6, 586), fill=(48, 206, 245))

    img.save(out_path, optimize=True)


def gen_nameplate(out_path: Path):
    w, h = 512, 256
    img = Image.new("RGB", (w, h), (34, 42, 54))
    d = ImageDraw.Draw(img)
    for y in range(h):
        v = 36 + int(8 * math.sin(y * 0.9) + 12 * (y / h))
        d.line((0, y, w, y), fill=(v, v + 6, v + 14))
    d.rounded_rectangle((14, 14, w - 14, h - 14), radius=16, outline=(188, 206, 226), width=5)
    for cx, cy in ((38, 38), (w - 38, 38), (38, h - 38), (w - 38, h - 38)):
        d.ellipse((cx - 10, cy - 10, cx + 10, cy + 10), fill=(155, 170, 188), outline=(22, 28, 36), width=3)
    d.text((w // 2, 102), "OPO", fill=(238, 245, 252), font=_font(76, True), anchor="mm")
    d.line((108, 152, w - 108, 152), fill=(86, 210, 242), width=4)
    d.text((w // 2, 188), "V5+ CINEMA  ·  PURE CODE CAD", fill=(182, 204, 224), font=_font(22, True), anchor="mm")
    img.save(out_path, optimize=True)


def main():
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    gen_watch_dial(TEX_DIR / "watch_chrono_dial.png")
    gen_oled_ui(TEX_DIR / "oled_opo_ui.png")
    gen_nameplate(TEX_DIR / "opo_nameplate_v5p.png")
    for fn in ("watch_chrono_dial.png", "oled_opo_ui.png", "opo_nameplate_v5p.png"):
        p = TEX_DIR / fn
        print(f"[TEX] {fn}: {p.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
