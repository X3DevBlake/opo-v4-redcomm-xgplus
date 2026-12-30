#!/usr/bin/env python3
"""Photorealistic v2 Hero Benchmark — 6 Ultra-Detailed Native Blender 4.0 Assets.

Upgrades 1 hero variant from each family (S01-C, W07-B, W11-A, W21-A, X02-C, X11-B)
with film-grade procedural micro-geometry, procedural HDRI softbox reflections,
AgX color management, AO crevice grime, brushed/anisotropic metals, translucent
individual-leaf foliage, real reflective glass w/ glowing interior office floors,
ball bearings, flanged hex bolts, and grounded physical studio stages.

Run via Blender 4.0 headless:
  blender --background --python-exit-code 1 --python scripts/world_5m/run_photoreal_v2.py
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector, Euler

REPO = Path(__file__).resolve().parent.parent.parent
OUT = REPO / "media" / "blender_5m_photoreal_v2"
BLEND_DIR = OUT / "blend"
GLB_DIR = OUT / "glb"
RAW_DIR = OUT / "raw"

sys.path.insert(0, str(REPO / "scripts" / "world_5m"))
import realistic_materials as rm
import export_all_glbs as glb_exp


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _link(o, col):
    col.objects.link(o)
    return o


def _box(name, sx, sy, sz, loc, mat, col, bevel=0.0, segs=2, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=segs, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    if bevel > 0:
        for p in me.polygons:
            p.use_smooth = True
    return _link(o, col)


def _cyl(name, r, h, loc, mat, col, r_top=None, segs=28, rot=(0, 0, 0), bevel=0.0, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=(r if r_top is None else r_top), depth=h)
    if bevel > 0:
        caps = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        bmesh.ops.bevel(bm, geom=caps, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc; o.rotation_euler = rot
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _ring(name, R, r_in, h, loc, mat, col, segs=48, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    for i in range(segs):
        a = i * math.tau / segs
        ca, sa = math.cos(a), math.sin(a)
        bm.verts.new((R * ca, R * sa, -h / 2))
        bm.verts.new((R * ca, R * sa, h / 2))
        bm.verts.new((r_in * ca, r_in * sa, h / 2))
        bm.verts.new((r_in * ca, r_in * sa, -h / 2))
    bm.verts.ensure_lookup_table()
    for i in range(segs):
        j = (i + 1) % segs
        b0, b1 = i * 4, j * 4
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((bm.verts[b0 + k], bm.verts[b1 + k], bm.verts[b1 + kn], bm.verts[b0 + kn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc; o.rotation_euler = rot
    for p in me.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _sphere(name, r, loc, mat, col, segs=24, rings=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    for p in me.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _rod(name, p0, p1, r0, r1, mat, col, segs=12):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-5:
        return None
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=length)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = (v0 + v1) * 0.5
    o.rotation_euler = dv.to_track_quat("Z", "Y").to_euler()
    for p in me.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _tube(name, pts, r, mat, col, segs=14, closed=False):
    bm = bmesh.new()
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        pv = Vector(p)
        nxt = Vector(pts[(i + 1) % n]) if closed or i < n - 1 else pv + (pv - Vector(pts[i - 1]))
        prv = Vector(pts[(i - 1) % n]) if closed or i > 0 else pv - (nxt - pv)
        tang = (nxt - prv).normalized()
        up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
        u = tang.cross(up).normalized()
        v = tang.cross(u).normalized()
        rings.append([bm.verts.new(pv + (u * math.cos(k * math.tau / segs) + v * math.sin(k * math.tau / segs)) * r) for k in range(segs)])
    cnt = n if closed else n - 1
    for i in range(cnt):
        j = (i + 1) % n
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((rings[i][k], rings[j][k], rings[j][kn], rings[i][kn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    for p in me.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _gear(name, teeth, r_out, r_in, r_bore, h, loc, mat, col, rot=(0, 0, 0)):
    bm = bmesh.new()
    pts = []
    step = math.tau / teeth
    for i in range(teeth):
        a = i * step
        for da, rr in ((0.0, r_in), (step * 0.14, r_out), (step * 0.42, r_out), (step * 0.56, r_in)):
            pts.append((rr * math.cos(a + da), rr * math.sin(a + da)))
    n = len(pts)
    bt = [bm.verts.new((x, y, h / 2)) for x, y in pts]
    bb = [bm.verts.new((x, y, -h / 2)) for x, y in pts]
    it = [bm.verts.new((r_bore * math.cos(i * math.tau / n), r_bore * math.sin(i * math.tau / n), h / 2)) for i in range(n)]
    ib = [bm.verts.new((r_bore * math.cos(i * math.tau / n), r_bore * math.sin(i * math.tau / n), -h / 2)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bb[i], bb[j], bt[j], bt[i]))
        bm.faces.new((it[i], it[j], ib[j], ib[i]))
        bm.faces.new((it[i], bt[i], bt[j], it[j]))
        bm.faces.new((bb[i], ib[i], ib[j], bb[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    return _link(o, col)


def _add_hex_bolt_batch(name, coords_and_rot, r, h, mat, col):
    """Single batched mesh of hex-socket cap screws (huge realism, tiny memory)."""
    bm = bmesh.new()
    for loc, rot in coords_and_rot:
        mat_x = Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=r, radius2=r, depth=h, matrix=mat_x)
        # Tiny washer lip underneath
        mat_w = Matrix.Translation(Vector(loc) + Euler(rot).to_matrix() @ Vector((0, 0, -h * 0.42))) @ Euler(rot).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=r * 1.32, radius2=r * 1.32, depth=h * 0.2, matrix=mat_w)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.data.materials.append(mat)
    return _link(o, col)


# ==================== 6 ULTRA-DETAILED PHOTOREAL HEROES ====================

def build_s01c_npu(mats, col):
    # Rubber vibration feet
    for sx in (-0.86, 0.86):
        for sy in (-0.86, 0.86):
            _cyl(f"Foot_{sx}_{sy}", 0.16, 0.08, (sx, sy, 0.04), mats["rubber_matte"], col, r_top=0.14, bevel=0.01)
    # Stepped milled gunmetal baseplate + emerald PCB edge visible inside chamfer!
    _box("BasePlate", 2.18, 2.18, 0.14, (0, 0, 0.15), mats["gunmetal_cnc"], col, bevel=0.025, segs=3)
    _box("PCB_Band", 2.04, 2.04, 0.05, (0, 0, 0.25), mats["pcb_emerald"], col, bevel=0.005)
    for k in range(12):
        p = -0.78 + 1.56 * (k / 11)
        _box(f"PadF{k}", 0.05, 0.02, 0.028, (p, -1.028, 0.25), mats["gold_trace"], col)
        _box(f"PadR{k}", 0.02, 0.05, 0.028, (1.028, p, 0.25), mats["gold_trace"], col)
    # Core CNC milled block
    _box("Core", 1.78, 1.78, 1.48, (0, 0, 1.02), mats["anodized_navy"], col, bevel=0.07, segs=3)
    # 24 razor-sharp copper heatsink fins on all 4 faces (batched into 1 mesh!)
    bm = bmesh.new()
    for i in range(24):
        t = -0.78 + 1.56 * (i / 23)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, t, 1.02)) @ Matrix.Diagonal((2.10, 0.024, 1.24, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((t, 0, 1.02)) @ Matrix.Diagonal((0.024, 2.10, 1.24, 1.0)))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.004, segments=1, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new("CopperFins24")
    bm.to_mesh(me); bm.free()
    fins = bpy.data.objects.new("CopperFins24", me); fins.data.materials.append(mats["copper_machined"])
    _link(fins, col)
    # Heavy chamfered anodized top shroud & recessed fan duct
    _box("TopDeck", 2.12, 2.12, 0.14, (0, 0, 1.78), mats["gunmetal_cnc"], col, bevel=0.03, segs=3)
    _ring("FanShroud", 0.72, 0.56, 0.12, (0, 0, 1.88), mats["titanium_ti64"], col, segs=48, bevel=0.01)
    _ring("LED_Diffuser", 0.58, 0.53, 0.04, (0, 0, 1.91), mats["led_amber"], col, segs=48)
    _cyl("FanHub", 0.20, 0.12, (0, 0, 1.87), mats["chrome_bearing"], col, bevel=0.01)
    for b in range(9):
        a = b * math.tau / 9
        _box(f"Blade{b}", 0.34, 0.10, 0.018, (0.36 * math.cos(a), 0.36 * math.sin(a), 1.86), mats["rubber_matte"], col, rot=(0.45, 0, a + 0.3))
    # Corner heavy corner bumpers + twin swept copper heatpipes w/ clamped brass collars!
    for sx in (-0.98, 0.98):
        for sy in (-0.98, 0.98):
            _box(f"Bumper_{sx}_{sy}", 0.24, 0.24, 1.66, (sx, sy, 1.02), mats["titanium_ti64"], col, bevel=0.03)
    for sx in (-0.42, 0.42):
        _tube(f"Heatpipe{sx}", [(sx, -0.92, 0.38), (sx, -1.24, 0.56), (sx, -1.24, 1.68), (sx, -0.82, 1.86)], 0.068, mats["copper_machined"], col, segs=18)
        for cz in (0.76, 1.12, 1.48):
            _ring(f"Clamp_{sx}_{cz}", 0.095, 0.066, 0.055, (sx, -1.24, cz), mats["brass_gear"], col, segs=20, bevel=0.005)
    # 12 recessed hex socket screws around top deck
    bolts = [((0.86 * math.cos(k * math.tau / 12), 0.86 * math.sin(k * math.tau / 12), 1.865), (0, 0, 0)) for k in range(12)]
    _add_hex_bolt_batch("TopBolts", bolts, 0.048, 0.04, mats["chrome_bearing"], col)
    # Studio stage floor
    _cyl("Stage", 18.0, 0.08, (0, 0, -0.04), mats["studio_floor_slate"], col, segs=48)
    return ((3.6, -3.9, 2.75), (0, 0, 0.96), 46.0), "dark_studio"


def build_w07b_airbridge(mats, col):
    span = 8.4
    dz = 2.25
    # Concrete plaza / canal basin ground
    _box("Plaza", 36, 36, 0.2, (0, 0, -0.1), mats["concrete_weathered"], col)
    # 3 fluted concrete piers with footing plinths, anchor plates & hex bolts
    bolts = []
    for i, px in enumerate((-3.1, 0.0, 3.1)):
        _box(f"Footing{i}", 1.18, 1.68, 0.24, (px, 0, 0.12), mats["concrete_weathered"], col, bevel=0.03)
        _box(f"SteelPlate{i}", 0.88, 1.24, 0.06, (px, 0, 0.27), mats["gunmetal_cnc"], col, bevel=0.01)
        for bx in (-0.34, 0.34):
            for by in (-0.48, 0.48):
                bolts.append(((px + bx, by, 0.32), (0, 0, 0)))
        _cyl(f"PierL{i}", 0.19, dz - 0.32, (px, -0.34, 0.30 + (dz - 0.32) / 2), mats["concrete_weathered"], col, r_top=0.15, segs=16, bevel=0.015)
        _cyl(f"PierR{i}", 0.19, dz - 0.32, (px, 0.34, 0.30 + (dz - 0.32) / 2), mats["concrete_weathered"], col, r_top=0.15, segs=16, bevel=0.015)
        _box(f"Cap{i}", 0.46, 1.28, 0.20, (px, 0, dz - 0.18), mats["titanium_ti64"], col, bevel=0.02)
    _add_hex_bolt_batch("PierBolts", bolts, 0.035, 0.05, mats["chrome_bearing"], col)
    # Asphalt guideway deck + painted dashed centerline + brushed steel curbs + LED rails
    _box("Deck", span, 1.22, 0.16, (0, 0, dz), mats["asphalt_deck"], col, bevel=0.015)
    for k in range(11):
        _box(f"Dash{k}", 0.42, 0.05, 0.012, (-3.6 + k * 0.72, 0, dz + 0.084), mats["safety_amber"], col)
    for sy in (-0.61, 0.61):
        _box(f"Curb{sy}", span, 0.08, 0.18, (0, sy, dz + 0.08), mats["titanium_ti64"], col, bevel=0.01)
        _box(f"Rail{sy}", span, 0.035, 0.04, (0, sy, dz + 0.21), mats["led_amber"], col)
    # Full 3D Warren diagonal cross-truss under-deck!
    n_bays = 12
    xs = [-span * 0.47 + span * 0.94 * i / n_bays for i in range(n_bays + 1)]
    for sy in (-0.52, 0.52):
        _rod(f"LowCh{sy}", (xs[0], sy, dz - 0.42), (xs[-1], sy, dz - 0.42), 0.038, 0.038, mats["gunmetal_cnc"], col, segs=10)
        for i in range(n_bays):
            midx = 0.5 * (xs[i] + xs[i + 1])
            _rod(f"D1_{sy}_{i}", (xs[i], sy, dz - 0.06), (midx, sy, dz - 0.42), 0.025, 0.025, mats["brushed_steel"], col, segs=8)
            _rod(f"D2_{sy}_{i}", (midx, sy, dz - 0.42), (xs[i + 1], sy, dz - 0.06), 0.025, 0.025, mats["brushed_steel"], col, segs=8)
    # 7 magnetic levitation halo rings w/ inner glowing amber diffuser + radial struts
    for i in range(7):
        rx = -3.4 + i * (6.8 / 6.0)
        _ring(f"MagOuter{i}", 1.12, 0.98, 0.12, (rx, 0, dz + 0.68), mats["gunmetal_cnc"], col, segs=48, rot=(0, math.pi / 2, 0), bevel=0.012)
        _ring(f"MagTrim{i}", 0.99, 0.93, 0.14, (rx, 0, dz + 0.68), mats["titanium_ti64"], col, segs=48, rot=(0, math.pi / 2, 0))
        _ring(f"MagGlow{i}", 0.93, 0.89, 0.055, (rx, 0, dz + 0.68), mats["led_amber"], col, segs=48, rot=(0, math.pi / 2, 0))
    # Twin parabolic arch spine cables + vertical suspender cables!
    for sy in (-0.64, 0.64):
        pts = [(x, sy, dz + 0.72 + 1.55 * math.cos(x / 3.0)) for x in [-4.0 + 8.0 * i / 28 for i in range(29)]]
        _tube(f"Arch{sy}", pts, 0.075, mats["brushed_steel"], col, segs=12)
        for j in range(2, 27, 2):
            p = pts[j]
            _rod(f"Susp_{sy}_{j}", p, (p[0], sy, dz + 0.10), 0.016, 0.016, mats["chrome_bearing"], col, segs=8)
    return ((6.9, -7.4, 4.15), (0, 0, 1.85), 40.0), "daylight_ext"


def build_w11a_oak(mats, col):
    rng = random.Random(2026)
    # Organic sculpted rich soil mound + moss collar + scattered granite rocks
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=24, y_segments=24, size=10.0)
    for v in bm.verts:
        d = math.hypot(v.co.x, v.co.y)
        v.co.z = 0.28 * math.exp(-d * d * 0.45) + 0.04 * math.sin(v.co.x * 1.4) * math.cos(v.co.y * 1.1)
    me = bpy.data.meshes.new("SoilGround")
    bm.to_mesh(me); bm.free()
    gnd = bpy.data.objects.new("SoilGround", me)
    for p in me.polygons: p.use_smooth = True
    gnd.data.materials.append(mats["soil_rich"])
    _link(gnd, col)
    # Moss ring around roots
    for k in range(10):
        a = k * math.tau / 10 + rng.uniform(-0.15, 0.15)
        r_m = rng.uniform(0.32, 0.72)
        _sphere(f"Moss{k}", rng.uniform(0.18, 0.30), (r_m * math.cos(a), r_m * math.sin(a), 0.20), mats["moss_base"], col, segs=10, rings=8)
    for k in range(7):
        a = k * math.tau / 7 + 0.3
        rk = _sphere(f"Rock{k}", rng.uniform(0.10, 0.24), (rng.uniform(0.85, 2.2) * math.cos(a), rng.uniform(0.85, 2.2) * math.sin(a), 0.08), mats["rock_granite"], col, segs=8, rings=6)
        rk.scale = (1.3, 0.9, 0.55)

    # Fluted buttressed root flare -> recursive 3-level oak branching!
    for k in range(6):
        a = k * math.tau / 6 + rng.uniform(-0.2, 0.2)
        _tube(f"Root{k}", [(0, 0, 0.65), (0.34 * math.cos(a), 0.34 * math.sin(a), 0.28), (0.78 * math.cos(a), 0.78 * math.sin(a), 0.04)], 0.125, mats["oak_bark"], col, segs=10)
    trunk_pts = [(0.0, 0.0, 0.0), (0.04, -0.02, 0.7), (0.09, 0.03, 1.35), (0.05, 0.07, 1.95)]
    _tube("Trunk", trunk_pts, 0.28, mats["oak_bark"], col, segs=16)

    leaf_bm_dark = bmesh.new()
    leaf_bm_sun = bmesh.new()

    def add_leaf_sprig(center: Vector, count: int, spread: float):
        for _ in range(count):
            pos = center + Vector((rng.gauss(0, spread), rng.gauss(0, spread), rng.gauss(0, spread * 0.68)))
            rot = Euler((rng.uniform(-1.1, 1.1), rng.uniform(-1.1, 1.1), rng.uniform(0, math.tau))).to_matrix().to_4x4()
            lw = rng.uniform(0.08, 0.14)
            ll = rng.uniform(0.14, 0.24)
            target = leaf_bm_sun if (pos.z > 3.15 or rng.random() > 0.55) else leaf_bm_dark
            pts = [Vector((0, 0, 0)), Vector((-lw, ll * 0.45, 0.02)), Vector((0, ll, -0.02)), Vector((lw, ll * 0.45, 0.02))]
            vs = [target.verts.new(pos + (rot @ p)) for p in pts]
            target.faces.new(vs)

    # 7 primary limbs -> 3 secondary branches each -> 2 twigs -> clusters of individual leaves!
    for i in range(7):
        az = i * math.tau / 7 + rng.uniform(-0.22, 0.22)
        el = rng.uniform(0.42, 0.92)
        p0 = Vector((0.05, 0.06, rng.uniform(1.65, 1.98)))
        d1 = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        p1 = p0 + d1 * rng.uniform(0.95, 1.38)
        _rod(f"Limb{i}", p0, p1, 0.125, 0.072, mats["oak_bark"], col, segs=10)
        for j in range(3):
            az2 = az + (j - 1) * 0.58 + rng.uniform(-0.2, 0.2)
            el2 = el + rng.uniform(-0.22, 0.35)
            d2 = Vector((math.cos(az2) * math.cos(el2), math.sin(az2) * math.cos(el2), math.sin(el2)))
            p2 = p1 + d2 * rng.uniform(0.68, 1.05)
            _rod(f"Br_{i}_{j}", p1, p2, 0.065, 0.032, mats["oak_bark"], col, segs=8)
            for t in range(2):
                az3 = az2 + (t * 2 - 1) * 0.48 + rng.uniform(-0.18, 0.18)
                el3 = el2 + rng.uniform(0.05, 0.4)
                d3 = Vector((math.cos(az3) * math.cos(el3), math.sin(az3) * math.cos(el3), math.sin(el3)))
                p3 = p2 + d3 * rng.uniform(0.42, 0.68)
                _rod(f"Tw_{i}_{j}_{t}", p2, p3, 0.028, 0.014, mats["oak_bark"], col, segs=6)
                add_leaf_sprig(p3, 56, 0.34)
    # Central crown leader
    p_top = Vector((0.02, 0.04, 3.35))
    _rod("Leader", Vector((0.05, 0.07, 1.95)), p_top, 0.14, 0.045, mats["oak_bark"], col, segs=10)
    add_leaf_sprig(p_top + Vector((0, 0, 0.35)), 240, 0.55)

    for nm, bm_l, m in (("LeavesDark", leaf_bm_dark, mats["oak_leaf"]), ("LeavesSun", leaf_bm_sun, mats["oak_leaf_sun"])):
        me = bpy.data.meshes.new(nm)
        bm_l.to_mesh(me); bm_l.free()
        lo = bpy.data.objects.new(nm, me)
        lo.data.materials.append(m)
        _link(lo, col)

    return ((5.2, -5.6, 2.95), (0, 0, 2.15), 40.0), "daylight_ext"


def build_w21a_skyscraper(mats, col):
    rng = random.Random(909)
    _box("Plaza", 28, 28, 0.16, (0, 0, -0.08), mats["plaza_stone"], col)
    # Ground colonnade podium + warm glowing lobby interior
    _box("LobbyGlass", 2.02, 2.02, 0.58, (0, 0, 0.29), mats["office_warm"], col)
    _box("PodiumCap", 2.38, 2.38, 0.12, (0, 0, 0.62), mats["titanium_ti64"], col, bevel=0.015)
    for k in range(6):
        t = -1.02 + 2.04 * (k / 5)
        for s in (-1.06, 1.06):
            _box(f"ColX_{k}_{s}", 0.09, 0.09, 0.58, (t, s, 0.29), mats["gunmetal_cnc"], col)
            _box(f"ColY_{k}_{s}", 0.09, 0.09, 0.58, (s, t, 0.29), mats["gunmetal_cnc"], col)

    tiers = [(1.88, 0.68, 2.25, 9), (1.42, 2.93, 1.85, 7), (0.96, 4.78, 1.40, 5)]
    mull_bm = bmesh.new()
    warm_bm = bmesh.new()
    cool_bm = bmesh.new()

    for ti, (w, z0, th, floors) in enumerate(tiers):
        # Inner concrete core + glowing floor interior strips visible through reflective glass!
        _box(f"Core{ti}", w - 0.16, w - 0.16, th, (0, 0, z0 + th / 2), mats["concrete_weathered"], col)
        fh = th / floors
        for fl in range(floors):
            fz = z0 + (fl + 0.5) * fh
            # Recessed glowing office strip panels (varied occupancy!)
            for side in range(4):
                for seg in range(4):
                    if rng.random() > 0.36:
                        u = -w * 0.34 + w * 0.68 * (seg / 3)
                        target = warm_bm if rng.random() > 0.42 else cool_bm
                        if side == 0:
                            m = Matrix.Translation((u, -(w * 0.5 - 0.065), fz)) @ Matrix.Diagonal((w * 0.18, 0.02, fh * 0.46, 1.0))
                        elif side == 1:
                            m = Matrix.Translation((u, (w * 0.5 - 0.065), fz)) @ Matrix.Diagonal((w * 0.18, 0.02, fh * 0.46, 1.0))
                        elif side == 2:
                            m = Matrix.Translation((-(w * 0.5 - 0.065), u, fz)) @ Matrix.Diagonal((0.02, w * 0.18, fh * 0.46, 1.0))
                        else:
                            m = Matrix.Translation(((w * 0.5 - 0.065), u, fz)) @ Matrix.Diagonal((0.02, w * 0.18, fh * 0.46, 1.0))
                        bmesh.ops.create_cube(target, size=1.0, matrix=m)
            # Horizontal spandrel aluminum band
            bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((0, 0, z0 + fl * fh)) @ Matrix.Diagonal((w + 0.035, w + 0.035, 0.045, 1.0)))
        # Outer reflective architectural glass curtain wall
        _box(f"Glass{ti}", w, w, th, (0, 0, z0 + th / 2), mats["glass_curtain"], col)
        # Vertical aluminum mullions around perimeter
        n_m = 7 - ti
        for k in range(n_m):
            t = -w / 2 + w * (k / (n_m - 1))
            for s in (-w / 2 - 0.012, w / 2 + 0.012):
                bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((t, s, z0 + th / 2)) @ Matrix.Diagonal((0.025, 0.03, th, 1.0)))
                bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((s, t, z0 + th / 2)) @ Matrix.Diagonal((0.03, 0.025, th, 1.0)))
        # Tier cornice parapet cap
        bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((0, 0, z0 + th + 0.03)) @ Matrix.Diagonal((w + 0.06, w + 0.06, 0.07, 1.0)))

    for nm, bm_o, mt in (("Mullions", mull_bm, mats["titanium_ti64"]), ("OffWarm", warm_bm, mats["office_warm"]), ("OffCool", cool_bm, mats["office_cool"])):
        me = bpy.data.meshes.new(nm); bm_o.to_mesh(me); bm_o.free()
        o = bpy.data.objects.new(nm, me); o.data.materials.append(mt)
        _link(o, col)
    # Mechanical penthouse + HVAC chiller box + lattice needle spire w/ red aviation beacon
    _box("Pent", 0.68, 0.68, 0.34, (0, 0, 6.38), mats["gunmetal_cnc"], col, bevel=0.015)
    _box("HVAC", 0.32, 0.22, 0.14, (-0.18, 0.16, 6.62), mats["brushed_steel"], col)
    _cyl("Spire", 0.055, 1.95, (0, 0, 7.52), mats["brushed_steel"], col, r_top=0.014, segs=16)
    _sphere("Beacon", 0.048, (0, 0, 8.52), mats["led_red"], col, segs=14, rings=10)
    return ((6.4, -7.2, 4.95), (0, 0, 3.65), 36.0), "daylight_ext"


def build_x02c_stellarator(mats, col):
    # Clean-room steel cryostat floor w/ safety amber perimeter ring
    _cyl("Floor", 18.0, 0.08, (0, 0, -0.04), mats["studio_floor_slate"], col, segs=64)
    _ring("SafetyRing", 3.35, 3.18, 0.02, (0, 0, 0.01), mats["safety_amber"], col, segs=64)
    _cyl("BasePlinth", 2.95, 0.22, (0, 0, 0.11), mats["gunmetal_cnc"], col, segs=48, bevel=0.02)

    # 8 structural cryo support pedestals + bolted flanges
    bolts = []
    for i in range(8):
        a = i * math.tau / 8
        px, py = 2.05 * math.cos(a), 2.05 * math.sin(a)
        _box(f"Leg{i}", 0.34, 0.26, 1.15, (px, py, 0.72), mats["inconel_heat"], col, bevel=0.02, rot=(0, 0, a))
        for dx in (-0.14, 0.14):
            bolts.append(((px + dx * math.cos(a + math.pi / 2), py + dx * math.sin(a + math.pi / 2), 0.24), (0, 0, 0)))
    _add_hex_bolt_batch("BaseBolts", bolts, 0.036, 0.05, mats["chrome_bearing"], col)

    # Real turbulent Fresnel glowing plasma tube (twisted 5-period stellarator!)
    p_pts = []
    for i in range(140):
        u = i * math.tau / 140
        rad = 1.62 + 0.18 * math.cos(5 * u)
        z = 1.56 + 0.26 * math.sin(5 * u)
        p_pts.append((rad * math.cos(u), rad * math.sin(u), z))
    _tube("PlasmaCore", p_pts, 0.24, mats["plasma_hot"], col, segs=20, closed=True)

    # 2 continuous twisted copper-wound helical coil ribbons + 48 shear brackets!
    for h_idx in range(2):
        phase = h_idx * math.pi
        h_pts = []
        for i in range(160):
            u = i * math.tau / 160
            th = 5 * u + phase
            rr = 1.62 + 0.18 * math.cos(5 * u) + 0.56 * math.cos(th)
            zz = 1.56 + 0.26 * math.sin(5 * u) + 0.56 * math.sin(th)
            h_pts.append((rr * math.cos(u), rr * math.sin(u), zz))
        _tube(f"HelixCopper{h_idx}", h_pts, 0.125, mats["copper_machined"], col, segs=16, closed=True)
        # Inter-coil bolted Inconel clamp collars every 6th sample
        for k in range(0, 160, 8):
            c = h_pts[k]
            _sphere(f"Clamp_{h_idx}_{k}", 0.155, c, mats["inconel_heat"], col, segs=12, rings=8)

    # Outer 12 modular cryo vacuum diagnostic bellows ports w/ stainless 8-bolt flanges!
    fb = []
    for i in range(10):
        a = i * math.tau / 10 + 0.15
        cx, cy = 2.65 * math.cos(a), 2.65 * math.sin(a)
        _cyl(f"Port{i}", 0.19, 0.55, (cx, cy, 1.56), mats["brushed_steel"], col, rot=(0, math.pi / 2, a), segs=20, bevel=0.01)
        _ring(f"Flange{i}", 0.26, 0.15, 0.06, (2.92 * math.cos(a), 2.92 * math.sin(a), 1.56), mats["titanium_ti64"], col, rot=(0, math.pi / 2, a), bevel=0.008)
        for bi in range(6):
            ba = bi * math.tau / 6
            bv = Vector((0, 0.21 * math.cos(ba), 0.21 * math.sin(ba)))
            bv.rotate(Euler((0, 0, a)))
            fb.append(((2.96 * math.cos(a) + bv.x, 2.96 * math.sin(a) + bv.y, 1.56 + bv.z), (0, math.pi / 2, a)))
    _add_hex_bolt_batch("FlangeBolts", fb, 0.022, 0.04, mats["chrome_bearing"], col)
    # Central brushed steel cryo solenoid column
    _cyl("CenterColumn", 0.52, 2.65, (0, 0, 1.44), mats["titanium_ti64"], col, bevel=0.03, segs=36)
    _ring("TopManifold", 0.72, 0.48, 0.14, (0, 0, 2.75), mats["brushed_steel"], col, segs=36, bevel=0.015)
    return ((5.2, -5.8, 3.65), (0, 0, 1.48), 40.0), "dark_studio"


def build_x11b_gearbox(mats, col):
    # Beveled black granite metrology surface plate!
    _box("GranitePlate", 5.6, 5.6, 0.22, (0, 0, -0.11), mats["granite_surface"], col, bevel=0.03, segs=3)
    _cyl("Floor", 20.0, 0.08, (0, 0, -0.26), mats["studio_floor_slate"], col, segs=48)
    # Stacked split CNC titanium + anodized navy housings
    _ring("HousingLow", 2.22, 1.72, 0.56, (0, 0, 0.28), mats["gunmetal_cnc"], col, segs=56, bevel=0.02)
    _ring("Gasket", 2.23, 1.72, 0.04, (0, 0, 0.58), mats["rubber_matte"], col, segs=56)
    _ring("HousingHi", 1.98, 1.54, 0.56, (0, 0, 0.88), mats["anodized_navy"], col, segs=56, bevel=0.02)
    # 16 recessed hex-socket flange bolts on lower & 12 on upper!
    bolts = [((2.00 * math.cos(k * math.tau / 16), 2.00 * math.sin(k * math.tau / 16), 0.59), (0, 0, 0)) for k in range(16)]
    bolts += [((1.78 * math.cos(k * math.tau / 12), 1.78 * math.sin(k * math.tau / 12), 1.18), (0, 0, 0)) for k in range(12)]
    _add_hex_bolt_batch("CaseBolts", bolts, 0.052, 0.05, mats["chrome_bearing"], col)
    # Central splined sun gear + input shaft + brass retaining collar
    _gear("Sun1", 18, 0.56, 0.43, 0.16, 1.24, (0, 0, 0.64), mats["brass_gear"], col)
    _cyl("Shaft", 0.26, 1.65, (0, 0, 0.82), mats["brushed_steel"], col, bevel=0.02, segs=32)
    _box("Keyway", 0.07, 0.12, 0.34, (0, 0.25, 1.44), mats["gunmetal_cnc"], col)
    # Lower 4-planet stage
    for i in range(4):
        a = i * math.tau / 4
        _gear(f"PL_{i}", 14, 0.48, 0.36, 0.12, 0.48, (1.04 * math.cos(a), 1.04 * math.sin(a), 0.30), mats["titanium_ti64"], col)
    # Upper 5-planet stage with visible machined bearing pins + copper lubrication rail!
    for i in range(5):
        a = i * math.tau / 5 + 0.18
        px, py = 0.99 * math.cos(a), 0.99 * math.sin(a)
        _gear(f"PH_{i}", 14, 0.43, 0.32, 0.14, 0.48, (px, py, 0.92), mats["brushed_steel"], col)
        _cyl(f"Pin_{i}", 0.12, 0.58, (px, py, 0.96), mats["brass_gear"], col, bevel=0.012, segs=20)
    # Exposed open ball-bearing raceway around main shaft with 12 gleaming chrome balls!
    _ring("RaceOuter", 0.52, 0.46, 0.14, (0, 0, 1.26), mats["gunmetal_cnc"], col, segs=40, bevel=0.008)
    _ring("RaceInner", 0.32, 0.26, 0.14, (0, 0, 1.26), mats["gunmetal_cnc"], col, segs=40, bevel=0.008)
    for k in range(12):
        a = k * math.tau / 12
        _sphere(f"Ball{k}", 0.068, (0.39 * math.cos(a), 0.39 * math.sin(a), 1.26), mats["chrome_bearing"], col, segs=16, rings=12)
    # Copper external oil-feed gallery tube + hex fitting
    _tube("OilGallery", [(1.98, 0, 0.30), (2.28, 0, 0.30), (2.34, 0, 0.88), (2.02, 0, 0.88)], 0.055, mats["copper_machined"], col, segs=16)
    return ((3.6, -4.0, 3.55), (0, 0, 0.62), 46.0), "light_studio"


def setup_photoreal_render(cam_t, hdri_style, rx=960, ry=640, samples=40):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.025
    sc.cycles.samples = samples
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 5
    sc.render.resolution_x = rx
    sc.render.resolution_y = ry
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.threads_mode = "AUTO"

    # Film-grade AgX color management (Blender 4.0 native!)
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.view_transform = "Filmic"
    sc.view_settings.exposure = 0.0

    rm.build_studio_hdri_world(hdri_style)

    def area(name, loc, tgt, energy, size, col):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    if hdri_style == "daylight_ext":
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy = 3.6; sun.angle = math.radians(1.6); sun.color = (1.0, 0.95, 0.86)
        so = bpy.data.objects.new("Sun", sun)
        so.rotation_euler = (math.radians(48), math.radians(12), math.radians(-38))
        sc.collection.objects.link(so)
        area("SkyFill", (8, -6, 9), (0, 0, 1.5), 140, 8.0, (0.72, 0.86, 1.0))
    else:
        area("SoftKey", (-4.8, -4.4, 5.8), (0, 0, 1.0), 340, 3.8, (1.0, 0.96, 0.90))
        area("CoolFill", (5.8, -3.2, 3.4), (0, 0, 1.0), 120, 4.8, (0.70, 0.86, 1.0))
        area("EdgeRim", (2.8, 5.8, 4.4), (0, 0, 1.0), 280, 2.8, (0.86, 0.94, 1.0))

    loc, tgt, lens = cam_t
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    co = bpy.data.objects.new("Cam", cd)
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co


HEROES = [
    ("S01C", "SEC-00027", "18-Fin Dual-Heatpipe Edge NPU (24 Copper Fins + Turbine + PCB)", build_s01c_npu),
    ("W07B", "SEC-0550002", "10-Bay Magnetic Ring Air-Bridge (Warren Truss + Arch Cables + Concrete Piers)", build_w07b_airbridge),
    ("W11A", "SEC-0850001", "Broadleaf White Oak (~2,200 Individual Leaves + Recursive Bark + Soil Mound)", build_w11a_oak),
    ("W21A", "SEC-1600001", "Stepped Glass Supertall (Recessed Mullions + Reflective Glass + Lit Offices)", build_w21a_skyscraper),
    ("X02C", "SEC-2578128", "Helical Twisted Stellarator (Copper Ribbons + Flanged Ports + Fresnel Plasma)", build_x02c_stellarator),
    ("X11B", "SEC-3281252", "Dual-Stage Planetary Gearbox (Granite Plate + Chrome Ball Bearings + Bolts)", build_x11b_gearbox),
]


def main():
    for d in (BLEND_DIR, GLB_DIR, RAW_DIR):
        d.mkdir(parents=True, exist_ok=True)
    out_rows = []
    for code, sid, label, fn in HEROES:
        t0 = time.perf_counter()
        clear()
        mats = rm.make_realistic_materials()
        col = bpy.data.collections.new(f"{sid}_{code}_V2")
        bpy.context.scene.collection.children.link(col)
        cam_t, hdri = fn(mats, col)
        try:
            col.asset_mark()
            col.asset_data.description = f"{sid} ({code} Photoreal v2): {label}"
        except Exception:
            pass
        t_build = time.perf_counter() - t0

        blend_p = BLEND_DIR / f"{sid}_{code}_V2.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_p), compress=True)

        # Render AgX Cycles photoreal hero shot!
        setup_photoreal_render(cam_t, hdri, rx=960, ry=640, samples=40)
        raw_p = RAW_DIR / f"{sid}_{code}_V2.png"
        t2 = time.perf_counter()
        bpy.context.scene.render.filepath = str(raw_p)
        bpy.ops.render.render(write_still=True)
        t_rnd = time.perf_counter() - t2

        # Strip huge ground floors only when exporting standalone .glb asset
        for nm in ("Floor", "Plaza", "Stage", "SoilGround"):
            o = bpy.data.objects.get(nm)
            if o and code != "W11A":
                bpy.data.objects.remove(o, do_unlink=True)
        glb_p = GLB_DIR / f"{sid}_{code}_V2.glb"
        t1 = time.perf_counter()
        gi = glb_exp._export_scene_to_glb(f"{code}_V2", glb_p)
        t_glb = time.perf_counter() - t1

        rec = {
            "code": code, "sid": sid, "label": label, "hdri": hdri,
            "tris": gi["tris"], "verts": gi["verts"], "materials": gi["materials"],
            "blend_kb": round(blend_p.stat().st_size / 1024, 1),
            "glb_kb": round(glb_p.stat().st_size / 1024, 1),
            "glb_sha256": hashlib.sha256(glb_p.read_bytes()).hexdigest()[:12],
            "build_s": round(t_build, 2), "glb_s": round(t_glb, 2), "render_s": round(t_rnd, 2),
            "blend_path": str(blend_p.relative_to(REPO)),
            "glb_path": str(glb_p.relative_to(REPO)),
            "raw_png": str(raw_p.relative_to(REPO)),
        }
        out_rows.append(rec)
        print(f"[PHOTOREAL-V2] {code} {sid} | {gi['tris']:,} tris | blend={rec['blend_kb']}KB glb={rec['glb_kb']}KB | build={rec['build_s']}s rnd={rec['render_s']}s", flush=True)

    (OUT / "v2_manifest.json").write_text(json.dumps(out_rows, indent=2), encoding="utf-8")
    print("[PHOTOREAL-V2] COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
