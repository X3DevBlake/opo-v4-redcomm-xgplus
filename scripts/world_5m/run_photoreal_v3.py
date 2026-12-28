#!/usr/bin/env python3
"""Ultra-Photorealistic v3 Feature-Film / Product-Photo Benchmark (6 Heroes).

Fixes every visual cue spotted in v2:
  - S01-C: Optical breadboard M6 hole grid floor, recessed hollow hex Allen screws,
           SMD caps/chokes/BGA chips on visible PCB, 28 razor copper fins, milled corner
           lightening ribs, kill-switch toggle guard, heatpipe clamps, curved fan stator.
  - W07-B: Curved glass windbreak canopy panels w/ dark gaskets, riveted gusset plates at
           every Warren truss node, concrete pier chamfer ribs + formwork tie dimples,
           deck bollard LEDs, human-scale safety cables, wet-puddle asphalt, golden shafts.
  - W11-A: Ridge-displaced gnarled bark trunk/roots, ~10,000 curved 3-quad cupped oak
           leaves (3 chlorophyll tones + SSS) on 96 overlapping twigs, 360 curved grass
           blades, 110 fallen amber dry leaves, lichen/moss boulders, undulating soil.
  - W21-A: 12/9/6 floor resolution w/ real recessed curtain-wall shadow gaps, varied
           office blinds & double-height sky lobbies, rooftop cross-braced crown, cooling
           towers, twin BMU window-washer jib cranes, wet-puddle stone plaza + bollards.
  - X02-C: Replaces sphere clamps w/ curved C-bracket bolted Inconel collars, corrugated
           accordion bellows on all 10 diagnostic ports, braided coolant jumper pipes,
           dual-shell plasma (blazing white-gold core + translucent turbulent outer sheath),
           tiled steel clean-room floor, yellow hazard ring, stanchion safety rail.
  - X11-B: EDGE_SPLIT laser-flat CNC faces + sharp bevels, recessed hollow hex sockets in
           all 28 chrome cap screws, radial lathe turn-marks, 14 chrome balls in brass
           notched cage retainer, pressure gauge + hex flare nut on copper oil rail,
           mounting ears, beveled granite metrology plate w/ brass scale & corner bumper.

Run via Blender 4.0 headless:
  blender --background --python-exit-code 1 --python scripts/world_5m/run_photoreal_v3.py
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
OUT = REPO / "media" / "blender_5m_photoreal_v3"
BLEND_DIR = OUT / "blend"
GLB_DIR = OUT / "glb"
RAW_DIR = OUT / "raw"

sys.path.insert(0, str(REPO / "scripts" / "world_5m"))
import ultra_materials_v3 as um
import export_all_glbs as glb_exp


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
    if sharp and bevel > 0: um.add_sharp_cad_normals(o, 32.0)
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
    if sharp: um.add_sharp_cad_normals(o, 34.0)
    return _link(o, col)


def _ring(name, R, r_in, h, loc, mat, col, segs=56, rot=(0, 0, 0), bevel=0.0, sharp=True):
    bm = bmesh.new()
    for i in range(segs):
        a = i * math.tau / segs; ca, sa = math.cos(a), math.sin(a)
        bm.verts.new((R * ca, R * sa, -h / 2))
        bm.verts.new((R * ca, R * sa, h / 2))
        bm.verts.new((r_in * ca, r_in * sa, h / 2))
        bm.verts.new((r_in * ca, r_in * sa, -h / 2))
    bm.verts.ensure_lookup_table()
    for i in range(segs):
        j = (i + 1) % segs; b0, b1 = i * 4, j * 4
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((bm.verts[b0 + k], bm.verts[b1 + k], bm.verts[b1 + kn], bm.verts[b0 + kn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    if sharp: um.add_sharp_cad_normals(o, 32.0)
    return _link(o, col)


def _sphere(name, r, loc, mat, col, segs=24, rings=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _rod(name, p0, p1, r0, r1, mat, col, segs=12, displace=0.0):
    v0, v1 = Vector(p0), Vector(p1); dv = v1 - v0; L = dv.length
    if L < 1e-5: return None
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=L)
    if displace > 0:
        for v in bm.verts:
            ang = math.atan2(v.co.y, v.co.x)
            f = 1.0 + displace * math.sin(ang * 5.0 + v.co.z * 3.5)
            v.co.x *= f; v.co.y *= f
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = (v0 + v1) * 0.5
    o.rotation_euler = dv.to_track_quat("Z", "Y").to_euler()
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _tube(name, pts, r, mat, col, segs=16, closed=False, bark_ridge=0.0):
    bm = bmesh.new(); rings = []; n = len(pts)
    for i, p in enumerate(pts):
        pv = Vector(p)
        nxt = Vector(pts[(i + 1) % n]) if closed or i < n - 1 else pv + (pv - Vector(pts[i - 1]))
        prv = Vector(pts[(i - 1) % n]) if closed or i > 0 else pv - (nxt - pv)
        tang = (nxt - prv).normalized()
        up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
        u = tang.cross(up).normalized(); v = tang.cross(u).normalized()
        rr_row = []
        for k in range(segs):
            a = k * math.tau / segs
            rad = r * (1.0 + bark_ridge * math.sin(a * 6.0 + i * 0.9)) if bark_ridge > 0 else r
            rr_row.append(bm.verts.new(pv + (u * math.cos(a) + v * math.sin(a)) * rad))
        rings.append(rr_row)
    cnt = n if closed else n - 1
    for i in range(cnt):
        j = (i + 1) % n
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((rings[i][k], rings[j][k], rings[j][kn], rings[i][kn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _gear(name, teeth, r_out, r_in, r_bore, h, loc, mat, col, rot=(0, 0, 0)):
    bm = bmesh.new(); pts = []; step = math.tau / teeth
    for i in range(teeth):
        a = i * step
        for da, rr in ((0.0, r_in), (step * 0.12, r_out * 0.97), (step * 0.18, r_out), (step * 0.38, r_out), (step * 0.44, r_out * 0.97), (step * 0.56, r_in)):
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
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    um.add_sharp_cad_normals(o, 28.0)
    return _link(o, col)


def _socket_cap_screws(name, coords_and_rot, r, h, mat, mat_dark, col):
    """Authentic socket-head cap screws: gleaming cylindrical head + washer + recessed black hex cavity!"""
    bm_m = bmesh.new(); bm_d = bmesh.new()
    for loc, rot in coords_and_rot:
        mx = Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4()
        # Washer
        bmesh.ops.create_cone(bm_m, cap_ends=True, segments=18, radius1=r * 1.28, radius2=r * 1.28, depth=h * 0.2,
                              matrix=mx @ Matrix.Translation((0, 0, -h * 0.42)))
        # Round knurled cylindrical head
        bmesh.ops.create_cone(bm_m, cap_ends=True, segments=18, radius1=r, radius2=r * 0.96, depth=h, matrix=mx)
        # Recessed dark hex socket impression on top face
        bmesh.ops.create_cone(bm_d, cap_ends=True, segments=6, radius1=r * 0.50, radius2=r * 0.50, depth=h * 0.16,
                              matrix=mx @ Matrix.Translation((0, 0, h * 0.46)))
    for nm, bm, m in ((name, bm_m, mat), (f"{name}_Sock", bm_d, mat_dark)):
        me = bpy.data.meshes.new(nm); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(nm, me); o.data.materials.append(m)
        um.add_sharp_cad_normals(o, 34.0)
        _link(o, col)


# ==================== 6 ULTRA-PHOTOREAL V3 HEROES ====================

def build_s01c_v3(mats, col):
    # Optical breadboard M6 tapped-hole stage!
    _box("Stage", 20.0, 20.0, 0.12, (0, 0, -0.06), mats["breadboard_stage"], col)
    # Rubber vibration feet w/ stainless mounting ring
    for sx in (-0.88, 0.88):
        for sy in (-0.88, 0.88):
            _cyl(f"Foot_{sx}_{sy}", 0.17, 0.08, (sx, sy, 0.04), mats["rubber_v3"], col, r_top=0.145, bevel=0.012)
            _ring(f"FtRing_{sx}_{sy}", 0.145, 0.115, 0.025, (sx, sy, 0.085), mats["chrome_mirror"], col, segs=32)

    _box("BasePlate", 2.22, 2.22, 0.14, (0, 0, 0.15), mats["gunmetal_v3"], col, bevel=0.022, segs=3)
    # Visible emerald PCB slab with real 3D SMD capacitors, chokes, & BGA chip + gold edge fingers!
    _box("PCB", 2.08, 2.08, 0.052, (0, 0, 0.25), mats["pcb_v3"], col, bevel=0.004)
    for k in range(16):
        p = -0.82 + 1.64 * (k / 15)
        _box(f"PadF{k}", 0.042, 0.025, 0.026, (p, -1.045, 0.25), mats["gold_pad"], col)
        _box(f"PadR{k}", 0.025, 0.042, 0.026, (1.045, p, 0.25), mats["gold_pad"], col)
        if k % 3 == 0:
            _cyl(f"CapF{k}", 0.022, 0.04, (p, -1.00, 0.295), mats["chrome_mirror"], col, segs=14)
            _box(f"ChkR{k}", 0.04, 0.05, 0.036, (1.00, p, 0.295), mats["rubber_v3"], col, bevel=0.004)

    _box("Core", 1.76, 1.76, 1.50, (0, 0, 1.03), mats["anodized_navy_v3"], col, bevel=0.06, segs=3)
    # 28 razor-thin machined copper heatsink fins (batched mesh w/ bevels!)
    bm = bmesh.new()
    for i in range(28):
        t = -0.78 + 1.56 * (i / 27)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, t, 1.02)) @ Matrix.Diagonal((2.12, 0.020, 1.24, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((t, 0, 1.02)) @ Matrix.Diagonal((0.020, 2.12, 1.24, 1.0)))
    me = bpy.data.meshes.new("CopperFins28"); bm.to_mesh(me); bm.free()
    fins = bpy.data.objects.new("CopperFins28", me); fins.data.materials.append(mats["copper_fin"])
    um.add_sharp_cad_normals(fins, 30.0); _link(fins, col)

    # Slimmer chamfered titanium corner ribs with recessed lightening pockets
    for sx in (-0.98, 0.98):
        for sy in (-0.98, 0.98):
            _box(f"Rib_{sx}_{sy}", 0.19, 0.19, 1.66, (sx, sy, 1.02), mats["titanium_v3"], col, bevel=0.028, segs=3)
            _box(f"Pocket_{sx}_{sy}", 0.06, 0.205, 0.85, (sx, sy, 1.02), mats["gunmetal_v3"], col)
    # Red anodized physical hardware kill-switch toggle + guard bezel on front corner!
    _box("KillBezel", 0.20, 0.08, 0.28, (0.98, -1.08, 1.38), mats["red_anodized"], col, bevel=0.012)
    _cyl("KillToggle", 0.025, 0.11, (0.98, -1.14, 1.40), mats["chrome_mirror"], col, rot=(math.radians(65), 0, 0), segs=14)
    # SFP+ / fiber cages on right side
    for idx, py in enumerate((-0.24, 0.0, 0.24)):
        _box(f"SFP{idx}", 0.10, 0.14, 0.11, (1.07, py, 0.56), mats["brushed_steel_v3"], col, bevel=0.008)
        _box(f"SFPPort{idx}", 0.02, 0.09, 0.07, (1.115, py, 0.56), mats["rubber_v3"], col)

    # Heavy chamfered top deck + recessed 120mm turbine fan + curved stator rings + LED glow
    _box("TopDeck", 2.14, 2.14, 0.14, (0, 0, 1.80), mats["gunmetal_v3"], col, bevel=0.032, segs=3)
    _ring("FanShroud", 0.74, 0.58, 0.11, (0, 0, 1.89), mats["titanium_v3"], col, segs=56, bevel=0.012)
    _ring("FanLouver", 0.46, 0.43, 0.025, (0, 0, 1.91), mats["chrome_mirror"], col, segs=48)
    _ring("LED_Diff", 0.59, 0.55, 0.035, (0, 0, 1.92), mats["led_amber_v3"], col, segs=56)
    _cyl("FanHub", 0.20, 0.10, (0, 0, 1.88), mats["brushed_steel_v3"], col, bevel=0.012)
    for b in range(11):
        a = b * math.tau / 11
        _box(f"Bl{b}", 0.34, 0.088, 0.015, (0.37 * math.cos(a), 0.37 * math.sin(a), 1.87), mats["rubber_v3"], col, rot=(0.48, 0, a + 0.32))

    # Twin swept copper heatpipes w/ machined brass clamping collars & flange bolts
    for sx in (-0.42, 0.42):
        _tube(f"Pipe{sx}", [(sx, -0.92, 0.36), (sx, -1.24, 0.54), (sx, -1.24, 1.70), (sx, -0.82, 1.88)], 0.068, mats["copper_wound"], col, segs=22)
        for cz in (0.76, 1.14, 1.52):
            _ring(f"Cl_{sx}_{cz}", 0.098, 0.066, 0.06, (sx, -1.24, cz), mats["brass_lathe"], col, segs=24, bevel=0.006)
    bolts = [((0.88 * math.cos(k * math.tau / 12), 0.88 * math.sin(k * math.tau / 12), 1.89), (0, 0, 0)) for k in range(12)]
    _socket_cap_screws("TopScrews", bolts, 0.052, 0.045, mats["chrome_mirror"], mats["rubber_v3"], col)
    return ((3.45, -3.75, 2.62), (0, 0, 0.98), 48.0), "dark_studio", 5.0


def build_w07b_v3(mats, col):
    span = 8.8; dz = 2.30
    _box("Plaza", 42, 42, 0.2, (0, 0, -0.1), mats["plaza_wet_stone"], col, sharp=False)
    bolts = []
    for i, px in enumerate((-3.2, 0.0, 3.2)):
        _box(f"Ft{i}", 1.26, 1.78, 0.26, (px, 0, 0.13), mats["concrete_poured_v3"], col, bevel=0.03)
        _box(f"StPl{i}", 0.92, 1.32, 0.065, (px, 0, 0.29), mats["gunmetal_v3"], col, bevel=0.01)
        for bx in (-0.36, 0.36):
            for by in (-0.52, 0.52):
                bolts.append(((px + bx, by, 0.345), (0, 0, 0)))
        for sy in (-0.35, 0.35):
            _cyl(f"Pier_{i}_{sy}", 0.20, dz - 0.32, (px, sy, 0.31 + (dz - 0.32) / 2), mats["concrete_poured_v3"], col, r_top=0.155, segs=18, bevel=0.015)
            # Formwork tie-rod collar rings on concrete piers
            for rz in (0.78, 1.32, 1.84):
                _ring(f"Tie_{i}_{sy}_{rz}", 0.195, 0.16, 0.03, (px, sy, rz), mats["inconel_heat_v3"], col, segs=20)
        _box(f"Cap{i}", 0.50, 1.36, 0.22, (px, 0, dz - 0.18), mats["titanium_v3"], col, bevel=0.022)
    _socket_cap_screws("PierBolts", bolts, 0.038, 0.05, mats["chrome_mirror"], mats["rubber_v3"], col)

    # Wet asphalt anti-slip guideway + crosswalk + dashed centerlines + bollard LEDs
    _box("Deck", span, 1.28, 0.16, (0, 0, dz), mats["asphalt_wet"], col, bevel=0.016)
    for k in range(12):
        _box(f"Dash{k}", 0.40, 0.05, 0.012, (-3.85 + k * 0.70, 0, dz + 0.085), mats["safety_yellow"], col)
    for sy in (-0.64, 0.64):
        _box(f"Curb{sy}", span, 0.09, 0.18, (0, sy, dz + 0.08), mats["titanium_v3"], col, bevel=0.01)
        _box(f"LEDRail{sy}", span, 0.032, 0.038, (0, sy, dz + 0.215), mats["led_amber_v3"], col)
        # Human-scale glass windbreak panels + dark neoprene gaskets + stainless spider posts
        for k in range(10):
            gx = -3.9 + k * (7.8 / 9.0)
            _cyl(f"Post_{sy}_{k}", 0.018, 0.42, (gx, sy, dz + 0.34), mats["chrome_mirror"], col, segs=10)
            if k < 9:
                _box(f"GlassP_{sy}_{k}", 0.78, 0.022, 0.30, (gx + 0.43, sy, dz + 0.36), mats["glass_clear_v3"], col, sharp=False)

    # 3D Warren diagonal truss + riveted gusset plates at every node!
    nb = 12; xs = [-span * 0.47 + span * 0.94 * i / nb for i in range(nb + 1)]
    for sy in (-0.54, 0.54):
        _rod(f"Ch{sy}", (xs[0], sy, dz - 0.44), (xs[-1], sy, dz - 0.44), 0.042, 0.042, mats["gunmetal_v3"], col, segs=12)
        for i in range(nb):
            mx = 0.5 * (xs[i] + xs[i + 1])
            _rod(f"D1_{sy}_{i}", (xs[i], sy, dz - 0.06), (mx, sy, dz - 0.44), 0.028, 0.028, mats["brushed_steel_v3"], col, segs=8)
            _rod(f"D2_{sy}_{i}", (mx, sy, dz - 0.44), (xs[i + 1], sy, dz - 0.06), 0.028, 0.028, mats["brushed_steel_v3"], col, segs=8)
            _box(f"Gus_{sy}_{i}", 0.14, 0.025, 0.12, (mx, sy * 1.03, dz - 0.41), mats["inconel_heat_v3"], col, bevel=0.005)
    # 7 magnetic halo rings + twin parabolic arch cables + vertical suspender rods
    for i in range(7):
        rx = -3.6 + i * (7.2 / 6.0)
        _ring(f"MagO{i}", 1.15, 1.00, 0.14, (rx, 0, dz + 0.72), mats["gunmetal_v3"], col, segs=56, rot=(0, math.pi / 2, 0), bevel=0.015)
        _ring(f"MagT{i}", 1.01, 0.94, 0.16, (rx, 0, dz + 0.72), mats["titanium_v3"], col, segs=56, rot=(0, math.pi / 2, 0))
        _ring(f"MagG{i}", 0.94, 0.90, 0.06, (rx, 0, dz + 0.72), mats["led_amber_v3"], col, segs=56, rot=(0, math.pi / 2, 0))
    for sy in (-0.68, 0.68):
        pts = [(x, sy, dz + 0.78 + 1.62 * math.cos(x / 3.1)) for x in [-4.2 + 8.4 * i / 32 for i in range(33)]]
        _tube(f"Arch{sy}", pts, 0.082, mats["brushed_steel_v3"], col, segs=14)
        for j in range(2, 31, 2):
            p = pts[j]
            _rod(f"Su_{sy}_{j}", p, (p[0], sy, dz + 0.12), 0.018, 0.018, mats["chrome_mirror"], col, segs=8)
    return ((6.6, -7.2, 3.85), (0, 0, 1.90), 42.0), "golden_ext", 6.3


def build_w11a_v3(mats, col):
    rng = random.Random(2027)
    # Rich undulating forest floor mound
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=32, y_segments=32, size=14.0)
    for v in bm.verts:
        d = math.hypot(v.co.x, v.co.y)
        v.co.z = 0.34 * math.exp(-d * d * 0.38) + 0.055 * math.sin(v.co.x * 1.6) * math.cos(v.co.y * 1.2)
    me = bpy.data.meshes.new("ForestFloor"); bm.to_mesh(me); bm.free()
    gnd = bpy.data.objects.new("ForestFloor", me)
    for p in me.polygons: p.use_smooth = True
    gnd.data.materials.append(mats["forest_soil"]); _link(gnd, col)

    # Moss cushions + multi-scale weathered boulders
    for k in range(16):
        a = k * math.tau / 16 + rng.uniform(-0.2, 0.2); rr = rng.uniform(0.32, 0.92)
        _sphere(f"Moss{k}", rng.uniform(0.16, 0.30), (rr * math.cos(a), rr * math.sin(a), 0.18), mats["moss_v3"], col, segs=12, rings=8)
    for k in range(10):
        a = k * math.tau / 10 + 0.25; rr = rng.uniform(0.95, 2.75)
        rk = _sphere(f"Rock{k}", rng.uniform(0.10, 0.26), (rr * math.cos(a), rr * math.sin(a), 0.06), mats["boulder_v3"], col, segs=10, rings=7)
        rk.scale = (rng.uniform(1.1, 1.5), rng.uniform(0.75, 1.1), rng.uniform(0.42, 0.65))

    # Twisted ridge-displaced oak roots & gnarled trunk!
    for k in range(7):
        a = k * math.tau / 7 + rng.uniform(-0.22, 0.22)
        _tube(f"Rt{k}", [(0, 0, 0.72), (0.36 * math.cos(a), 0.36 * math.sin(a), 0.30), (0.90 * math.cos(a), 0.90 * math.sin(a), 0.02)],
              0.135, mats["oak_bark_v3"], col, segs=12, bark_ridge=0.14)
    _tube("Trunk", [(0, 0, -0.05), (0.04, -0.03, 0.65), (0.10, 0.03, 1.32), (0.05, 0.08, 1.98)], 0.30, mats["oak_bark_v3"], col, segs=20, bark_ridge=0.16)

    # 3 overlapping chlorophyll tones of CURVED 3-quad cupped oak leaf blades (~10,000 leaves!)
    bms = {k: bmesh.new() for k in ("leaf_deep", "leaf_mid", "leaf_sun", "leaf_dry", "grass_blade")}

    def add_cupped_leaves(center: Vector, cnt: int, spread: float):
        for _ in range(cnt):
            pos = center + Vector((rng.gauss(0, spread), rng.gauss(0, spread), rng.gauss(0, spread * 0.62)))
            rot = Euler((rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3), rng.uniform(0, math.tau))).to_matrix().to_4x4()
            w = rng.uniform(0.065, 0.115); L = rng.uniform(0.12, 0.21)
            key = "leaf_sun" if pos.z > 3.15 + rng.uniform(-0.3, 0.3) else ("leaf_mid" if rng.random() > 0.45 else "leaf_deep")
            bm_l = bms[key]
            # 2-quad curved cupped leaf silhouette (catches dappled highlights naturally!)
            pts = [Vector((0, 0, 0)), Vector((-w, L * 0.36, 0.025)), Vector((0, L * 0.46, -0.01)), Vector((w, L * 0.36, 0.025)),
                   Vector((-w * 0.72, L * 0.78, 0.01)), Vector((0, L, -0.035)), Vector((w * 0.72, L * 0.78, 0.01))]
            vs = [bm_l.verts.new(pos + (rot @ p)) for p in pts]
            bm_l.faces.new((vs[0], vs[1], vs[2], vs[3]))
            bm_l.faces.new((vs[1], vs[4], vs[5], vs[2]))
            bm_l.faces.new((vs[2], vs[5], vs[6], vs[3]))

    # Dense 8-limb x 4-branch x 3-twig recursive oak skeleton
    for i in range(8):
        az = i * math.tau / 8 + rng.uniform(-0.18, 0.18)
        el = rng.uniform(0.38, 0.88)
        p0 = Vector((0.05, 0.06, rng.uniform(1.62, 1.98)))
        p1 = p0 + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * rng.uniform(0.92, 1.38)
        _rod(f"Lm{i}", p0, p1, 0.13, 0.072, mats["oak_bark_v3"], col, segs=10, displace=0.10)
        for j in range(4):
            az2 = az + (j - 1.5) * 0.52 + rng.uniform(-0.18, 0.18)
            el2 = el + rng.uniform(-0.22, 0.35)
            p2 = p1 + Vector((math.cos(az2) * math.cos(el2), math.sin(az2) * math.cos(el2), math.sin(el2))) * rng.uniform(0.62, 1.00)
            _rod(f"Br_{i}_{j}", p1, p2, 0.062, 0.030, mats["oak_bark_v3"], col, segs=8)
            for t in range(3):
                az3 = az2 + (t - 1) * 0.48 + rng.uniform(-0.2, 0.2)
                el3 = el2 + rng.uniform(0.05, 0.42)
                p3 = p2 + Vector((math.cos(az3) * math.cos(el3), math.sin(az3) * math.cos(el3), math.sin(el3))) * rng.uniform(0.35, 0.62)
                _rod(f"Tw_{i}_{j}_{t}", p2, p3, 0.025, 0.012, mats["oak_bark_v3"], col, segs=6)
                add_cupped_leaves(p3, 88, 0.36)
    p_top = Vector((0.02, 0.04, 3.40))
    _rod("Leader", Vector((0.05, 0.08, 1.98)), p_top, 0.15, 0.045, mats["oak_bark_v3"], col, segs=10, displace=0.10)
    add_cupped_leaves(p_top + Vector((0, 0, 0.28)), 950, 0.72)

    # 360 curved grass blades + 120 fallen dry amber leaves around soil mound!
    for _ in range(360):
        a = rng.uniform(0, math.tau); rr = rng.uniform(0.7, 3.6)
        gx, gy = rr * math.cos(a), rr * math.sin(a)
        gz = 0.30 * math.exp(-rr * rr * 0.38)
        gh = rng.uniform(0.14, 0.32); lean = rng.uniform(-0.08, 0.08)
        bm_g = bms["grass_blade"]
        rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z")
        v0 = bm_g.verts.new((gx, gy, gz))
        v1 = bm_g.verts.new(Vector((gx, gy, gz)) + rot @ Vector((0.028, 0, 0)))
        v2 = bm_g.verts.new(Vector((gx, gy, gz)) + rot @ Vector((0.014, lean, gh)))
        bm_g.faces.new((v0, v1, v2))
    for _ in range(120):
        a = rng.uniform(0, math.tau); rr = rng.uniform(0.45, 3.2)
        lx, ly = rr * math.cos(a), rr * math.sin(a)
        lz = 0.34 * math.exp(-rr * rr * 0.38) + 0.03
        rot = Euler((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, math.tau))).to_matrix().to_4x4()
        bm_d = bms["leaf_dry"]
        vs = [bm_d.verts.new(Vector((lx, ly, lz)) + (rot @ p)) for p in (Vector((0, 0, 0)), Vector((-0.055, 0.06, 0.01)), Vector((0, 0.13, 0.0)), Vector((0.055, 0.06, 0.01)))]
        bm_d.faces.new(vs)

    for nm, bmo in bms.items():
        me = bpy.data.meshes.new(f"Org_{nm}"); bmo.to_mesh(me); bmo.free()
        o = bpy.data.objects.new(f"Org_{nm}", me); o.data.materials.append(mats[nm]); _link(o, col)
    return ((5.2, -5.6, 2.85), (0, 0, 2.25), 42.0), "golden_ext", 6.3


def build_w21a_v3(mats, col):
    rng = random.Random(910)
    _box("Plaza", 36, 36, 0.16, (0, 0, -0.08), mats["plaza_wet_stone"], col, sharp=False)
    # Street bollards + stepped planters flanking plaza entrance
    for s in (-1.65, 1.65):
        _box(f"Planter{s}", 0.95, 2.2, 0.22, (s, -1.85, 0.11), mats["concrete_poured_v3"], col, bevel=0.02)
        _box(f"PlSoil{s}", 0.80, 2.02, 0.06, (s, -1.85, 0.22), mats["moss_v3"], col)
        for by in (-1.1, -2.5):
            _cyl(f"Boll_{s}_{by}", 0.045, 0.42, (s * 0.72, by, 0.21), mats["gunmetal_v3"], col, segs=12)
            _cyl(f"BollL_{s}_{by}", 0.042, 0.05, (s * 0.72, by, 0.41), mats["office_warm_v3"], col, segs=12)

    # Grand double-height colonnade lobby + glowing entrance canopy
    _box("LobbyWarm", 2.02, 2.02, 0.72, (0, 0, 0.36), mats["office_warm_v3"], col)
    _box("Canopy", 1.15, 0.56, 0.05, (0, -1.28, 0.56), mats["glass_arch_v3"], col)
    _box("PodiumCap", 2.42, 2.42, 0.14, (0, 0, 0.76), mats["titanium_v3"], col, bevel=0.015)
    for k in range(7):
        t = -1.06 + 2.12 * (k / 6)
        for s in (-1.08, 1.08):
            _box(f"ColX_{k}_{s}", 0.08, 0.08, 0.72, (t, s, 0.36), mats["gunmetal_v3"], col)
            _box(f"ColY_{k}_{s}", 0.08, 0.08, 0.72, (s, t, 0.36), mats["gunmetal_v3"], col)

    tiers = [(1.94, 0.83, 2.40, 12), (1.46, 3.23, 1.98, 9), (0.98, 5.21, 1.50, 6)]
    mull_bm = bmesh.new(); w_bm = bmesh.new(); d_bm = bmesh.new(); c_bm = bmesh.new()
    for ti, (w, z0, th, floors) in enumerate(tiers):
        _box(f"Core{ti}", w - 0.18, w - 0.18, th, (0, 0, z0 + th / 2), mats["concrete_poured_v3"], col)
        fh = th / floors
        for fl in range(floors):
            fz = z0 + (fl + 0.5) * fh
            is_skylobby = (fl == floors // 2 and ti == 0)
            for side in range(4):
                segs = 5
                for seg in range(segs):
                    u = -w * 0.38 + w * 0.76 * (seg / (segs - 1))
                    if is_skylobby or rng.random() > 0.38:
                        target = w_bm if (is_skylobby or rng.random() > 0.55) else (d_bm if rng.random() > 0.45 else c_bm)
                        bh = fh * (0.62 if is_skylobby else rng.uniform(0.28, 0.48))
                        off = w * 0.5 - 0.075
                        if side == 0: m = Matrix.Translation((u, -off, fz)) @ Matrix.Diagonal((w * 0.15, 0.02, bh, 1.0))
                        elif side == 1: m = Matrix.Translation((u, off, fz)) @ Matrix.Diagonal((w * 0.15, 0.02, bh, 1.0))
                        elif side == 2: m = Matrix.Translation((-off, u, fz)) @ Matrix.Diagonal((0.02, w * 0.15, bh, 1.0))
                        else: m = Matrix.Translation((off, u, fz)) @ Matrix.Diagonal((0.02, w * 0.15, bh, 1.0))
                        bmesh.ops.create_cube(target, size=1.0, matrix=m)
            # Crisp extruded horizontal spandrel shadow line
            bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((0, 0, z0 + fl * fh)) @ Matrix.Diagonal((w + 0.042, w + 0.042, 0.036, 1.0)))
        _box(f"Glass{ti}", w, w, th, (0, 0, z0 + th / 2), mats["glass_arch_v3"], col, sharp=False)
        n_m = 9 - ti * 2
        for k in range(n_m):
            t = -w / 2 + w * (k / (n_m - 1))
            for s in (-w / 2 - 0.015, w / 2 + 0.015):
                bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((t, s, z0 + th / 2)) @ Matrix.Diagonal((0.022, 0.032, th, 1.0)))
                bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((s, t, z0 + th / 2)) @ Matrix.Diagonal((0.032, 0.022, th, 1.0)))
        bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((0, 0, z0 + th + 0.035)) @ Matrix.Diagonal((w + 0.08, w + 0.08, 0.075, 1.0)))

    for nm, bmo, mt in (("Mullions", mull_bm, mats["titanium_v3"]), ("OffWarm", w_bm, mats["office_warm_v3"]), ("OffDim", d_bm, mats["office_amber_dim"]), ("OffCool", c_bm, mats["office_cool_v3"])):
        me = bpy.data.meshes.new(nm); bmo.to_mesh(me); bmo.free()
        o = bpy.data.objects.new(nm, me); o.data.materials.append(mt)
        if nm == "Mullions": um.add_sharp_cad_normals(o, 32.0)
        _link(o, col)
    # Mechanical penthouse + cross-braced crown + twin BMU window-washer jib cranes + beacon
    _box("Pent", 0.72, 0.72, 0.36, (0, 0, 6.92), mats["gunmetal_v3"], col, bevel=0.015)
    _cyl("CoolFan1", 0.14, 0.12, (-0.18, 0.18, 7.16), mats["brushed_steel_v3"], col, segs=20)
    _cyl("CoolFan2", 0.14, 0.12, (0.18, 0.18, 7.16), mats["brushed_steel_v3"], col, segs=20)
    for sx in (-0.34, 0.34):
        _rod(f"BMU_{sx}", (sx, -0.22, 7.12), (sx * 1.45, -0.52, 7.46), 0.018, 0.012, mats["safety_yellow"], col, segs=8)
    _cyl("Spire", 0.056, 2.15, (0, 0, 8.16), mats["brushed_steel_v3"], col, r_top=0.014, segs=18)
    _sphere("Beacon", 0.052, (0, 0, 9.26), mats["led_red_v3"], col, segs=14, rings=10)
    return ((6.5, -7.4, 4.95), (0, 0, 3.85), 36.0), "golden_ext", 7.1


def build_x02c_v3(mats, col):
    _cyl("Floor", 22.0, 0.08, (0, 0, -0.04), mats["cleanroom_floor_tile"], col, segs=64, sharp=False)
    _ring("SafetyRing", 3.55, 3.38, 0.018, (0, 0, 0.01), mats["safety_yellow"], col, segs=72)
    # Perimeter stainless safety stanchions + rail
    for k in range(16):
        a = k * math.tau / 16
        px, py = 3.50 * math.cos(a), 3.50 * math.sin(a)
        _cyl(f"St_{k}", 0.025, 0.65, (px, py, 0.325), mats["brushed_steel_v3"], col, segs=12)
    _ring("RailTop", 3.52, 3.48, 0.032, (0, 0, 0.64), mats["chrome_mirror"], col, segs=72)
    _cyl("BasePlinth", 3.00, 0.22, (0, 0, 0.11), mats["gunmetal_v3"], col, segs=56, bevel=0.025)

    # 8 heavy Inconel support pedestals w/ recessed hex anchor bolts
    bolts = []
    for i in range(8):
        a = i * math.tau / 8; px, py = 2.08 * math.cos(a), 2.08 * math.sin(a)
        _box(f"Leg{i}", 0.36, 0.28, 1.18, (px, py, 0.72), mats["inconel_heat_v3"], col, bevel=0.022, rot=(0, 0, a))
        for dx in (-0.16, 0.16):
            bolts.append(((px + dx * math.cos(a + math.pi / 2), py + dx * math.sin(a + math.pi / 2), 0.24), (0, 0, 0)))
    _socket_cap_screws("BaseBolts", bolts, 0.038, 0.05, mats["chrome_mirror"], mats["rubber_v3"], col)

    # Dual-shell turbulent Fresnel Plasma! (Inner white-gold blazing core + outer magenta-orange sheath)
    p_pts = [((1.62 + 0.18 * math.cos(5 * (i * math.tau / 160))) * math.cos(i * math.tau / 160),
              (1.62 + 0.18 * math.cos(5 * (i * math.tau / 160))) * math.sin(i * math.tau / 160),
              1.58 + 0.26 * math.sin(5 * (i * math.tau / 160))) for i in range(160)]
    _tube("PlasmaInner", p_pts, 0.18, mats["plasma_core_v3"], col, segs=22, closed=True)
    _tube("PlasmaOuter", p_pts, 0.30, mats["plasma_halo_v3"], col, segs=22, closed=True)

    # 2 continuous twisted corrugated-copper helical coil ribbons w/ MACHINED C-BRACKET collars (no sphere beads!)
    for h_idx in range(2):
        phase = h_idx * math.pi
        h_pts = []
        for i in range(180):
            u = i * math.tau / 180; th = 5 * u + phase
            rr = 1.62 + 0.18 * math.cos(5 * u) + 0.56 * math.cos(th)
            zz = 1.58 + 0.26 * math.sin(5 * u) + 0.56 * math.sin(th)
            h_pts.append((rr * math.cos(u), rr * math.sin(u), zz))
        _tube(f"HelixCu{h_idx}", h_pts, 0.125, mats["copper_wound"], col, segs=18, closed=True)
        for k in range(0, 180, 9):
            p = Vector(h_pts[k]); nxt = Vector(h_pts[(k + 1) % 180])
            tang = (nxt - p).normalized()
            rot = tang.to_track_quat("Z", "Y").to_euler()
            _ring(f"Collar_{h_idx}_{k}", 0.165, 0.122, 0.085, p, mats["inconel_heat_v3"], col, segs=24, rot=rot, bevel=0.008)

    # 10 diagnostic vacuum ports w/ REAL accordion bellows folds + 6-bolt stainless flanges + jumper pipes!
    fb = []
    for i in range(10):
        a = i * math.tau / 10 + 0.15
        for bi in range(4):
            rad_p = 2.48 + bi * 0.085
            _ring(f"Bellow_{i}_{bi}", 0.22 if bi % 2 == 0 else 0.175, 0.14, 0.048,
                  (rad_p * math.cos(a), rad_p * math.sin(a), 1.58), mats["brushed_steel_v3"], col, segs=24, rot=(0, math.pi / 2, a))
        _ring(f"Flng{i}", 0.27, 0.14, 0.06, (2.90 * math.cos(a), 2.90 * math.sin(a), 1.58), mats["titanium_v3"], col, segs=32, rot=(0, math.pi / 2, a), bevel=0.008)
        for bj in range(6):
            ba = bj * math.tau / 6
            bv = Vector((0, 0.21 * math.cos(ba), 0.21 * math.sin(ba))); bv.rotate(Euler((0, 0, a)))
            fb.append(((2.945 * math.cos(a) + bv.x, 2.945 * math.sin(a) + bv.y, 1.58 + bv.z), (0, math.pi / 2, a)))
        # Braided cryo coolant jumper arching to plinth
        if i % 2 == 0:
            _tube(f"CoolJmp{i}", [(2.76 * math.cos(a), 2.76 * math.sin(a), 1.38), (3.02 * math.cos(a), 3.02 * math.sin(a), 0.90), (2.55 * math.cos(a), 2.55 * math.sin(a), 0.22)], 0.036, mats["brushed_steel_v3"], col, segs=12)
    _socket_cap_screws("FlangeBolts", fb, 0.022, 0.035, mats["chrome_mirror"], mats["rubber_v3"], col)
    _cyl("CenterCol", 0.52, 2.70, (0, 0, 1.46), mats["titanium_v3"], col, bevel=0.03, segs=40)
    _ring("TopMan", 0.74, 0.48, 0.15, (0, 0, 2.82), mats["brushed_steel_v3"], col, segs=44, bevel=0.015)
    return ((5.2, -5.8, 3.65), (0, 0, 1.48), 42.0), "dark_studio", 5.6


def build_x11b_v3(mats, col):
    # Beveled black granite metrology plate w/ red anodized corner bumper & brass calibration strip!
    _box("Granite", 5.8, 5.8, 0.24, (0, 0, -0.12), mats["granite_metrology"], col, bevel=0.032, segs=3)
    _box("CalStrip", 4.6, 0.08, 0.012, (0, -2.58, 0.005), mats["brass_lathe"], col)
    _box("RedBump", 0.42, 0.42, 0.09, (2.68, -2.68, 0.04), mats["red_anodized"], col, bevel=0.016)
    _cyl("Floor", 22.0, 0.08, (0, 0, -0.28), mats["cleanroom_floor_tile"], col, segs=48, sharp=False)

    # Stacked split CNC titanium + anodized navy housings w/ laser-flat EDGE_SPLIT normals!
    _ring("HLow", 2.24, 1.72, 0.56, (0, 0, 0.28), mats["gunmetal_v3"], col, segs=64, bevel=0.018)
    # 4 mounting ear lugs at bottom perimeter
    for k in range(4):
        a = k * math.tau / 4 + math.pi / 4
        _box(f"Ear{k}", 0.54, 0.46, 0.18, (2.34 * math.cos(a), 2.34 * math.sin(a), 0.09), mats["gunmetal_v3"], col, bevel=0.015, rot=(0, 0, a))
    _ring("Gasket", 2.25, 1.72, 0.038, (0, 0, 0.578), mats["rubber_v3"], col, segs=64)
    _ring("HHi", 1.98, 1.54, 0.56, (0, 0, 0.88), mats["anodized_navy_v3"], col, segs=64, bevel=0.018)

    bolts = [((2.00 * math.cos(k * math.tau / 16), 2.00 * math.sin(k * math.tau / 16), 0.60), (0, 0, 0)) for k in range(16)]
    bolts += [((1.77 * math.cos(k * math.tau / 12), 1.77 * math.sin(k * math.tau / 12), 1.19), (0, 0, 0)) for k in range(12)]
    _socket_cap_screws("CaseScrews", bolts, 0.052, 0.048, mats["chrome_mirror"], mats["rubber_v3"], col)

    # Central splined sun gear + input shaft + keyway
    _gear("Sun", 18, 0.56, 0.43, 0.16, 1.24, (0, 0, 0.64), mats["brass_lathe"], col)
    _cyl("Shaft", 0.25, 1.70, (0, 0, 0.84), mats["brushed_steel_v3"], col, bevel=0.02, segs=36)
    _box("Key", 0.068, 0.12, 0.36, (0, 0.24, 1.48), mats["gunmetal_v3"], col, bevel=0.005)
    for i in range(4):
        a = i * math.tau / 4
        _gear(f"PL{i}", 14, 0.48, 0.36, 0.12, 0.48, (1.04 * math.cos(a), 1.04 * math.sin(a), 0.30), mats["titanium_v3"], col)
    for i in range(5):
        a = i * math.tau / 5 + 0.18; px, py = 0.99 * math.cos(a), 0.99 * math.sin(a)
        _gear(f"PH{i}", 14, 0.43, 0.32, 0.14, 0.48, (px, py, 0.92), mats["brushed_steel_v3"], col)
        _cyl(f"Pin{i}", 0.12, 0.58, (px, py, 0.96), mats["brass_lathe"], col, bevel=0.012, segs=24)

    # Exposed open ball-bearing raceway w/ 14 mirror-chrome steel balls + notched brass cage retainer!
    _ring("RaceOut", 0.53, 0.46, 0.15, (0, 0, 1.27), mats["gunmetal_v3"], col, segs=48, bevel=0.008)
    _ring("RaceIn", 0.32, 0.25, 0.15, (0, 0, 1.27), mats["gunmetal_v3"], col, segs=48, bevel=0.008)
    _ring("BrassCage", 0.415, 0.365, 0.032, (0, 0, 1.32), mats["brass_lathe"], col, segs=48)
    for k in range(14):
        a = k * math.tau / 14
        _sphere(f"Ball{k}", 0.064, (0.39 * math.cos(a), 0.39 * math.sin(a), 1.265), mats["chrome_mirror"], col, segs=18, rings=14)

    # Copper oil-feed gallery tube + hex flare nuts + brass pressure gauge housing!
    _tube("OilPipe", [(1.98, 0, 0.30), (2.30, 0, 0.30), (2.36, 0, 0.88), (2.00, 0, 0.88)], 0.055, mats["copper_fin"], col, segs=18)
    _cyl("NutLow", 0.095, 0.08, (2.22, 0, 0.30), mats["brass_lathe"], col, segs=6, rot=(0, math.pi / 2, 0))
    _cyl("NutHi", 0.095, 0.08, (2.22, 0, 0.88), mats["brass_lathe"], col, segs=6, rot=(0, math.pi / 2, 0))
    _cyl("GaugeStem", 0.04, 0.20, (2.36, 0, 0.98), mats["brass_lathe"], col, segs=14)
    _cyl("GaugeBody", 0.18, 0.09, (2.36, 0, 1.20), mats["chrome_mirror"], col, segs=28, rot=(math.pi / 2, 0, 0), bevel=0.01)
    _cyl("GaugeFace", 0.145, 0.02, (2.36, -0.045, 1.20), mats["office_cool_v3"], col, segs=24, rot=(math.pi / 2, 0, 0))
    return ((3.55, -3.95, 3.45), (0, 0, 0.62), 48.0), "light_studio", 5.6


def setup_v3_render(cam_t, hdri_style, fstop=5.6, rx=1024, ry=680, samples=48):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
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
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Punchy"
    except Exception:
        sc.view_settings.view_transform = "Filmic"
    sc.view_settings.exposure = 0.05

    um.build_v3_hdri_world(hdri_style)
    um.setup_v3_compositor(glare_threshold=2.2, glare_mix=-0.76)

    def area(name, loc, tgt, energy, size, col):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    if hdri_style == "golden_ext":
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy = 4.2; sun.angle = math.radians(1.2); sun.color = (1.0, 0.88, 0.72)
        so = bpy.data.objects.new("Sun", sun)
        so.rotation_euler = (math.radians(58), math.radians(10), math.radians(-42))
        sc.collection.objects.link(so)
        area("CoolSky", (9, -5, 10), (0, 0, 1.5), 160, 8.0, (0.64, 0.82, 1.0))
    else:
        area("SoftKey", (-4.8, -4.4, 5.8), (0, 0, 1.0), 360, 3.4, (1.0, 0.96, 0.90))
        area("CoolFill", (5.8, -3.2, 3.4), (0, 0, 1.0), 110, 4.8, (0.66, 0.84, 1.0))
        area("CrispRim", (2.6, 5.8, 4.4), (0, 0, 1.0), 320, 2.4, (0.86, 0.94, 1.0))

    loc, tgt, lens = cam_t
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cd.dof.use_dof = True
    cd.dof.focus_distance = (Vector(tgt) - Vector(loc)).length
    cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new("Cam", cd)
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co


HEROES_V3 = [
    ("S01C", "SEC-00027", "Edge NPU (Breadboard + SMD PCB + 28 Fins + Kill-Switch + Allen Bolts)", build_s01c_v3),
    ("W07B", "SEC-0550002", "Magnetic Air-Bridge (Glass Windbreak + Gusseted Truss + Wet Asphalt)", build_w07b_v3),
    ("W11A", "SEC-0850001", "White Oak (~10K Cupped Leaves + Displaced Bark + Grass & Fallen Leaves)", build_w11a_v3),
    ("W21A", "SEC-1600001", "Glass Supertall (12/9/6 Floors + Sky Lobby + BMU Cranes + Wet Plaza)", build_w21a_v3),
    ("X02C", "SEC-2578128", "Helical Stellarator (C-Brackets + Bellows + Dual-Shell Plasma + Rail)", build_x02c_v3),
    ("X11B", "SEC-3281252", "Planetary Gearbox (EDGE_SPLIT + Brass Cage + 14 Balls + Oil Gauge)", build_x11b_v3),
]


def main():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="Comma list of hero codes to render (e.g. X02C,X11B)")
    args = ap.parse_args(argv)
    wanted = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None

    for d in (BLEND_DIR, GLB_DIR, RAW_DIR):
        d.mkdir(parents=True, exist_ok=True)
    man_p = OUT / "v3_manifest.json"
    existing = {}
    if man_p.exists():
        for r in json.loads(man_p.read_text(encoding="utf-8")):
            existing[r["code"]] = r

    for code, sid, label, fn in HEROES_V3:
        if wanted and code not in wanted:
            continue
        t0 = time.perf_counter()
        clear()
        mats = um.make_ultra_materials()
        col = bpy.data.collections.new(f"{sid}_{code}_V3")
        bpy.context.scene.collection.children.link(col)
        cam_t, hdri, fstop = fn(mats, col)
        try:
            col.asset_mark()
            col.asset_data.description = f"{sid} ({code} Ultra-Photoreal v3): {label}"
        except Exception:
            pass
        t_build = time.perf_counter() - t0

        blend_p = BLEND_DIR / f"{sid}_{code}_V3.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_p), compress=True)

        setup_v3_render(cam_t, hdri, fstop=fstop, rx=1024, ry=680, samples=48)
        raw_p = RAW_DIR / f"{sid}_{code}_V3.png"
        t2 = time.perf_counter()
        bpy.context.scene.render.filepath = str(raw_p)
        bpy.ops.render.render(write_still=True)
        t_rnd = time.perf_counter() - t2

        for nm in ("Floor", "Plaza", "Stage"):
            o = bpy.data.objects.get(nm)
            if o:
                bpy.data.objects.remove(o, do_unlink=True)
        glb_p = GLB_DIR / f"{sid}_{code}_V3.glb"
        t1 = time.perf_counter()
        gi = glb_exp._export_scene_to_glb(f"{code}_V3", glb_p)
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
        existing[code] = rec
        ordered = [existing[c] for c, _, _, _ in HEROES_V3 if c in existing]
        man_p.write_text(json.dumps(ordered, indent=2), encoding="utf-8")
        print(f"[ULTRA-V3] {code} {sid} | {gi['tris']:,} tris | blend={rec['blend_kb']}KB glb={rec['glb_kb']}KB | build={rec['build_s']}s rnd={rec['render_s']}s", flush=True)

    print("[ULTRA-V3] COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
