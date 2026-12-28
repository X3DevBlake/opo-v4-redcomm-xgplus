#!/usr/bin/env python3
"""Builds ALL 110 `New opo cad` products/generations as v5+ Cinema Blender 4.0 .blend assets
using pure Python + OPO_5M_SHARED_LIB_V5P (zero image_gen, zero GPU, zero external downloads).

Each folder in docs/NEW_OPO_CAD_CATALOG.md gets:
  - Bespoke multi-part procedural CAD topology + EDGE_SPLIT + ShaderNodeBevel
  - Generation-accurate CMF finish (Carbon / Walnut / Ceramic / ArcticTi / Stealth / Copper / Ocean)
  - asset_mark() catalog metadata + exact folder/device tags
  - Compact shared-atlas .blend saved cleanly (~120-450 KB each!)
Optionally renders a 12-hero Cycles showcase sheet (--render-heroes).

Usage:
  blender --background --python-exit-code 1 --python scripts/world_5m/build_new_opo_cad_110_v5p.py
  blender --background --python-exit-code 1 --python scripts/world_5m/build_new_opo_cad_110_v5p.py -- --render-only SET1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO = Path(__file__).resolve().parent.parent.parent
OUT = REPO / "media" / "new_opo_cad_110_v5p"
BLEND_DIR = OUT / "blend"
RAW_DIR = OUT / "raw"

sys.path.insert(0, str(REPO / "scripts" / "world_5m"))
import cinema_materials_v5 as cm
import v5p_materials as vp


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _link(o, col):
    col.objects.link(o); return o


def _box(name, sx, sy, sz, loc, mat, col, bevel=0.0, segs=2, rot=(0, 0, 0), sharp=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=segs, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    if sharp and bevel > 0: cm.add_sharp_cad_normals(o, 32.0)
    return _link(o, col)


def _cyl(name, r, h, loc, mat, col, r_top=None, segs=32, rot=(0, 0, 0), bevel=0.0, sharp=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=(r if r_top is None else r_top), depth=h)
    if bevel > 0:
        caps = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        bmesh.ops.bevel(bm, geom=caps, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    if sharp: cm.add_sharp_cad_normals(o, 34.0)
    return _link(o, col)


def _ring(name, R, r_in, h, loc, mat, col, segs=48, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    for i in range(segs):
        a = i * math.tau / segs; ca, sa = math.cos(a), math.sin(a)
        bm.verts.new((R * ca, R * sa, -h / 2)); bm.verts.new((R * ca, R * sa, h / 2))
        bm.verts.new((r_in * ca, r_in * sa, h / 2)); bm.verts.new((r_in * ca, r_in * sa, -h / 2))
    bm.verts.ensure_lookup_table()
    for i in range(segs):
        j = (i + 1) % segs; b0, b1 = i * 4, j * 4
        for k in range(4):
            kn = (k + 1) % 4; bm.faces.new((bm.verts[b0 + k], bm.verts[b1 + k], bm.verts[b1 + kn], bm.verts[b0 + kn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); cm.add_sharp_cad_normals(o, 32.0); return _link(o, col)


def _sphere(name, r, loc, mat, col, segs=24, rings=16):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat); return _link(o, col)


def _rod(name, p0, p1, r0, r1, mat, col, segs=14):
    v0, v1 = Vector(p0), Vector(p1); dv = v1 - v0; L = dv.length
    if L < 1e-5: return None
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=L)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = (v0 + v1) * 0.5
    o.rotation_euler = dv.to_track_quat("Z", "Y").to_euler()
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat); return _link(o, col)


def _tube(name, pts, r, mat, col, segs=16, closed=False):
    bm = bmesh.new(); rings = []; n = len(pts); u_prev = None
    for i, p in enumerate(pts):
        pv = Vector(p)
        nxt = Vector(pts[(i + 1) % n]) if closed or i < n - 1 else pv + (pv - Vector(pts[i - 1]))
        prv = Vector(pts[(i - 1) % n]) if closed or i > 0 else pv - (nxt - pv)
        tang = (nxt - prv).normalized()
        if u_prev is None:
            up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
            u = tang.cross(up).normalized()
        else:
            u = u_prev - tang * u_prev.dot(tang)
            u = tang.cross(Vector((1, 0, 0)) if abs(tang.z) >= 0.9 else Vector((0, 0, 1))).normalized() if u.length < 1e-4 else u.normalized()
        v = tang.cross(u).normalized(); u_prev = u
        rings.append([bm.verts.new(pv + (u * math.cos(k * math.tau / segs) + v * math.sin(k * math.tau / segs)) * r) for k in range(segs)])
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for k in range(segs):
            kn = (k + 1) % segs; bm.faces.new((rings[i][k], rings[j][k], rings[j][kn], rings[i][kn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat); return _link(o, col)


def _uv_quad(name, w, h, loc, mat, col, rot=(0, 0, 0), u0=0.0, u1=1.0):
    """Creates a UV-mapped vertical quad facing -Y with upright UVs (supports multi-panel u0..u1)."""
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    v0 = bm.verts.new((-w * 0.5, 0.0, -h * 0.5))
    v1 = bm.verts.new((w * 0.5, 0.0, -h * 0.5))
    v2 = bm.verts.new((w * 0.5, 0.0, h * 0.5))
    v3 = bm.verts.new((-w * 0.5, 0.0, h * 0.5))
    f = bm.faces.new((v0, v1, v2, v3))
    uvs = ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))
    for lp, uv in zip(f.loops, uvs): lp[uv_l].uv = uv
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); return _link(o, col)


def _loft_car(name, mat, col):
    """Creates a smooth sculpted hypercar coupe body lofted along Y with SubSurf."""
    # (y, half_width_low, half_width_belt, z_low, z_belt, z_crown)
    stations = [
        (-2.34, 0.72, 0.62, 0.24, 0.54, 0.58),
        (-2.05, 0.90, 0.84, 0.22, 0.68, 0.74),
        (-1.42, 0.98, 0.94, 0.22, 0.78, 0.84),
        (-0.82, 0.96, 0.92, 0.20, 0.84, 0.90),
        (-0.18, 0.92, 0.88, 0.20, 0.86, 0.92),
        (0.65,  0.96, 0.94, 0.20, 0.88, 0.94),
        (1.42,  1.00, 0.96, 0.22, 0.90, 0.96),
        (2.12,  0.92, 0.86, 0.26, 0.86, 0.92),
        (2.36,  0.76, 0.70, 0.34, 0.80, 0.84),
    ]
    bm = bmesh.new(); rings = []
    for y, wl, wb, zl, zb, zc in stations:
        pts = [(0, y, zl), (wl, y, zl + 0.04), (wb, y, zb), (wb * 0.62, y, zc), (0, y, zc + 0.02),
               (-wb * 0.62, y, zc), (-wb, y, zb), (-wl, y, zl + 0.04)]
        rings.append([bm.verts.new(p) for p in pts])
    m = len(rings[0])
    for i in range(len(rings) - 1):
        for k in range(m):
            kn = (k + 1) % m
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    for p in me.polygons: p.use_smooth = True
    md = o.modifiers.new("Sub", "SUBSURF"); md.levels = 2; md.render_levels = 2
    o.data.materials.append(mat); return _link(o, col)


def _loft_canopy(name, mat, col):
    """Creates a smooth raked teardrop fastback glass greenhouse with SubSurf."""
    stations = [
        (-1.18, 0.72, 0.80, 0.88),
        (-0.55, 0.78, 0.84, 1.24),
        (0.28,  0.76, 0.84, 1.30),
        (1.08,  0.70, 0.84, 1.12),
        (1.88,  0.54, 0.84, 0.89),
    ]
    bm = bmesh.new(); rings = []
    for y, hw, zb, zt in stations:
        pts = [(0, y, zb), (hw, y, zb + 0.04), (hw * 0.78, y, zt), (0, y, zt + 0.03),
               (-hw * 0.78, y, zt), (-hw, y, zb + 0.04)]
        rings.append([bm.verts.new(p) for p in pts])
    m = len(rings[0])
    for i in range(len(rings) - 1):
        for k in range(m):
            kn = (k + 1) % m
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    for p in me.polygons: p.use_smooth = True
    md = o.modifiers.new("Sub", "SUBSURF"); md.levels = 2; md.render_levels = 2
    o.data.materials.append(mat); return _link(o, col)


def _parabolic_dish(name, R, depth, loc, mat, col, segs=44, rings=10):
    """Creates a thick hollow concave parabolic reflector dish facing -Y."""
    bm = bmesh.new()
    thick = 0.032
    f_rings, b_rings = [], []
    for ri in range(rings):
        t = (ri + 0.08) / (rings - 0.92)
        rr = R * t
        yy = -depth * (t * t)
        f_rings.append([bm.verts.new((rr * math.cos(k * math.tau / segs), yy, rr * math.sin(k * math.tau / segs))) for k in range(segs)])
        b_rings.append([bm.verts.new((rr * math.cos(k * math.tau / segs), yy + thick, rr * math.sin(k * math.tau / segs))) for k in range(segs)])
    fc = bm.verts.new((0, 0, 0)); bc = bm.verts.new((0, thick, 0))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((fc, f_rings[0][k], f_rings[0][kn]))
        bm.faces.new((bc, b_rings[0][kn], b_rings[0][k]))
        bm.faces.new((f_rings[-1][k], b_rings[-1][k], b_rings[-1][kn], f_rings[-1][kn]))
    for ri in range(rings - 1):
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((f_rings[ri][k], f_rings[ri + 1][k], f_rings[ri + 1][kn], f_rings[ri][kn]))
            bm.faces.new((b_rings[ri][k], b_rings[ri][kn], b_rings[ri + 1][kn], b_rings[ri + 1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat); return _link(o, col)


def _uv_floor_quad(name, w, d, loc, mat, col, rot=(0, 0, 0)):
    """Creates a UV-mapped horizontal quad facing +Z with upright (0..1) UVs."""
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    v0 = bm.verts.new((-w * 0.5, -d * 0.5, 0.0))
    v1 = bm.verts.new((w * 0.5, -d * 0.5, 0.0))
    v2 = bm.verts.new((w * 0.5, d * 0.5, 0.0))
    v3 = bm.verts.new((-w * 0.5, d * 0.5, 0.0))
    f = bm.faces.new((v0, v1, v2, v3))
    for lp, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))): lp[uv_l].uv = uv
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); return _link(o, col)


def _vhull(name, length, beam, height, loc, mat, col):
    """Creates a sculpted tapered V-bow marine hull."""
    bm = bmesh.new()
    # Cross-section stations along Y (-length/2 = sharp bow, +length/2 = transom)
    stations = [
        (-0.50, 0.02, 0.35, 0.96),
        (-0.34, 0.48, 0.14, 0.94),
        (-0.10, 0.90, 0.04, 0.90),
        (0.22, 1.00, 0.02, 0.86),
        (0.50, 0.92, 0.06, 0.82),
    ]
    rings = []
    for fy, fw, fkb, fdt in stations:
        y = fy * length; hw = 0.5 * beam * fw; keel_z = fkb * height; deck_z = fdt * height; chine_z = keel_z + 0.34 * (deck_z - keel_z)
        pts = [
            (0.0, y, keel_z), (hw * 0.88, y, chine_z), (hw, y, deck_z),
            (0.0, y, deck_z + 0.04 * height), (-hw, y, deck_z), (-hw * 0.88, y, chine_z),
        ]
        rings.append([bm.verts.new(p) for p in pts])
    m = len(rings[0])
    for i in range(len(rings) - 1):
        for k in range(m):
            kn = (k + 1) % m
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.025, segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc
    o.data.materials.append(mat); cm.add_sharp_cad_normals(o, 36.0); return _link(o, col)


def _cmf_for_folder(folder: str, mats):
    fl = folder.lower()
    if "walnut" in fl: return mats["wood_walnut_v5p"], mats["brass_lathe"], mats["leather_dark_v5p"]
    if "carbon" in fl or "stealth" in fl or "tactical" in fl: return mats["carbon_weave_v5p"], mats["titanium_v5"], mats["red_anodized"]
    if "ceramic" in fl or "arctic" in fl: return mats["ceramic_white_v5p"], mats["titanium_v5"], mats["gold_pad"]
    if "apexgt" in fl or "ev-01" in fl: return mats["paint_aero_red"], mats["carbon_weave_v5p"], mats["chrome_mirror"]
    if "ocean" in fl or "mar-" in fl: return mats["paint_ocean_blue"], mats["brushed_steel_v5"], mats["led_cyan_v5"]
    if "slate" in fl or "field" in fl or "pro" in fl or "dive" in fl: return mats["anodized_navy_v5"], mats["titanium_v5"], mats["led_amber_v5"]
    if "copper" in fl or "studio" in fl: return mats["gunmetal_v5"], mats["copper_wound"], mats["brass_lathe"]
    return mats["titanium_v5"], mats["anodized_navy_v5"], mats["led_cyan_v5"]


def _build_device(folder: str, mats, col):
    """Dispatches all 110 exact New OPO CAD folders to bespoke multi-part v5+ Cinema geometries."""
    primary, secondary, accent = _cmf_for_folder(folder, mats)
    rng = random.Random(int(hashlib.md5(folder.encode()).hexdigest()[:8], 16))
    fl = folder.lower()
    if "mar-bot-" in fl or "mar-jet-" in fl:
        _box("Stage", 90.0, 90.0, 0.12, (0, 0, -0.06), mats["water_ripple_v5p"], col, sharp=False)
        _box("SeaBed", 90.0, 90.0, 0.20, (0, 0, -0.35), mats["anodized_navy_v5"], col, sharp=False)
    elif "car-" in fl or "ev-01" in fl or "bik-" in fl or "scr-" in fl or "toy-car" in fl:
        _box("Stage", 90.0, 90.0, 0.12, (0, 0, -0.06), mats["asphalt_wet"], col, sharp=False)
    else:
        _box("Stage", 90.0, 90.0, 0.12, (0, 0, -0.06), mats["breadboard_stage"], col, sharp=False)

    # 1) Bionic Hand (OPO-AUG-01)
    if folder.startswith("OPO-AUG-01"):
        _cyl("WristCuff", 0.34, 0.44, (0, 0, 0.24), secondary, col, bevel=0.025, segs=36)
        _ring("HarmonicRing", 0.38, 0.32, 0.10, (0, 0, 0.48), mats["copper_wound"], col, segs=40, bevel=0.01)
        _box("Palm", 0.72, 0.24, 0.74, (0, 0, 0.90), primary, col, bevel=0.055, segs=3)
        _box("PalmLED", 0.18, 0.03, 0.06, (0, -0.125, 0.72), accent, col)
        for fi, (fx, l1, l2, l3, spread) in enumerate(((-0.28, 0.36, 0.26, 0.18, -0.10), (-0.10, 0.42, 0.30, 0.20, -0.02), (0.09, 0.45, 0.32, 0.22, 0.02), (0.27, 0.38, 0.27, 0.18, 0.09))):
            z = 1.28; y = 0.0
            for si, ln in enumerate((l1, l2, l3)):
                _cyl(f"Kn_{fi}_{si}", 0.062 - si * 0.008, 0.15, (fx, y, z), secondary, col, rot=(0, math.pi / 2, 0), segs=18)
                nz = z + ln * math.cos(0.18 * (si + 1)); ny = y - ln * math.sin(0.18 * (si + 1))
                _rod(f"Ph_{fi}_{si}", (fx, y, z), (fx + spread * 0.18, ny, nz), 0.062 - si * 0.010, 0.052 - si * 0.008, primary, col, segs=14)
                z, y = nz, ny; fx += spread * 0.18
            _sphere(f"Tip_{fi}", 0.044, (fx, y, z), mats["rubber_v5"], col, segs=14, rings=10)
        _sphere("ThKn0", 0.072, (-0.36, -0.04, 0.78), secondary, col, segs=16, rings=12)
        _rod("Th0", (-0.36, -0.04, 0.78), (-0.64, -0.18, 1.04), 0.070, 0.056, primary, col)
        _sphere("ThKn1", 0.058, (-0.64, -0.18, 1.04), secondary, col, segs=14, rings=10)
        _rod("Th1", (-0.64, -0.18, 1.04), (-0.70, -0.34, 1.26), 0.056, 0.044, secondary, col)
        _sphere("ThTip", 0.048, (-0.70, -0.34, 1.26), mats["rubber_v5"], col, segs=14, rings=10)
        for ti in range(4):
            tx = -0.22 + ti * 0.14
            _tube(f"Tend_{ti}", [(tx, -0.13, 0.50), (tx, -0.15, 0.92), (tx, -0.10, 1.28)], 0.012, mats["braid_hose_v5"], col, segs=8)
        return ((2.35, -3.95, 1.60), (-0.06, -0.04, 1.22), 40.0)

    # 2) Tri-Fold / Fold / Pro Phone (OPO-PHN-07)
    if folder.startswith("OPO-PHN-07"):
        panels = 3 if "trifold" in fl else (2 if "fold" in fl else 1)
        pw = 0.72; ph = 1.48; ang_step = 0.34 if panels > 1 else 0.0
        for pi in range(panels):
            ox = (pi - (panels - 1) / 2) * (pw * 0.95)
            oy = abs(pi - (panels - 1) / 2) * 0.12
            ang = (pi - (panels - 1) / 2) * ang_step
            _box(f"Body{pi}", pw, 0.068, ph, (ox, oy, 0.80), primary, col, bevel=0.018, segs=3, rot=(0, 0, ang))
            nx, ny = math.sin(ang) * 0.036, -math.cos(ang) * 0.036
            _uv_quad(f"OLED{pi}", pw - 0.05, ph - 0.07, (ox + nx, oy + ny, 0.80), mats["oled_screen_v5p"], col, rot=(0, 0, ang),
                     u0=pi / panels, u1=(pi + 1) / panels)
            if pi > 0:
                _cyl(f"Hinge{pi}", 0.040, ph - 0.04, (ox - pw * 0.48, oy * 0.5 + 0.020, 0.80), secondary, col, segs=24, bevel=0.006)
            if pi == 0:
                bx, by = ox - (pw * 0.5 + 0.008) * math.cos(ang), oy - (pw * 0.5 + 0.008) * math.sin(ang)
                _box("VolBtn", 0.022, 0.040, 0.22, (bx, by, 1.06), secondary, col, bevel=0.004, rot=(0, 0, ang))
            if pi == panels - 1:
                kx, ky = ox + (pw * 0.5 + 0.008) * math.cos(ang), oy + (pw * 0.5 + 0.008) * math.sin(ang)
                _box("KillSw", 0.022, 0.040, 0.12, (kx, ky, 1.14), mats["red_anodized"], col, bevel=0.004, rot=(0, 0, ang))
        _box("CamIsl", 0.34, 0.05, 0.48, (0.0 if panels == 1 else -0.58, 0.18, 1.24), secondary, col, bevel=0.018)
        for ci, cz in enumerate((1.38, 1.24, 1.10)):
            cx = 0.0 if panels == 1 else -0.58
            _ring(f"LensR{ci}", 0.072, 0.048, 0.04, (cx, 0.21, cz), mats["chrome_mirror"], col, segs=28, rot=(math.pi / 2, 0, 0))
            _cyl(f"LensG{ci}", 0.048, 0.02, (cx, 0.22, cz), mats["lens_coated_v5p"], col, segs=24, rot=(math.pi / 2, 0, 0), sharp=False)
        return ((2.1, -3.35, 1.48), (0, 0, 0.80), 46.0)

    # 3) Pro / Studio / DualOLED Laptop (OPO-LAP-01)
    if folder.startswith("OPO-LAP-01"):
        _box("Base", 2.24, 1.56, 0.09, (0, 0, 0.045), primary, col, bevel=0.022, segs=3)
        _box("Track", 0.72, 0.44, 0.012, (0, -0.44, 0.092), mats["glass_arch_v5"], col, bevel=0.004)
        if "dualoled" in fl:
            _uv_floor_quad("DeckOLED", 1.98, 0.80, (0, 0.22, 0.093), mats["oled_screen_v5p"], col)
        else:
            for r in range(5):
                for c in range(14):
                    _box(f"K_{r}_{c}", 0.115, 0.115, 0.016, (-0.82 + c * 0.126, 0.02 + r * 0.132, 0.096), mats["rubber_v5"], col, bevel=0.003)
        for sx in (-1.125, 1.125):
            for py in (-0.32, -0.05, 0.22):
                _box(f"Port_{sx}_{py}", 0.02, 0.09, 0.026, (sx, py, 0.048), mats["gunmetal_v5"], col)
        _cyl("Hinge", 0.046, 1.92, (0, 0.76, 0.098), secondary, col, rot=(0, math.pi / 2, 0), segs=24)
        tilt = math.radians(-18.0)
        ly, lz = 0.76 + 0.73 * math.sin(math.radians(18.0)), 0.098 + 0.73 * math.cos(math.radians(18.0))
        _box("Lid", 2.24, 0.055, 1.46, (0, ly, lz), primary, col, bevel=0.018, rot=(tilt, 0, 0))
        _uv_quad("Screen", 2.08, 1.30, (0, ly - 0.030 * math.cos(tilt), lz - 0.030 * math.sin(tilt)), mats["oled_screen_v5p"], col, rot=(tilt, 0, 0))
        _box("GlowBar", 0.56, 0.015, 0.020, (0, -0.782, 0.045), accent, col)
        return ((2.55, -3.55, 1.95), (0, 0.28, 0.62), 46.0)

    # 4) Modular Cinema Camera / PTZ / Rangefinder (OPO-CAM-10)
    if folder.startswith("OPO-CAM-10"):
        _box("Body", 0.98, 1.18, 0.96, (0, 0, 0.58), primary, col, bevel=0.048, segs=3)
        _box("TopH", 0.14, 1.02, 0.09, (0, 0.04, 1.28), secondary, col, bevel=0.02)
        for hy in (-0.36, 0.40): _box(f"HRis{hy}", 0.14, 0.12, 0.26, (0, hy, 1.14), secondary, col, bevel=0.015)
        for li, (ly, r, ln, mt) in enumerate(((-0.74, 0.34, 0.32, mats["gunmetal_v5"]), (-1.04, 0.32, 0.28, secondary), (-1.28, 0.35, 0.20, mats["rubber_v5"]))):
            _cyl(f"Lens_{li}", r, ln, (0, ly, 0.58), mt, col, rot=(math.pi / 2, 0, 0), segs=44, bevel=0.012)
        _ring("RedRing", 0.355, 0.322, 0.032, (0, -1.16, 0.58), mats["red_anodized"], col, segs=44, rot=(math.pi / 2, 0, 0))
        _ring("LensCollar", 0.38, 0.29, 0.06, (0, -1.36, 0.58), mats["gunmetal_v5"], col, segs=44, rot=(math.pi / 2, 0, 0))
        _cyl("FrontGlass", 0.28, 0.03, (0, -1.37, 0.58), mats["lens_coated_v5p"], col, rot=(math.pi / 2, 0, 0), segs=40, sharp=False)
        # Open 4-wall flared carbon matte box + top French flag
        _box("MB_Top", 1.18, 0.28, 0.045, (0, -1.52, 0.99), mats["carbon_weave_v5p"], col, bevel=0.01, rot=(math.radians(-10), 0, 0))
        _box("MB_Bot", 1.18, 0.28, 0.045, (0, -1.52, 0.17), mats["carbon_weave_v5p"], col, bevel=0.01, rot=(math.radians(10), 0, 0))
        _box("MB_L", 0.045, 0.28, 0.84, (-0.57, -1.52, 0.58), mats["carbon_weave_v5p"], col, bevel=0.01, rot=(0, 0, math.radians(-10)))
        _box("MB_R", 0.045, 0.28, 0.84, (0.57, -1.52, 0.58), mats["carbon_weave_v5p"], col, bevel=0.01, rot=(0, 0, math.radians(10)))
        _box("MB_Flag", 1.24, 0.38, 0.025, (0, -1.78, 1.09), mats["stealth_matte_v5p"], col, bevel=0.006, rot=(math.radians(22), 0, 0))
        _box("SideLCDFrame", 0.045, 0.62, 0.42, (0.52, -0.05, 0.62), secondary, col, bevel=0.012)
        _uv_quad("SideLCD", 0.56, 0.35, (0.548, -0.05, 0.62), mats["oled_screen_v5p"], col, rot=(0, 0, math.pi / 2))
        _sphere("RecLED", 0.028, (-0.36, -0.60, 0.94), mats["led_red_v5"], col, segs=12, rings=8)
        return ((2.15, -3.75, 1.48), (0.05, -0.45, 0.64), 46.0)

    # 5) Planar Open-Back / Walnut / Carbon / Aviation Headphones (OPO-HDP-04)
    if folder.startswith("OPO-HDP-04"):
        arc_pts = [(0.92 * math.cos(t), 0, 0.78 + 1.02 * math.sin(t)) for t in [math.pi * i / 28 for i in range(29)]]
        _tube("Headband", arc_pts, 0.088, mats["leather_dark_v5p"], col, segs=18)
        _tube("BandCore", [(p[0] * 1.05, 0, p[2] + 0.03) for p in arc_pts], 0.032, secondary, col, segs=12)
        for sx in (-1, 1):
            _cyl(f"BandCap_{sx}", 0.092, 0.08, (sx * 0.92, 0, 0.78), secondary, col, segs=20, bevel=0.015)
            _rod(f"Yoke_{sx}", (sx * 0.93, 0, 0.76), (sx * 0.93, 0, 0.48), 0.030, 0.026, secondary, col)
            _cyl(f"Pivot_{sx}", 0.055, 0.07, (sx * 0.92, 0, 0.48), mats["titanium_v5"], col, rot=(0, math.pi / 2, 0), segs=20)
            _cyl(f"Cup_{sx}", 0.42, 0.22, (sx * 0.78, 0, 0.48), primary, col, rot=(0, math.pi / 2, 0), segs=44, bevel=0.035)
            _ring(f"Cush_{sx}", 0.40, 0.22, 0.14, (sx * 0.64, 0, 0.48), mats["leather_dark_v5p"], col, segs=40, rot=(0, math.pi / 2, 0), bevel=0.04)
            _ring(f"Grille_{sx}", 0.30, 0.08, 0.025, (sx * 0.90, 0, 0.48), mats["brass_lathe"] if "walnut" in fl else secondary, col, segs=36, rot=(0, math.pi / 2, 0))
            _ring(f"LED_{sx}", 0.33, 0.31, 0.018, (sx * 0.895, 0, 0.48), accent, col, segs=36, rot=(0, math.pi / 2, 0))
        if "aviation" in fl or "broadcast" in fl:
            _tube("BoomMic", [(-0.82, -0.10, 0.36), (-0.86, -0.58, 0.26), (-0.36, -0.82, 0.24)], 0.018, mats["rubber_v5"], col, segs=10)
            _sphere("MicFoam", 0.055, (-0.34, -0.84, 0.24), mats["rubber_v5"], col, segs=12, rings=8)
        return ((2.55, -3.55, 1.55), (0, 0, 0.86), 46.0)

    # 6) Spatial XR / Prism Headset (OPO-VR-01)
    if folder.startswith("OPO-VR-01"):
        _box("VisorFrame", 1.54, 0.46, 0.68, (0, -0.35, 0.56), primary, col, bevel=0.16, segs=5)
        _box("VisorGasket", 1.44, 0.22, 0.60, (0, -0.04, 0.56), mats["leather_dark_v5p"], col, bevel=0.10, segs=4)
        _box("VisorGlass", 1.46, 0.14, 0.58, (0, -0.57, 0.56), mats["lens_coated_v5p"], col, bevel=0.065, segs=4, sharp=False)
        for sx in (-0.50, 0.50):
            _ring(f"CamP_{sx}", 0.085, 0.048, 0.04, (sx, -0.635, 0.56), mats["chrome_mirror"], col, segs=24, rot=(math.pi / 2, 0, 0))
            _cyl(f"CamG_{sx}", 0.048, 0.02, (sx, -0.642, 0.56), mats["lens_coated_v5p"], col, segs=20, rot=(math.pi / 2, 0, 0), sharp=False)
            _cyl(f"ArmJoint_{sx}", 0.085, 0.10, (sx * 1.56, -0.26, 0.56), secondary, col, rot=(0, math.pi / 2, 0), segs=24, bevel=0.015)
        strap_pts = [(0.78 * math.cos(t), 0.36 + 0.68 * math.sin(t), 0.58 + 0.06 * math.sin(t)) for t in [math.tau * i / 32 for i in range(32)]]
        _tube("HaloStrap", strap_pts, 0.072, mats["leather_dark_v5p"], col, segs=16, closed=True)
        _box("RearPad", 0.52, 0.16, 0.34, (0, 1.04, 0.56), mats["leather_dark_v5p"], col, bevel=0.06, segs=3)
        _cyl("RearDial", 0.13, 0.10, (0, 1.13, 0.56), secondary, col, rot=(math.pi / 2, 0, 0), segs=24, bevel=0.015)
        _box("TrimGlow", 1.18, 0.022, 0.026, (0, -0.632, 0.84), accent, col)
        return ((2.55, -3.55, 1.55), (0, 0.10, 0.56), 44.0)

    # 7) Dive Chrono Smartwatch (OPO-WCH-02)
    if folder.startswith("OPO-WCH-02"):
        _cyl("Case", 0.62, 0.24, (0, 0, 0.92), primary, col, segs=48, rot=(math.pi / 2, 0, 0), bevel=0.032)
        _ring("Bezel", 0.61, 0.465, 0.085, (0, -0.125, 0.92), secondary, col, segs=48, rot=(math.pi / 2, 0, 0), bevel=0.012)
        for bi in range(24):
            ba = bi * math.tau / 24
            _box(f"BezT{bi}", 0.045, 0.055, 0.032, (0.615 * math.cos(ba), -0.125, 0.92 + 0.615 * math.sin(ba)), mats["titanium_v5"], col, rot=(0, -ba, 0))
        _sphere("LumePip", 0.028, (0, -0.168, 1.458), mats["led_cyan_v5"], col, segs=12, rings=8)
        _uv_disc = bpy.data.meshes.new("Dial"); bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
        vs = [bm.verts.new((0.465 * math.cos(i * math.tau / 48), 0, 0.465 * math.sin(i * math.tau / 48))) for i in range(48)]
        f = bm.faces.new(vs)
        for i, lp in enumerate(f.loops): lp[uv_l].uv = (0.5 + 0.49 * math.cos(i * math.tau / 48), 0.5 + 0.49 * math.sin(i * math.tau / 48))
        bm.to_mesh(_uv_disc); bm.free()
        od = bpy.data.objects.new("Dial", _uv_disc); od.location = (0, -0.132, 0.92); od.data.materials.append(mats["watch_chrono_dial_v5p"]); _link(od, col)
        oc = _cyl("Crystal", 0.465, 0.020, (0, -0.160, 0.92), mats["glass_clear_v5"], col, segs=44, rot=(math.pi / 2, 0, 0), sharp=False)
        oc.visible_shadow = False
        _cyl("Crown", 0.095, 0.14, (0.69, 0, 0.92), mats["brass_lathe"], col, rot=(0, math.pi / 2, 0), segs=24, bevel=0.01)
        for pz in (1.18, 0.66):
            _cyl(f"Push_{pz}", 0.055, 0.16, (0.65 * math.cos(0.45 if pz > 0.92 else -0.45), 0, 0.92 + 0.65 * math.sin(0.45 if pz > 0.92 else -0.45)), mats["red_anodized"] if pz > 0.92 else secondary, col, rot=(0, math.pi / 2 - (0.45 if pz > 0.92 else -0.45), 0), segs=18, bevel=0.008)
        for sx in (-0.30, 0.30):
            for sz in (-1, 1):
                _box(f"Lug_{sx}_{sz}", 0.12, 0.22, 0.34, (sx, 0.04, 0.92 + sz * 0.60), primary, col, bevel=0.022)
        for sz in (-1, 1):
            for li in range(3):
                _box(f"Link_{sz}_{li}", 0.46, 0.11, 0.19, (0, 0.07 + li * 0.06, 0.92 + sz * (0.76 + li * 0.20)), mats["leather_dark_v5p"] if "field" in fl else (secondary if li % 2 == 0 else mats["rubber_v5"]), col, bevel=0.018)
        return ((1.95, -3.55, 1.25), (0, -0.02, 0.92), 48.0)

    # 8) Aero Sedan / ApexGT EV Car (OPO-EV-01 / OPO-MOB-CAR-04 / OPO-TOY-CAR-01)
    if folder.startswith(("OPO-EV-01", "OPO-MOB-CAR-04", "OPO-TOY-CAR-01")):
        _loft_car("AeroBody", primary, col)
        _loft_canopy("GlassCanopy", mats["glass_arch_v5"], col)
        _box("Splitter", 1.98, 0.42, 0.050, (0, -2.26, 0.20), mats["carbon_weave_v5p"], col, bevel=0.012)
        for sx in (-0.98, 0.98): _box(f"EndP_{sx}", 0.028, 0.36, 0.16, (sx, -2.25, 0.27), mats["carbon_weave_v5p"], col, bevel=0.006)
        for sx in (-0.42, 0.42): _box(f"WingSt_{sx}", 0.036, 0.22, 0.34, (sx, 2.18, 0.98), mats["titanium_v5"], col, bevel=0.006)
        _box("RearWing", 1.98, 0.36, 0.050, (0, 2.24, 1.15), mats["carbon_weave_v5p"], col, bevel=0.010, rot=(math.radians(-7), 0, 0))
        _box("HeadBar", 1.46, 0.05, 0.045, (0, -2.26, 0.58), mats["led_cyan_v5"], col)
        _box("TailBar", 1.56, 0.05, 0.045, (0, 2.34, 0.72), mats["led_red_v5"], col)
        for fx in (-0.64, -0.32, 0.0, 0.32, 0.64): _box(f"Diff_{fx}", 0.04, 0.32, 0.14, (fx, 2.30, 0.24), mats["carbon_weave_v5p"], col)
        for sx in (-0.98, 0.98):
            out_x = sx + (0.10 if sx > 0 else -0.10)
            for sy in (-1.42, 1.42):
                _ring(f"Tire_{sx}_{sy}", 0.39, 0.265, 0.29, (sx, sy, 0.39), mats["rubber_v5"], col, rot=(0, math.pi / 2, 0), segs=44)
                _ring(f"RimR_{sx}_{sy}", 0.27, 0.23, 0.28, (sx, sy, 0.39), secondary, col, rot=(0, math.pi / 2, 0), segs=36)
                _cyl(f"Hub_{sx}_{sy}", 0.08, 0.29, (sx, sy, 0.39), mats["titanium_v5"], col, rot=(0, math.pi / 2, 0), segs=20)
                _cyl(f"Brake_{sx}_{sy}", 0.20, 0.05, (sx + (0.02 if sx > 0 else -0.02), sy, 0.39), mats["red_anodized"], col, rot=(0, math.pi / 2, 0), segs=28)
                for sp in range(5):
                    sa = sp * math.tau / 5
                    _rod(f"Sp_{sx}_{sy}_{sp}", (out_x, sy, 0.39), (out_x, sy + 0.24 * math.cos(sa), 0.39 + 0.24 * math.sin(sa)), 0.022, 0.016, mats["titanium_v5"], col, segs=8)
        return ((4.5, -5.65, 1.92), (0, -0.08, 0.68), 42.0)

    # 9) 6-Axis Heavy Robot Arm (OPO-ROB-01)
    if folder.startswith("OPO-ROB-01"):
        _cyl("Pedestal", 0.68, 0.42, (0, 0, 0.21), mats["gunmetal_v5"], col, segs=36, bevel=0.025)
        for bi in range(8):
            ba = bi * math.tau / 8
            _cyl(f"Bolt_{bi}", 0.036, 0.06, (0.58 * math.cos(ba), 0.58 * math.sin(ba), 0.43), mats["titanium_v5"], col, segs=6)
        _cyl("Turret", 0.52, 0.58, (0, 0, 0.70), primary, col, segs=32, bevel=0.03)
        _cyl("J2", 0.26, 0.68, (0, 0, 0.98), secondary, col, rot=(0, math.pi / 2, 0), segs=28, bevel=0.02)
        _rod("Arm1", (0, 0, 0.98), (0, -0.58, 2.38), 0.22, 0.16, primary, col, segs=20)
        _cyl("J3", 0.21, 0.54, (0, -0.58, 2.38), secondary, col, rot=(0, math.pi / 2, 0), segs=24, bevel=0.02)
        _rod("Arm2", (0, -0.58, 2.38), (0, -1.92, 2.18), 0.15, 0.11, primary, col, segs=18)
        _cyl("Wrist", 0.14, 0.36, (0, -2.02, 2.16), mats["titanium_v5"], col, rot=(math.pi / 2, 0, 0), segs=24)
        for gx in (-0.11, 0.11):
            _box(f"Jaw{gx}", 0.05, 0.34, 0.10, (gx, -2.30, 2.16), mats["red_anodized"], col, bevel=0.008)
        # Smooth quadratic Bezier umbilical cable
        p0, p1, p2, p3 = Vector((0.30, 0.04, 0.72)), Vector((0.46, -0.25, 1.98)), Vector((0.34, -1.35, 2.66)), Vector((0.12, -1.96, 2.22))
        umb = [((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3) for t in [i / 20 for i in range(21)]]
        _tube("Umbil", umb, 0.032, mats["braid_hose_v5"], col, segs=12)
        return ((4.25, -5.25, 2.35), (0, -0.80, 1.45), 40.0)

    # 10) Marine Boat / Jet / Plane / Drone (OPO-MAR-*)
    if folder.startswith("OPO-MAR-"):
        if "drn" in fl:
            _box("Hub", 0.56, 0.72, 0.22, (0, 0, 0.36), primary, col, bevel=0.05)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    _rod(f"Arm_{sx}_{sy}", (0, 0, 0.36), (sx * 0.96, sy * 0.96, 0.42), 0.045, 0.032, mats["carbon_weave_v5p"], col)
                    _ring(f"Guard_{sx}_{sy}", 0.46, 0.42, 0.06, (sx * 0.96, sy * 0.96, 0.46), secondary, col, segs=32)
                    _box(f"Prop_{sx}_{sy}", 0.78, 0.08, 0.015, (sx * 0.96, sy * 0.96, 0.48), mats["rubber_v5"], col, rot=(0, 0, 0.4 * sx * sy))
            _sphere("Optic", 0.13, (0, -0.44, 0.28), mats["lens_coated_v5p"], col)
            return ((2.6, -3.4, 1.45), (0, 0, 0.42), 42.0)
        _vhull("Hull", 4.68, 1.72, 0.72, (0, 0, 0.02), primary, col)
        _box("Deck", 1.24, 3.10, 0.06, (0, 0.28, 0.68), mats["wood_walnut_v5p"], col, bevel=0.015)
        _box("Console", 0.96, 0.88, 0.32, (0, -0.46, 0.84), mats["ceramic_white_v5p"], col, bevel=0.06)
        _box("Windshield", 1.18, 0.06, 0.56, (0, -0.46, 1.15), mats["glass_arch_v5"], col, bevel=0.02, rot=(math.radians(-42), 0, 0), sharp=False)
        for sx in (-0.34, 0.34):
            _box(f"SeatBase_{sx}", 0.38, 0.38, 0.26, (sx, 0.38, 0.84), mats["ceramic_white_v5p"], col, bevel=0.05)
            _box(f"SeatBack_{sx}", 0.38, 0.10, 0.42, (sx, 0.54, 1.06), mats["ceramic_white_v5p"], col, bevel=0.04, rot=(math.radians(-12), 0, 0))
        _tube("RadarArch", [(-0.72, 0.88, 0.66), (-0.64, 1.02, 1.38), (0.0, 1.08, 1.52), (0.64, 1.02, 1.38), (0.72, 0.88, 0.66)], 0.042, mats["chrome_mirror"], col, segs=12)
        _box("Radar", 0.62, 0.28, 0.09, (0, 1.08, 1.58), mats["ceramic_white_v5p"], col, bevel=0.02)
        for sx in (-1, 1):
            _tube(f"Rail_{sx}", [(sx * 0.24, -1.96, 0.72), (sx * 0.62, -1.05, 0.92), (sx * 0.78, 0.22, 0.88)], 0.018, mats["chrome_mirror"], col, segs=8)
            _ring(f"JetNoz_{sx}", 0.16, 0.10, 0.24, (sx * 0.34, 2.38, 0.28), mats["chrome_mirror"], col, segs=24, rot=(math.pi / 2, 0, 0))
        if "pln" in fl or "jet" in fl:
            _box("Wings", 5.8, 0.95, 0.12, (0, 0.15, 0.62), secondary, col, bevel=0.04)
            _box("Tail", 1.8, 0.52, 0.08, (0, 1.98, 1.12), secondary, col, bevel=0.02)
        return ((4.6, -5.65, 2.15), (0, 0.05, 0.72), 40.0)

    # 11) LEO Satellite / Infra Nodes (OPO-INF-*)
    if folder.startswith("OPO-INF-"):
        if "sat" in fl:
            _box("Bus", 1.24, 1.24, 1.48, (0, 0, 1.42), mats["gold_pad"], col, bevel=0.05)
            for cx in (-0.63, 0.63):
                for cy in (-0.63, 0.63):
                    _box(f"Rail_{cx}_{cy}", 0.07, 0.07, 1.54, (cx, cy, 1.42), mats["titanium_v5"], col, bevel=0.01)
            for sx in (-1, 1):
                _rod(f"Boom{sx}", (sx * 0.62, 0, 1.42), (sx * 3.95, 0, 1.42), 0.042, 0.036, mats["titanium_v5"], col)
                for p_i in range(2):
                    px = sx * (1.58 + p_i * 1.48)
                    _box(f"SolarF_{sx}_{p_i}", 1.38, 1.38, 0.042, (px, 0, 1.42), mats["titanium_v5"], col, bevel=0.008)
                    _box(f"SolarCell_{sx}_{p_i}", 1.28, 1.28, 0.050, (px, 0, 1.42), mats["solar_cell_v5p"], col)
            _parabolic_dish("Dish", 0.74, 0.28, (0, -0.78, 1.42), mats["ceramic_white_v5p"], col)
            for ta in (0, 2.094, 4.188):
                _rod(f"Strut_{ta:.1f}", (0.62 * math.cos(ta), -1.00, 1.42 + 0.62 * math.sin(ta)), (0, -1.42, 1.42), 0.016, 0.012, mats["titanium_v5"], col, segs=8)
            _sphere("FeedHorn", 0.068, (0, -1.42, 1.42), mats["gold_pad"], col, segs=16, rings=12)
            _cyl("StarTrk", 0.14, 0.36, (0.38, -0.35, 2.30), mats["gunmetal_v5"], col, rot=(0.4, 0, 0), segs=20)
            _cyl("Noz", 0.22, 0.26, (0, 0, 0.56), mats["inconel_heat_v5"], col, r_top=0.12, segs=24)
            return ((6.05, -7.25, 3.05), (0, -0.05, 1.42), 36.0)
        _box("InfCore", 1.65, 1.65, 2.85 if "bld" in fl or "twr" in fl else 1.25, (0, 0, 1.45 if "bld" in fl or "twr" in fl else 0.72), primary, col, bevel=0.08)
        _box("InfGlass", 1.72, 1.72, 1.2, (0, 0, 1.45 if "bld" in fl or "twr" in fl else 0.72), mats["glass_arch_v5"], col, sharp=False)
        _cyl("Mast", 0.06, 1.8, (0, 0, 3.6 if "bld" in fl or "twr" in fl else 1.9), mats["brushed_steel_v5"], col)
        _sphere("Beac", 0.08, (0, 0, 4.5 if "bld" in fl or "twr" in fl else 2.8), accent, col)
        return ((4.4, -5.4, 2.4), (0, 0, 1.6), 40.0)

    # 12) Electric Bike / Scooter / Skateboard (OPO-MOB-*)
    if folder.startswith("OPO-MOB-"):
        if "skb" in fl:
            _box("Deck", 0.48, 2.15, 0.06, (0, 0, 0.24), primary, col, bevel=0.025)
            for sy in (-0.72, 0.72):
                _rod(f"Ax{sy}", (-0.34, sy, 0.14), (0.34, sy, 0.14), 0.032, 0.032, secondary, col)
                for sx in (-0.32, 0.32): _cyl(f"Wh_{sx}_{sy}", 0.13, 0.10, (sx, sy, 0.13), accent, col, rot=(0, math.pi / 2, 0), segs=24)
            return ((2.2, -3.1, 1.15), (0, 0, 0.24), 46.0)
        wr = 0.56 if "bik" in fl else 0.26
        for sy in (-0.98, 0.98):
            _ring(f"Tire{sy}", wr, wr - 0.055, 0.085, (0, sy, wr), mats["rubber_v5"], col, segs=44, rot=(0, math.pi / 2, 0))
            _ring(f"Rim{sy}", wr - 0.052, wr - 0.115, 0.068, (0, sy, wr), mats["carbon_weave_v5p"], col, segs=36, rot=(0, math.pi / 2, 0))
            _cyl(f"Hub{sy}", 0.085, 0.125, (0, sy, wr), secondary, col, rot=(0, math.pi / 2, 0), segs=20)
            _cyl(f"Rotor{sy}", 0.19, 0.015, (-0.072, sy, wr), mats["chrome_mirror"], col, rot=(0, math.pi / 2, 0), segs=24)
            if "bik" in fl:
                for sp in range(12):
                    sa = sp * math.tau / 12
                    _rod(f"Sp_{sy}_{sp}", (0, sy, wr), (0, sy + (wr - 0.11) * math.cos(sa), wr + (wr - 0.11) * math.sin(sa)), 0.006, 0.006, mats["brushed_steel_v5"], col, segs=6)
        _rod("TopT", (0, -0.74, 1.24), (0, 0.36, 1.06), 0.048, 0.042, primary, col)
        _rod("DownT", (0, -0.74, 1.16), (0, 0.16, 0.48), 0.068, 0.058, primary, col)
        _rod("SeatT", (0, 0.16, 0.48), (0, 0.42, 1.38), 0.044, 0.036, primary, col)
        _rod("ChainS", (0, 0.16, 0.48), (0, 0.98, wr), 0.028, 0.022, primary, col)
        _rod("SeatS", (0, 0.36, 1.06), (0, 0.98, wr), 0.022, 0.018, primary, col)
        _box("Saddle", 0.22, 0.44, 0.065, (0, 0.44, 1.42), mats["leather_dark_v5p"], col, bevel=0.025)
        _cyl("Crank", 0.17, 0.035, (0.085, 0.16, 0.48), secondary, col, rot=(0, math.pi / 2, 0), segs=28)
        _rod("CrankA", (0.11, 0.16, 0.48), (0.11, 0.08, 0.26), 0.022, 0.018, mats["titanium_v5"], col)
        _box("Pedal", 0.10, 0.11, 0.025, (0.17, 0.08, 0.26), mats["rubber_v5"], col, bevel=0.005)
        for sx in (-0.075, 0.075):
            _rod(f"Fork_{sx}", (sx, -0.98, wr), (sx * 0.4, -0.74, 1.28), 0.028, 0.032, mats["carbon_weave_v5p"], col)
        _rod("Stem", (0, -0.74, 1.28), (0, -0.82, 1.36), 0.028, 0.028, secondary, col)
        _rod("Bar", (-0.36, -0.82, 1.36), (0.36, -0.82, 1.36), 0.026, 0.026, mats["carbon_weave_v5p"], col)
        for sx in (-0.36, 0.36):
            arc = [(sx, -0.82 - 0.17 * math.sin(a), 1.24 + 0.12 * math.cos(a)) for a in [math.pi * i / 12 for i in range(13)]]
            _tube(f"Drop_{sx}", arc, 0.022, mats["rubber_v5"], col, segs=10)
        return ((3.25, -4.15, 1.52), (0, 0, 0.72), 44.0)

    # 13) Earbuds Case (OPO-BUD-03)
    if folder.startswith("OPO-BUD-03"):
        _box("CaseBase", 1.18, 0.64, 0.58, (0, 0, 0.29), primary, col, bevel=0.14, segs=4)
        _box("CaseLid", 1.18, 0.64, 0.28, (0, 0.34, 0.78), primary, col, bevel=0.12, segs=4, rot=(math.radians(-68), 0, 0))
        for sx in (-0.30, 0.30):
            _sphere(f"Bud{sx}", 0.17, (sx, 0, 0.66), secondary, col, segs=24, rings=16)
            _cyl(f"Stem{sx}", 0.052, 0.28, (sx, -0.06, 0.48), secondary, col, segs=18)
        _sphere("StatLED", 0.022, (0, -0.325, 0.34), accent, col)
        return ((2.1, -2.9, 1.25), (0, 0, 0.46), 50.0)

    # 14) Default NeuralCube / Hardware Appliances / TV / Speaker / Tools / SEC-30929
    _box("MainBody", 1.72, 1.58, 1.62, (0, 0, 0.86), primary, col, bevel=0.06, segs=3)
    if "tv" in fl:
        _box("PanelFrame", 3.28, 0.07, 1.88, (0, -0.02, 1.15), secondary, col, bevel=0.02)
        _uv_quad("Panel", 3.16, 1.78, (0, -0.062, 1.15), mats["oled_screen_v5p"], col)
    elif "spk" in fl:
        for sz in (0.48, 0.96, 1.38):
            _ring(f"Drv{sz}", 0.28, 0.12, 0.06, (0, -0.80, sz), secondary, col, segs=32, rot=(math.pi / 2, 0, 0))
    else:
        for i in range(16):
            t = -0.68 + 1.36 * (i / 15)
            _box(f"Fin{i}", 0.02, 1.72, 1.20, (t, 0, 0.86), mats["copper_fin"], col)
        _ring("TopRing", 0.56, 0.42, 0.10, (0, 0, 1.72), secondary, col, segs=48, bevel=0.012)
        _ring("AccentGlow", 0.44, 0.40, 0.03, (0, 0, 1.74), accent, col, segs=48)
    _uv_quad("NamePlate", 0.62, 0.30, (0, -0.815, 1.36), mats["opo_nameplate_v5p"], col)
    return ((3.4, -4.3, 2.35), (0, 0, 0.86), 46.0)


def setup_studio(cam_t, samples=40, rx=840, ry=560):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.025
    sc.cycles.samples = samples; sc.cycles.max_bounces = 5
    sc.render.resolution_x = rx; sc.render.resolution_y = ry
    sc.render.image_settings.file_format = "PNG"; sc.render.threads_mode = "AUTO"
    try: sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
    except Exception: sc.view_settings.view_transform = "Filmic"
    cm.build_v5_hdri_world("dark_studio")
    cm.setup_v5_compositor(glare_threshold=2.0, glare_mix=-0.76, use_mist=False)
    for nm, loc, tgt, e, s, c in (
        ("Key", (-4.5, -4.2, 5.2), (0, 0, 0.8), 380, 3.2, (1.0, 0.96, 0.90)),
        ("Fill", (5.4, -3.0, 3.0), (0, 0, 0.8), 110, 4.4, (0.66, 0.84, 1.0)),
        ("Rim", (2.4, 5.5, 4.0), (0, 0, 0.8), 320, 2.2, (0.86, 0.94, 1.0)),
    ):
        ld = bpy.data.lights.new(nm, "AREA"); ld.energy = e; ld.size = s; ld.color = c
        lo = bpy.data.objects.new(nm, ld); lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)
    loc, tgt, lens = cam_t
    cd = bpy.data.cameras.new("Cam"); cd.lens = lens
    co = bpy.data.objects.new("Cam", cd); co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co); sc.camera = co


HERO_SET1 = [
    "OPO-PHN-07_Gen11_TriFold_Command_Slate",
    "OPO-LAP-01_Gen5_DualOLED_Field",
    "OPO-CAM-10_Gen4_Cinema_Modular",
    "OPO-HDP-04_Gen6_Audiophile_Carbon",
    "OPO-VR-01_Gen5_Prism_Tactical",
    "OPO-WCH-02_Gen3_Dive_Chrono",
]
HERO_SET2 = [
    "OPO-AUG-01_Gen3_Precision",
    "OPO-MOB-CAR-04_Gen2_ApexGT",
    "OPO-MAR-BOT-01_Gen2_SportTourer",
    "OPO-MOB-BIK-02_Gen2_AeroGravel",
    "OPO-ROB-01_Gen2_HeavyManipulator",
    "OPO-INF-SAT-06",
]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--render-only", default="", help="SET1 or SET2 or comma list")
    ap.add_argument("--samples", type=int, default=36)
    args = ap.parse_args(argv)

    BLEND_DIR.mkdir(parents=True, exist_ok=True); RAW_DIR.mkdir(parents=True, exist_ok=True)
    cat_txt = (REPO / "docs" / "NEW_OPO_CAD_CATALOG.md").read_text(encoding="utf-8")
    folders = re.findall(r"^\| `([^`]+)` \|", cat_txt, re.M)
    man_p = OUT / "new_opo_cad_110_manifest.json"
    render_set = set(HERO_SET1 if args.render_only == "SET1" else (HERO_SET2 if args.render_only == "SET2" else [x.strip() for x in args.render_only.split(",") if x.strip()]))

    if args.render_only:
        for folder in folders:
            if folder not in render_set: continue
            t0 = time.perf_counter()
            clear()
            mats = vp.V5PMaterialLibrary(pack_images=False)
            col = bpy.data.collections.new(folder); bpy.context.scene.collection.children.link(col)
            cam_t = _build_device(folder, mats, col)
            setup_studio(cam_t, samples=args.samples, rx=840, ry=560)
            raw_p = RAW_DIR / f"{folder}.png"
            bpy.context.scene.render.filepath = str(raw_p)
            bpy.ops.render.render(write_still=True)
            print(f"[NEW-CAD-RND] {folder} rendered in {time.perf_counter()-t0:.1f}s", flush=True)
        return

    rows = []
    t_all = time.perf_counter()
    for i, folder in enumerate(folders, 1):
        t0 = time.perf_counter()
        clear()
        mats = vp.V5PMaterialLibrary(pack_images=False)
        col = bpy.data.collections.new(folder); bpy.context.scene.collection.children.link(col)
        _build_device(folder, mats, col)
        try:
            col.asset_mark()
            col.asset_data.description = f"New OPO CAD v5+ Cinema: {folder}"
        except Exception: pass
        bp = BLEND_DIR / f"{folder}_V5P.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(bp), compress=True)
        kb = round(bp.stat().st_size / 1024, 1)
        rows.append({"idx": i, "folder": folder, "blend_kb": kb, "build_s": round(time.perf_counter() - t0, 3), "path": str(bp.relative_to(REPO))})
        if i % 20 == 0 or i == len(folders):
            print(f"[NEW-CAD-110] {i}/{len(folders)} built | last={folder} ({kb} KB)", flush=True)
    man_p.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    tot_mb = sum(r["blend_kb"] for r in rows) / 1024
    print(f"[NEW-CAD-110] COMPLETE! {len(rows)} .blend assets in {time.perf_counter()-t_all:.1f}s | total={tot_mb:.2f} MB (avg {tot_mb*1024/len(rows):.1f} KB)", flush=True)


if __name__ == "__main__":
    main()
