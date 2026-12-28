#!/usr/bin/env python3
"""Hyper-Photorealistic v4 Granular Macro & Architectural Benchmark (6 Heroes).

Pure Python / Blender 4.0.2 (zero image_gen, zero external textures, zero GPU):
  - Global: ShaderNodeBevel micro edge highlights, Nishita physical sky + Mist pass
    on exteriors, upward-normal micro-dust, heat-blued Inconel spectrum, packed PIL
    metrology/serial/PCB/gauge/placard textures, vignette + S-curve film color balance.
  - S01C: 36 copper fins w/ transverse solder tie-bars, silkscreened PCB + 80+ real
    SMD parts/BGA, riveted laser-etched serial plate, knurled kill-switch + status LEDs,
    SFP+ bail latches + braided fiber jumpers, swept airfoil turbine fan blades,
    true hollowed hex Allen bolts, optical breadboard + brass mm ruler + spare hex key.
  - W07B: Nishita golden sky + distant skyline silhouette, fluted piers w/ formwork tie
    dimples + grouted stud baseplates, wet asphalt w/ expansion joints + tactile curbs,
    curved glass windbreaks w/ EPDM gaskets & spider clamps, riveted truss gussets,
    hanger turnbuckles, anodized plaza benches + bollards + planters.
  - W11A: True 7-lobe curved white oak leaf blades (~16,000+ clumped airy leaves across
    4 SSS chlorophyll tones w/ pinnate vein bump), high-res fissured bark trunk/buttresses,
    9x4x4 recursive crooked boughs/twigs, bark shelf fungi, ~2,000 clustered grass blades,
    wild fern fronds, 420 curled fallen leaves, mossy lichen boulders, deadwood twigs.
  - W21A: Wavy double-glazed curtain wall (rippled real sky reflection!), deep vertical
    brise-soleil fins, interior slab ceilings/blinds/columns + landscaped sky lobby,
    tensioned steel cable entrance canopy + revolving vestibule, multi-branch courtyard
    trees in granite planters, distant skyline reflections, diagrid steel crown louvers,
    twin lattice BMU cranes w/ counterweights & cooling tower fans.
  - X02C: Yellow-black hazard chevron ring, 16 stanchions w/ dual cables, angled safety
    placard, heat-blued Inconel gusseted legs w/ leveling jacks, helical copper coils w/
    bolted C-clamp yokes + HV porcelain insulator stacks, 6-fold bellows + CF 8-bolt
    flanges w/ quartz plasma viewports, cryo jumpers w/ red valve handwheels, dual-shell
    turbulent plasma + overhead clean-room cryo gantry ring.
  - X11B: Crisp PIL 0-120 BAR pressure gauge w/ red arc, needle at 78 BAR, curved glass
    lens & knurled bezel angled toward lens, riveted laser-etched nameplate, involute gears
    w/ drilled lightening holes + C-clips, scalloped housing ribs, 16 balls in riveted
    notched brass cage, oil sight-glass showing amber ISO-46 oil, beveled granite plate
    w/ etched metric mm brass ruler & spare steel hex key.

Run via Blender 4.0 headless:
  blender --background --python-exit-code 1 --python scripts/world_5m/run_hyperreal_v4.py -- --only S01C,W07B,W11A
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO = Path(__file__).resolve().parent.parent.parent
OUT = REPO / "media" / "blender_5m_hyper_v4"
BLEND_DIR = OUT / "blend"
GLB_DIR = OUT / "glb"
RAW_DIR = OUT / "raw"

sys.path.insert(0, str(REPO / "scripts" / "world_5m"))
import hyper_materials_v4 as hm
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
    if sharp and bevel > 0: hm.add_sharp_cad_normals(o, 32.0)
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
    if sharp: hm.add_sharp_cad_normals(o, 34.0)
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
    if sharp: hm.add_sharp_cad_normals(o, 32.0)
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
            f = 1.0 + displace * (0.65 * math.sin(ang * 5.0 + v.co.z * 3.8) + 0.35 * math.cos(ang * 9.0 - v.co.z * 6.5))
            v.co.x *= f; v.co.y *= f
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = (v0 + v1) * 0.5
    o.rotation_euler = dv.to_track_quat("Z", "Y").to_euler()
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _tube(name, pts, r, mat, col, segs=16, closed=False, bark_ridge=0.0):
    bm = bmesh.new(); rings = []; n = len(pts)
    u_prev = None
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
            if u.length < 1e-4:
                up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
                u = tang.cross(up).normalized()
            else:
                u.normalize()
        v = tang.cross(u).normalized()
        u_prev = u
        rr_row = []
        for k in range(segs):
            a = k * math.tau / segs
            rad = r * (1.0 + bark_ridge * (0.65 * math.sin(a * 7.0 + i * 0.85) + 0.35 * math.cos(a * 13.0 - i * 1.3))) if bark_ridge > 0 else r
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


def _uv_quad_front(name, w, h, loc, rot, mat, col):
    """Upright UV plane facing local -Y (toward front cameras)."""
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((-w / 2, 0, -h / 2)), bm.verts.new((w / 2, 0, -h / 2)),
          bm.verts.new((w / 2, 0, h / 2)), bm.verts.new((-w / 2, 0, h / 2))]
    f = bm.faces.new(vs)
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_l].uv = uv
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    return _link(o, col)


def _uv_flat_top(name, w, d, loc, rot, mat, col):
    """Upright UV plane facing local +Z upward (rulers, PCB top skin)."""
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((-w / 2, -d / 2, 0)), bm.verts.new((w / 2, -d / 2, 0)),
          bm.verts.new((w / 2, d / 2, 0)), bm.verts.new((-w / 2, d / 2, 0))]
    f = bm.faces.new(vs)
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_l].uv = uv
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    return _link(o, col)


def _uv_disc_front(name, r, loc, rot, mat, col, segs=40):
    """Upright UV circular dial facing local -Y."""
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((r * math.cos(i * math.tau / segs), 0, r * math.sin(i * math.tau / segs))) for i in range(segs)]
    f = bm.faces.new(vs)
    for i, lp in enumerate(f.loops):
        a = i * math.tau / segs
        lp[uv_l].uv = (0.5 + 0.49 * math.cos(a), 0.5 + 0.49 * math.sin(a))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    return _link(o, col)


def _gear(name, teeth, r_out, r_in, r_bore, h, loc, mat, col, rot=(0, 0, 0)):
    bm = bmesh.new(); pts = []; step = math.tau / teeth
    for i in range(teeth):
        a = i * step
        for da, rr in ((0.0, r_in), (step * 0.12, r_out * 0.96), (step * 0.19, r_out),
                       (step * 0.37, r_out), (step * 0.44, r_out * 0.96), (step * 0.56, r_in)):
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
    hm.add_sharp_cad_normals(o, 28.0)
    return _link(o, col)


def _hollow_hex_screws(name, coords_and_rot, r, h, mat_metal, mat_dark, col):
    """True recessed hollow socket-head cap screws (washer + beveled outer rim + real 6-wall recess!)."""
    bm_m = bmesh.new(); bm_d = bmesh.new()
    segs = 20
    for loc, rot in coords_and_rot:
        mx = Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4()
        # Washer
        bmesh.ops.create_cone(bm_m, cap_ends=True, segments=segs, radius1=r * 1.32, radius2=r * 1.32, depth=h * 0.18,
                              matrix=mx @ Matrix.Translation((0, 0, -h * 0.43)))
        # Lower cylindrical head body
        bmesh.ops.create_cone(bm_m, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=h * 0.64,
                              matrix=mx @ Matrix.Translation((0, 0, -h * 0.08)))
        # Upper beveled hollow annular rim (6-sided inner hex cavity walls!)
        ri = r * 0.50; z_lo = h * 0.24; z_hi = h * 0.48
        vo_b = []; vo_t = []; vi_b = []; vi_t = []
        for k in range(6):
            a = k * math.tau / 6
            ca, sa = math.cos(a), math.sin(a)
            vo_b.append(bm_m.verts.new(mx @ Vector((r * ca, r * sa, z_lo))))
            vo_t.append(bm_m.verts.new(mx @ Vector((r * 0.94 * ca, r * 0.94 * sa, z_hi))))
            vi_t.append(bm_m.verts.new(mx @ Vector((ri * ca, ri * sa, z_hi))))
            vi_b.append(bm_m.verts.new(mx @ Vector((ri * ca, ri * sa, z_lo))))
        for k in range(6):
            kn = (k + 1) % 6
            bm_m.faces.new((vo_b[k], vo_b[kn], vo_t[kn], vo_t[k]))
            bm_m.faces.new((vo_t[k], vo_t[kn], vi_t[kn], vi_t[k]))
            bm_d.faces.new((bm_d.verts.new(vi_t[k].co), bm_d.verts.new(vi_b[k].co), bm_d.verts.new(vi_b[kn].co), bm_d.verts.new(vi_t[kn].co)))
        bm_d.faces.new([bm_d.verts.new(v.co) for v in reversed(vi_b)])
    for nm, bm, m in ((name, bm_m, mat_metal), (f"{name}_Cavity", bm_d, mat_dark)):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(nm); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(nm, me); o.data.materials.append(m)
        hm.add_sharp_cad_normals(o, 34.0)
        _link(o, col)


def _hex_wrench_prop(name, loc, zrot, mat, col):
    """Macro L-shaped chrome Allen key resting on the metrology plate / breadboard for real scale."""
    pts = [(0, 0, 0), (0, 0.56, 0), (0.04, 0.62, 0), (0.20, 0.62, 0)]
    bm = bmesh.new(); rings = []
    for i, p in enumerate(pts):
        pv = Vector(p)
        nxt = Vector(pts[min(i + 1, len(pts) - 1)])
        prv = Vector(pts[max(i - 1, 0)])
        tang = (nxt - prv).normalized()
        up = Vector((0, 0, 1))
        u = tang.cross(up).normalized(); v = tang.cross(u).normalized()
        rings.append([bm.verts.new(pv + (u * math.cos(k * math.tau / 6) + v * math.sin(k * math.tau / 6)) * 0.022) for k in range(6)])
    for i in range(len(pts) - 1):
        for k in range(6):
            kn = (k + 1) % 6
            bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][kn], rings[i][kn]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = (0, 0, zrot)
    o.data.materials.append(mat); hm.add_sharp_cad_normals(o, 32.0); _link(o, col)


# ==================== 6 HYPER-PHOTOREAL V4 HEROES ====================

def build_s01c_v4(mats, col):
    rng = random.Random(27)
    _box("Stage", 20.0, 20.0, 0.12, (0, 0, -0.06), mats["breadboard_stage"], col)
    # Macro scale props resting on breadboard foreground: etched brass mm ruler + spare hex key + dowel pins!
    _box("RulerBase", 1.38, 0.17, 0.014, (0.35, -1.68, 0.007), mats["brass_lathe"], col, bevel=0.002, rot=(0, 0, 0.11))
    _uv_flat_top("RulerScale", 1.36, 0.16, (0.35, -1.68, 0.0148), (0, 0, 0.11), mats["brass_ruler_mat"], col)
    _hex_wrench_prop("AllenKey", (-1.18, -1.58, 0.022), 0.72, mats["chrome_mirror"], col)
    for dx, dy in ((1.52, -1.05), (1.52, -0.35)):
        _cyl(f"Dowel_{dy}", 0.036, 0.12, (dx, dy, 0.06), mats["brushed_steel_v4"], col, bevel=0.006, segs=18)

    for sx in (-0.88, 0.88):
        for sy in (-0.88, 0.88):
            _cyl(f"Foot_{sx}_{sy}", 0.17, 0.08, (sx, sy, 0.04), mats["rubber_v4"], col, r_top=0.145, bevel=0.012)
            _ring(f"FtRing_{sx}_{sy}", 0.145, 0.115, 0.025, (sx, sy, 0.085), mats["chrome_mirror"], col, segs=32)

    _box("BasePlate", 2.24, 2.24, 0.14, (0, 0, 0.15), mats["gunmetal_v4"], col, bevel=0.022, segs=3)
    # Visible emerald PCB slab with silkscreen texture + 80+ micro SMD parts/BGA/gold edge fingers!
    _box("PCB", 2.12, 2.12, 0.052, (0, 0, 0.25), mats["rubber_v4"], col, bevel=0.004)
    _uv_flat_top("PCBSkin", 2.10, 2.10, (0, 0, 0.277), (0, 0, 0), mats["pcb_silk_mat"], col)
    for k in range(20):
        p = -0.88 + 1.76 * (k / 19)
        _box(f"PadF{k}", 0.038, 0.028, 0.026, (p, -1.062, 0.25), mats["gold_pad"], col)
        _box(f"PadR{k}", 0.028, 0.038, 0.026, (1.062, p, 0.25), mats["gold_pad"], col)
        if k % 2 == 0:
            _cyl(f"CapF{k}", 0.020, 0.042, (p, -1.01, 0.296), mats["chrome_mirror"], col, segs=12)
            _box(f"ResF{k}", 0.028, 0.018, 0.014, (p + 0.045, -1.02, 0.284), mats["gold_pad"], col)
            _box(f"ChkR{k}", 0.038, 0.048, 0.038, (1.01, p, 0.296), mats["rubber_v4"], col, bevel=0.004)
    _box("BGA_U1", 0.22, 0.14, 0.028, (0.28, -0.96, 0.292), mats["rubber_v4"], col, bevel=0.004)

    _box("Core", 1.74, 1.74, 1.50, (0, 0, 1.03), mats["anodized_navy_v4"], col, bevel=0.06, segs=3)
    # 36 razor-thin copper heatsink fins + 4 transverse brazed tie-bar rods piercing every fin!
    bm = bmesh.new()
    for i in range(36):
        t = -0.80 + 1.60 * (i / 35)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, t, 1.02)) @ Matrix.Diagonal((2.14, 0.016, 1.26, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((t, 0, 1.02)) @ Matrix.Diagonal((0.016, 2.14, 1.26, 1.0)))
    me = bpy.data.meshes.new("CopperFins36"); bm.to_mesh(me); bm.free()
    fins = bpy.data.objects.new("CopperFins36", me); fins.data.materials.append(mats["copper_fin"])
    hm.add_sharp_cad_normals(fins, 30.0); _link(fins, col)
    for tz in (0.64, 1.40):
        for s in (-1.04, 1.04):
            _rod(f"TieX_{s}_{tz}", (-0.86, s, tz), (0.86, s, tz), 0.014, 0.014, mats["brass_lathe"], col, segs=10)
            _rod(f"TieY_{s}_{tz}", (s, -0.86, tz), (s, 0.86, tz), 0.014, 0.014, mats["brass_lathe"], col, segs=10)

    # Slimmer chamfered titanium corner ribs with recessed lightening pockets + laser-etched serial plate!
    for sx in (-0.98, 0.98):
        for sy in (-0.98, 0.98):
            _box(f"Rib_{sx}_{sy}", 0.19, 0.19, 1.68, (sx, sy, 1.02), mats["titanium_v4"], col, bevel=0.028, segs=3)
            _box(f"Pocket_{sx}_{sy}", 0.06, 0.205, 0.86, (sx, sy, 1.02), mats["gunmetal_v4"], col)
    # Riveted laser-etched anodized serial nameplate on front lip (clears twin heatpipes at ±0.44)!
    _box("NameBack", 0.64, 0.02, 0.32, (0.0, -1.09, 1.54), mats["titanium_v4"], col, bevel=0.004)
    _uv_quad_front("NamePlate", 0.60, 0.29, (0.0, -1.102, 1.54), (0, 0, 0), mats["plate_npu_mat"], col)

    # Red anodized kill-switch w/ knurled guard ring + LED status array (PWR/LINK/TEMP)!
    _box("KillBezel", 0.22, 0.08, 0.30, (0.98, -1.08, 1.38), mats["red_anodized"], col, bevel=0.012)
    _ring("KillNut", 0.055, 0.032, 0.03, (0.98, -1.13, 1.40), mats["chrome_mirror"], col, segs=6, rot=(math.pi / 2, 0, 0))
    _cyl("KillToggle", 0.022, 0.12, (0.98, -1.16, 1.42), mats["chrome_mirror"], col, rot=(math.radians(60), 0, 0), segs=14)
    for li, (lz, lm) in enumerate(((1.10, "led_green_v4"), (1.01, "led_cyan_v4"), (0.92, "led_amber_v4"))):
        _ring(f"LEDBez{li}", 0.026, 0.016, 0.02, (0.98, -1.08, lz), mats["chrome_mirror"], col, segs=16, rot=(math.pi / 2, 0, 0))
        _sphere(f"LEDPip{li}", 0.015, (0.98, -1.092, lz), mats[lm], col, segs=12, rings=8)

    # SFP+ transceiver cages w/ wire bail latches + curved fiber jumpers!
    for idx, py in enumerate((-0.24, 0.0, 0.24)):
        _box(f"SFP{idx}", 0.11, 0.14, 0.11, (1.07, py, 0.56), mats["brushed_steel_v4"], col, bevel=0.008)
        _box(f"SFPPort{idx}", 0.02, 0.09, 0.07, (1.12, py, 0.56), mats["rubber_v4"], col)
        _rod(f"Bail{idx}", (1.13, py - 0.045, 0.52), (1.13, py + 0.045, 0.52), 0.006, 0.006, mats["gold_pad"], col, segs=8)
        if idx in (0, 2):
            _tube(f"Fiber{idx}", [(1.13, py, 0.56), (1.22, py, 0.54), (1.29, py, 0.46), (1.32, py, 0.30), (1.29, py, 0.12), (1.22, py, 0.03), (1.10, py, 0.02)], 0.015, mats["led_cyan_v4" if idx == 0 else "safety_yellow"], col, segs=12)

    # Heavy chamfered top deck + curved airfoil-twisted turbine blades + copper stator windings!
    _box("TopDeck", 2.16, 2.16, 0.14, (0, 0, 1.80), mats["gunmetal_v4"], col, bevel=0.032, segs=3)
    _ring("FanShroud", 0.74, 0.58, 0.12, (0, 0, 1.89), mats["titanium_v4"], col, segs=64, bevel=0.014)
    _ring("FanLouver", 0.46, 0.43, 0.026, (0, 0, 1.915), mats["chrome_mirror"], col, segs=48)
    _ring("LED_Diff", 0.59, 0.55, 0.036, (0, 0, 1.92), mats["led_amber_v4"], col, segs=56)
    _cyl("FanHub", 0.20, 0.11, (0, 0, 1.88), mats["brushed_steel_v4"], col, bevel=0.012)
    _ring("StatorCu", 0.26, 0.21, 0.045, (0, 0, 1.84), mats["copper_wound"], col, segs=32)
    for b in range(11):
        a = b * math.tau / 11
        bm_bl = bmesh.new()
        for si in range(5):
            r = 0.18 + 0.37 * (si / 4)
            chord = 0.075 + 0.032 * math.sin(si * 0.7)
            pitch = 0.58 - 0.18 * (si / 4)
            ang_c = a + 0.12 * si
            p = Vector((r * math.cos(ang_c), r * math.sin(ang_c), 1.87))
            tv = Vector((-math.sin(ang_c), math.cos(ang_c), math.sin(pitch))) * (chord * 0.5)
            bm_bl.verts.new(p - tv); bm_bl.verts.new(p + tv)
        bm_bl.verts.ensure_lookup_table()
        for si in range(4):
            i0 = si * 2
            bm_bl.faces.new((bm_bl.verts[i0], bm_bl.verts[i0 + 1], bm_bl.verts[i0 + 3], bm_bl.verts[i0 + 2]))
        bmesh.ops.solidify(bm_bl, geom=bm_bl.faces[:], thickness=0.012)
        me = bpy.data.meshes.new(f"Airfoil{b}"); bm_bl.to_mesh(me); bm_bl.free()
        ob = bpy.data.objects.new(f"Airfoil{b}", me); ob.data.materials.append(mats["rubber_v4"])
        for p in me.polygons: p.use_smooth = True
        _link(ob, col)

    for sx in (-0.44, 0.44):
        _tube(f"Pipe{sx}", [(sx, -0.92, 0.36), (sx, -1.26, 0.54), (sx, -1.26, 1.70), (sx, -0.82, 1.88)], 0.068, mats["copper_wound"], col, segs=24)
        for cz in (0.76, 1.14, 1.52):
            _ring(f"Cl_{sx}_{cz}", 0.100, 0.066, 0.062, (sx, -1.26, cz), mats["brass_lathe"], col, segs=28, bevel=0.006)
    bolts = [((0.88 * math.cos(k * math.tau / 16), 0.88 * math.sin(k * math.tau / 16), 1.895), (0, 0, 0)) for k in range(16)]
    _hollow_hex_screws("TopScrews", bolts, 0.048, 0.048, mats["chrome_mirror"], mats["rubber_v4"], col)
    return ((3.75, -4.35, 2.75), (0.04, -0.25, 0.88), 46.0), "dark_studio", 5.6, 0.0


def build_w07b_v4(mats, col):
    span = 8.8; dz = 2.32
    _box("Plaza", 180, 180, 0.2, (0, 0, -0.1), mats["plaza_wet_stone"], col, sharp=False)
    # Distant hazy city skyline blocks for realistic atmospheric depth & glass reflections!
    rng = random.Random(707)
    for k in range(18):
        ang = rng.uniform(0.35, 2.75)
        dist = rng.uniform(58, 86)
        h = rng.uniform(6.0, 22.0); w = rng.uniform(3.2, 6.2)
        _box(f"SkyT_{k}", w, w * rng.uniform(0.7, 1.2), h, (dist * math.cos(ang), dist * math.sin(ang), h / 2), mats["distant_city"], col, sharp=False)

    # Human-scale anodized benches + planters + bollard lights on wet stone plaza
    for bx in (-1.65, 1.65):
        _box(f"Bench_{bx}", 1.15, 0.36, 0.06, (bx, -1.85, 0.34), mats["oak_bark_v4"], col, bevel=0.008)
        for sx in (-0.42, 0.42):
            _box(f"BLeg_{bx}_{sx}", 0.06, 0.32, 0.32, (bx + sx, -1.85, 0.16), mats["gunmetal_v4"], col)
        _cyl(f"PlBoll_{bx}", 0.045, 0.56, (bx * 1.65, -2.05, 0.28), mats["gunmetal_v4"], col, segs=12)
        _cyl(f"PlBollL_{bx}", 0.042, 0.06, (bx * 1.65, -2.05, 0.55), mats["led_amber_v4"], col, segs=12)

    bolts = []
    for i, px in enumerate((-3.2, 0.0, 3.2)):
        _box(f"Ft{i}", 1.32, 1.84, 0.28, (px, 0, 0.14), mats["concrete_poured_v4"], col, bevel=0.032)
        _box(f"StPl{i}", 0.96, 1.36, 0.07, (px, 0, 0.305), mats["gunmetal_v4"], col, bevel=0.01)
        for bx in (-0.38, 0.0, 0.38):
            for by in (-0.54, 0.54):
                bolts.append(((px + bx, by, 0.36), (0, 0, 0)))
        for sy in (-0.36, 0.36):
            _cyl(f"Pier_{i}_{sy}", 0.21, dz - 0.32, (px, sy, 0.31 + (dz - 0.32) / 2), mats["concrete_poured_v4"], col, r_top=0.16, segs=12, bevel=0.018)
            for rz in (0.72, 1.24, 1.76):
                _ring(f"Tie_{i}_{sy}_{rz}", 0.205, 0.162, 0.032, (px, sy, rz), mats["inconel_heat_v4"], col, segs=24)
        _box(f"Cap{i}", 0.52, 1.40, 0.24, (px, 0, dz - 0.19), mats["titanium_v4"], col, bevel=0.024)
    _hollow_hex_screws("PierBolts", bolts, 0.036, 0.05, mats["chrome_mirror"], mats["rubber_v4"], col)

    _box("Deck", span, 1.32, 0.16, (0, 0, dz), mats["asphalt_wet"], col, bevel=0.018)
    for k in range(12):
        _box(f"Dash{k}", 0.42, 0.052, 0.012, (-3.85 + k * 0.70, 0, dz + 0.086), mats["safety_yellow"], col)
    # Expansion finger joints + copper induction levitation strips
    for ex in (-2.9, 2.9):
        _box(f"ExpJ{ex}", 0.08, 1.24, 0.015, (ex, 0, dz + 0.085), mats["brushed_steel_v4"], col)
    for sy in (-0.34, 0.34):
        _box(f"MagRail{sy}", span * 0.96, 0.075, 0.016, (0, sy, dz + 0.084), mats["copper_wound"], col)

    for sy in (-0.66, 0.66):
        _box(f"Curb{sy}", span, 0.09, 0.19, (0, sy, dz + 0.08), mats["titanium_v4"], col, bevel=0.012)
        _box(f"LEDRail{sy}", span, 0.032, 0.038, (0, sy, dz + 0.22), mats["led_amber_v4"], col)
        for k in range(10):
            gx = -3.9 + k * (7.8 / 9.0)
            _cyl(f"Post_{sy}_{k}", 0.020, 0.46, (gx, sy, dz + 0.36), mats["chrome_mirror"], col, segs=12)
            _box(f"Spider_{sy}_{k}", 0.06, 0.04, 0.05, (gx, sy, dz + 0.48), mats["gunmetal_v4"], col)
            if k < 9:
                _box(f"GlassP_{sy}_{k}", 0.78, 0.022, 0.34, (gx + 0.43, sy, dz + 0.38), mats["glass_clear_v4"], col, sharp=False)
                _box(f"Gasket_{sy}_{k}", 0.80, 0.032, 0.020, (gx + 0.43, sy, dz + 0.555), mats["rubber_v4"], col)

    nb = 12; xs = [-span * 0.47 + span * 0.94 * i / nb for i in range(nb + 1)]
    rivets = bm_r = bmesh.new()
    for sy in (-0.56, 0.56):
        _rod(f"Ch{sy}", (xs[0], sy, dz - 0.46), (xs[-1], sy, dz - 0.46), 0.044, 0.044, mats["gunmetal_v4"], col, segs=12)
        for i in range(nb):
            mx = 0.5 * (xs[i] + xs[i + 1])
            _rod(f"D1_{sy}_{i}", (xs[i], sy, dz - 0.06), (mx, sy, dz - 0.46), 0.028, 0.028, mats["brushed_steel_v4"], col, segs=8)
            _rod(f"D2_{sy}_{i}", (mx, sy, dz - 0.46), (xs[i + 1], sy, dz - 0.06), 0.028, 0.028, mats["brushed_steel_v4"], col, segs=8)
            _box(f"Gus_{sy}_{i}", 0.16, 0.028, 0.14, (mx, sy * 1.035, dz - 0.43), mats["inconel_heat_v4"], col, bevel=0.005)
            for rx in (-0.05, 0.0, 0.05):
                for rz in (-0.04, 0.04):
                    bmesh.ops.create_icosphere(bm_r, subdivisions=1, radius=0.011, matrix=Matrix.Translation((mx + rx, sy * 1.06, dz - 0.43 + rz)))
    me = bpy.data.meshes.new("TrussRivets"); bm_r.to_mesh(me); bm_r.free()
    ro = bpy.data.objects.new("TrussRivets", me); ro.data.materials.append(mats["chrome_mirror"]); _link(ro, col)

    for i in range(7):
        rx = -3.6 + i * (7.2 / 6.0)
        _ring(f"MagO{i}", 1.16, 1.00, 0.15, (rx, 0, dz + 0.72), mats["gunmetal_v4"], col, segs=64, rot=(0, math.pi / 2, 0), bevel=0.016)
        _ring(f"MagT{i}", 1.01, 0.94, 0.17, (rx, 0, dz + 0.72), mats["titanium_v4"], col, segs=64, rot=(0, math.pi / 2, 0))
        _ring(f"MagG{i}", 0.94, 0.90, 0.06, (rx, 0, dz + 0.72), mats["led_amber_v4"], col, segs=64, rot=(0, math.pi / 2, 0))
    for sy in (-0.70, 0.70):
        pts = [(x, sy, dz + 0.78 + 1.62 * math.cos(x / 3.1)) for x in [-4.2 + 8.4 * i / 36 for i in range(37)]]
        _tube(f"Arch{sy}", pts, 0.084, mats["brushed_steel_v4"], col, segs=16)
        for j in range(2, 35, 2):
            p = pts[j]
            _rod(f"Su_{sy}_{j}", p, (p[0], sy, dz + 0.12), 0.018, 0.018, mats["chrome_mirror"], col, segs=8)
            _cyl(f"TurnB_{sy}_{j}", 0.032, 0.14, (p[0], sy, dz + 0.44), mats["brass_lathe"], col, segs=6)
    return ((8.8, -9.8, 4.30), (0, 0, 1.90), 36.0), "golden_ext", 7.1, -0.35


def build_w11a_v4(mats, col):
    rng = random.Random(2028)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=44, y_segments=44, size=24.0)
    for v in bm.verts:
        d = math.hypot(v.co.x, v.co.y)
        v.co.z = 0.36 * math.exp(-d * d * 0.36) + 0.06 * math.sin(v.co.x * 1.45) * math.cos(v.co.y * 1.18) + 0.02 * math.sin(v.co.x * 4.2 + v.co.y * 3.1)
    me = bpy.data.meshes.new("ForestFloor"); bm.to_mesh(me); bm.free()
    gnd = bpy.data.objects.new("ForestFloor", me)
    for p in me.polygons: p.use_smooth = True
    gnd.data.materials.append(mats["forest_soil"]); _link(gnd, col)

    # Low ground-hugging moss patches + lichen boulders
    for k in range(22):
        a = k * math.tau / 22 + rng.uniform(-0.2, 0.2); rr = rng.uniform(0.36, 1.25)
        mx, my = rr * math.cos(a), rr * math.sin(a)
        mz = 0.34 * math.exp(-rr * rr * 0.36) + 0.01
        ms = _sphere(f"Moss{k}", rng.uniform(0.20, 0.38), (mx, my, mz), mats["moss_v4"], col, segs=12, rings=8)
        ms.scale = (rng.uniform(1.1, 1.6), rng.uniform(0.9, 1.3), rng.uniform(0.10, 0.16))
    rock_pts = []
    for k in range(14):
        a = k * math.tau / 14 + rng.uniform(-0.18, 0.18); rr = rng.uniform(0.95, 3.1)
        rx, ry = rr * math.cos(a), rr * math.sin(a)
        rock_pts.append((rx, ry))
        rk = _sphere(f"Rock{k}", rng.uniform(0.11, 0.29), (rx, ry, 0.05), mats["boulder_v4"], col, segs=12, rings=8)
        rk.scale = (rng.uniform(1.1, 1.55), rng.uniform(0.75, 1.15), rng.uniform(0.32, 0.56))
        rk.rotation_euler = (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, math.tau))

    # Gnarled deeply-fissured oak buttress roots + trunk + subtle dark bark knots!
    for k in range(8):
        a = k * math.tau / 8 + rng.uniform(-0.2, 0.2)
        _tube(f"Rt{k}", [(0, 0, 0.78), (0.38 * math.cos(a), 0.38 * math.sin(a), 0.30), (0.98 * math.cos(a), 0.98 * math.sin(a), 0.01)],
              0.14, mats["oak_bark_v4"], col, segs=16, bark_ridge=0.18)
    _tube("Trunk", [(0, 0, -0.05), (0.04, -0.03, 0.62), (0.11, 0.04, 1.32), (0.06, 0.08, 2.02)], 0.31, mats["oak_bark_v4"], col, segs=30, bark_ridge=0.22)
    for fi in range(4):
        fa = -1.6 + fi * 0.48; fz = 0.70 + fi * 0.22
        sh = _sphere(f"Burl{fi}", rng.uniform(0.055, 0.085), (0.28 * math.cos(fa), 0.28 * math.sin(fa), fz), mats["oak_bark_v4"], col, segs=10, rings=6)
        sh.scale = (0.9, 0.9, 0.65)

    # True 7-lobe curved white-oak leaf blades (~16,000 leaves across 4 chlorophyll tones!)
    bms = {k: bmesh.new() for k in ("leaf_deep", "leaf_mid", "leaf_sun", "leaf_olive", "leaf_dry", "grass_blade", "fern_frond")}

    def add_lobed_oak_leaves(center: Vector, cnt: int, spread: float):
        for _ in range(cnt):
            pos = center + Vector((rng.gauss(0, spread), rng.gauss(0, spread), rng.gauss(0, spread * 0.58)))
            rot = Euler((rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3), rng.uniform(0, math.tau))).to_matrix().to_4x4()
            w = rng.uniform(0.042, 0.072); L = rng.uniform(0.085, 0.145)
            if pos.z > 3.25 + rng.uniform(-0.25, 0.25):
                key = "leaf_sun" if rng.random() > 0.35 else "leaf_olive"
            else:
                key = "leaf_mid" if rng.random() > 0.42 else "leaf_deep"
            bm_l = bms[key]
            # 7-vertex multi-lobed cupped silhouette (authentic oak silhouette!)
            pts = [
                Vector((0, 0, 0)),
                Vector((-w * 0.72, L * 0.24, 0.014)), Vector((-w * 1.05, L * 0.50, 0.022)), Vector((-w * 0.58, L * 0.78, 0.010)),
                Vector((0, L, -0.020)),
                Vector((w * 0.58, L * 0.78, 0.010)), Vector((w * 1.05, L * 0.50, 0.022)), Vector((w * 0.72, L * 0.24, 0.014)),
                Vector((0, L * 0.48, -0.010)),
            ]
            vs = [bm_l.verts.new(pos + (rot @ p)) for p in pts]
            for i in range(8):
                bm_l.faces.new((vs[8], vs[i], vs[(i + 1) % 8]))

    # Rich 9-limb x 4-bough x 3-twig recursive oak skeleton
    for i in range(9):
        az = i * math.tau / 9 + rng.uniform(-0.18, 0.18)
        el = rng.uniform(0.36, 0.88)
        p0 = Vector((0.05, 0.06, rng.uniform(1.62, 2.02)))
        p1 = p0 + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * rng.uniform(0.95, 1.42)
        _rod(f"Lm{i}", p0, p1, 0.135, 0.072, mats["oak_bark_v4"], col, segs=12, displace=0.14)
        for j in range(4):
            az2 = az + (j - 1.5) * 0.54 + rng.uniform(-0.18, 0.18)
            el2 = el + rng.uniform(-0.22, 0.34)
            p2 = p1 + Vector((math.cos(az2) * math.cos(el2), math.sin(az2) * math.cos(el2), math.sin(el2))) * rng.uniform(0.60, 1.02)
            _rod(f"Br_{i}_{j}", p1, p2, 0.062, 0.030, mats["oak_bark_v4"], col, segs=8, displace=0.08)
            for t in range(3):
                az3 = az2 + (t - 1) * 0.52 + rng.uniform(-0.22, 0.22)
                el3 = el2 + rng.uniform(0.02, 0.42)
                p3 = p2 + Vector((math.cos(az3) * math.cos(el3), math.sin(az3) * math.cos(el3), math.sin(el3))) * rng.uniform(0.35, 0.65)
                _rod(f"Tw_{i}_{j}_{t}", p2, p3, 0.024, 0.011, mats["oak_bark_v4"], col, segs=6)
                add_lobed_oak_leaves(p3, 132, 0.34)
    p_top = Vector((0.02, 0.04, 3.48))
    _rod("Leader", Vector((0.05, 0.08, 2.02)), p_top, 0.15, 0.045, mats["oak_bark_v4"], col, segs=10, displace=0.12)
    add_lobed_oak_leaves(p_top + Vector((0, 0, 0.28)), 1400, 0.68)

    # 2,000+ dense natural clustered curved grass blades + wild fern fronds + 420 fallen curled leaves!
    for ci in range(42):
        cx, cy = (rock_pts[ci % len(rock_pts)][0] + rng.uniform(-0.4, 0.4), rock_pts[ci % len(rock_pts)][1] + rng.uniform(-0.4, 0.4)) if ci < 20 else (rng.uniform(-3.6, 3.6), rng.uniform(-3.6, 3.6))
        for _ in range(52):
            gx = cx + rng.gauss(0, 0.32); gy = cy + rng.gauss(0, 0.32)
            rr = math.hypot(gx, gy)
            if rr < 0.36: continue
            gz = 0.32 * math.exp(-rr * rr * 0.36) + 0.05 * math.sin(gx * 1.45) * math.cos(gy * 1.18)
            gh = rng.uniform(0.14, 0.38); lean = rng.uniform(-0.12, 0.12)
            rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z")
            bm_g = bms["grass_blade"]
            v0 = bm_g.verts.new((gx, gy, gz)); v1 = bm_g.verts.new(Vector((gx, gy, gz)) + rot @ Vector((0.026, 0, 0)))
            vm = bm_g.verts.new(Vector((gx, gy, gz)) + rot @ Vector((0.013, lean * 0.4, gh * 0.55)))
            v2 = bm_g.verts.new(Vector((gx, gy, gz)) + rot @ Vector((0.013, lean, gh)))
            bm_g.faces.new((v0, v1, vm)); bm_g.faces.new((v1, v2, vm))
    # Wild fern rosettes beside boulders
    for fx, fy in rock_pts[:8]:
        fz = 0.32 * math.exp(-(fx * fx + fy * fy) * 0.36) + 0.06
        for fi in range(7):
            fa = fi * math.tau / 7 + rng.uniform(-0.2, 0.2)
            fl = rng.uniform(0.32, 0.55)
            bm_f = bms["fern_frond"]
            for seg in range(5):
                t0 = seg / 5; t1 = (seg + 1) / 5
                r0 = t0 * fl; r1 = t1 * fl; w = 0.065 * math.sin(t0 * math.pi + 0.2)
                z0 = fz + 0.28 * math.sin(t0 * 2.2); z1 = fz + 0.28 * math.sin(t1 * 2.2)
                p0 = Vector((fx + r0 * math.cos(fa), fy + r0 * math.sin(fa), z0))
                p1 = Vector((fx + r1 * math.cos(fa), fy + r1 * math.sin(fa), z1))
                side = Vector((-math.sin(fa), math.cos(fa), 0)) * w
                bm_f.faces.new((bm_f.verts.new(p0 - side), bm_f.verts.new(p0 + side), bm_f.verts.new(p1 + side * 0.6), bm_f.verts.new(p1 - side * 0.6)))
    # Fallen dry oak leaves + deadwood twigs
    for _ in range(420):
        a = rng.uniform(0, math.tau); rr = rng.uniform(0.42, 3.8)
        lx, ly = rr * math.cos(a), rr * math.sin(a)
        lz = 0.35 * math.exp(-rr * rr * 0.36) + 0.045 * math.sin(lx * 1.45) * math.cos(ly * 1.18) + 0.025
        rot = Euler((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0, math.tau))).to_matrix().to_4x4()
        bm_d = bms["leaf_dry"]
        vs = [bm_d.verts.new(Vector((lx, ly, lz)) + (rot @ p)) for p in (Vector((0, 0, 0.01)), Vector((-0.055, 0.06, 0.025)), Vector((0, 0.13, 0.0)), Vector((0.055, 0.06, 0.025)))]
        bm_d.faces.new(vs)
    for ti in range(12):
        ta = rng.uniform(0, math.tau); tr = rng.uniform(0.9, 2.8)
        tx, ty = tr * math.cos(ta), tr * math.sin(ta)
        _rod(f"DeadTw{ti}", (tx, ty, 0.03), (tx + rng.uniform(-0.5, 0.5), ty + rng.uniform(-0.5, 0.5), 0.05), 0.022, 0.012, mats["oak_bark_v4"], col, segs=6)

    for nm, bmo in bms.items():
        me = bpy.data.meshes.new(f"Org_{nm}"); bmo.to_mesh(me); bmo.free()
        for p in me.polygons: p.use_smooth = True
        o = bpy.data.objects.new(f"Org_{nm}", me); o.data.materials.append(mats[nm]); _link(o, col)
    return ((7.8, -8.4, 3.05), (0, 0, 2.45), 38.0), "golden_ext", 6.3, -0.45


def build_w21a_v4(mats, col):
    rng = random.Random(914)
    _box("Plaza", 180, 180, 0.16, (0, 0, -0.08), mats["plaza_wet_stone"], col, sharp=False)
    # Distant grounded urban horizon blocks (no floating slabs!)
    for k in range(14):
        ang = rng.uniform(0.35, 2.75); dist = rng.uniform(42, 68)
        h = rng.uniform(7.0, 22.0); w = rng.uniform(3.2, 6.2)
        _box(f"CityB_{k}", w, w * rng.uniform(0.7, 1.3), h, (dist * math.cos(ang), dist * math.sin(ang), h / 2), mats["distant_city"], col, sharp=False)

    # Planters with mini forked multi-branch courtyard trees + organic leaf clusters + bollards!
    bm_cl = bmesh.new()
    for s in (-1.75, 1.75):
        _box(f"Planter{s}", 1.05, 2.3, 0.24, (s, -1.95, 0.12), mats["concrete_poured_v4"], col, bevel=0.02)
        _box(f"PlSoil{s}", 0.90, 2.12, 0.06, (s, -1.95, 0.24), mats["forest_soil"], col)
        for ty in (-1.35, -2.55):
            _rod(f"CT_{s}_{ty}", (s, ty, 0.24), (s + 0.03, ty, 0.62), 0.036, 0.020, mats["oak_bark_v4"], col, segs=8)
            for bi in range(4):
                ba = bi * math.tau / 4 + rng.uniform(-0.3, 0.3)
                tip = Vector((s + 0.03 + 0.19 * math.cos(ba), ty + 0.19 * math.sin(ba), 0.84 + rng.uniform(-0.05, 0.08)))
                _rod(f"CB_{s}_{ty}_{bi}", (s + 0.03, ty, 0.56), tip, 0.016, 0.008, mats["oak_bark_v4"], col, segs=6)
                for _ in range(44):
                    lp = tip + Vector((rng.gauss(0, 0.11), rng.gauss(0, 0.11), rng.gauss(0, 0.08)))
                    rt = Euler((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0, 6.28))).to_matrix().to_4x4()
                    vs = [bm_cl.verts.new(lp + rt @ p) for p in (Vector((-0.035, 0, 0)), Vector((0, 0.048, 0.01)), Vector((0.035, 0, 0)), Vector((0, -0.02, -0.008)))]
                    bm_cl.faces.new(vs)
        for by in (-1.1, -2.5):
            _cyl(f"Boll_{s}_{by}", 0.045, 0.44, (s * 0.68, by, 0.22), mats["gunmetal_v4"], col, segs=12)
            _cyl(f"BollL_{s}_{by}", 0.042, 0.055, (s * 0.68, by, 0.42), mats["led_amber_v4"], col, segs=12)
    me_cl = bpy.data.meshes.new("CourtyardLeaves"); bm_cl.to_mesh(me_cl); bm_cl.free()
    for p in me_cl.polygons: p.use_smooth = True
    ob_cl = bpy.data.objects.new("CourtyardLeaves", me_cl); ob_cl.data.materials.append(mats["leaf_mid"]); _link(ob_cl, col)

    # Grand colonnade podium + tensioned cable glass canopy + revolving vestibule
    _box("LobbyWarm", 2.02, 2.02, 0.72, (0, 0, 0.36), mats["office_warm_v4"], col)
    _cyl("Revolve", 0.36, 0.48, (0, -1.04, 0.24), mats["glass_clear_v4"], col, segs=24, sharp=False)
    _box("Canopy", 1.24, 0.64, 0.042, (0, -1.32, 0.56), mats["glass_arch_v4"], col)
    for sx in (-0.52, 0.52):
        _rod(f"CanTie{sx}", (sx, -1.06, 0.82), (sx, -1.58, 0.58), 0.014, 0.014, mats["chrome_mirror"], col, segs=8)
    _box("PodiumCap", 2.46, 2.46, 0.14, (0, 0, 0.76), mats["titanium_v4"], col, bevel=0.016)
    for k in range(7):
        t = -1.08 + 2.16 * (k / 6)
        for s in (-1.08, 1.08):
            _box(f"ColX_{k}_{s}", 0.085, 0.085, 0.72, (t, s, 0.36), mats["gunmetal_v4"], col)
            _box(f"ColY_{k}_{s}", 0.085, 0.085, 0.72, (s, t, 0.36), mats["gunmetal_v4"], col)

    tiers = [(1.94, 0.83, 2.40, 12), (1.46, 3.23, 1.98, 9), (0.98, 5.21, 1.50, 6)]
    mull_bm = bmesh.new(); w_bm = bmesh.new(); d_bm = bmesh.new(); c_bm = bmesh.new()
    for ti, (w, z0, th, floors) in enumerate(tiers):
        _box(f"Core{ti}", w - 0.18, w - 0.18, th, (0, 0, z0 + th / 2), mats["concrete_poured_v4"], col)
        fh = th / floors
        for fl in range(floors):
            fz = z0 + (fl + 0.5) * fh
            is_skylobby = (fl == floors // 2 and ti == 0)
            for side in range(4):
                for seg in range(5):
                    u = -w * 0.38 + w * 0.76 * (seg / 4)
                    if is_skylobby or rng.random() > 0.36:
                        target = w_bm if (is_skylobby or rng.random() > 0.54) else (d_bm if rng.random() > 0.45 else c_bm)
                        bh = fh * (0.64 if is_skylobby else rng.uniform(0.24, 0.52))
                        off = w * 0.5 - 0.075
                        if side == 0: m = Matrix.Translation((u, -off, fz)) @ Matrix.Diagonal((w * 0.15, 0.02, bh, 1.0))
                        elif side == 1: m = Matrix.Translation((u, off, fz)) @ Matrix.Diagonal((w * 0.15, 0.02, bh, 1.0))
                        elif side == 2: m = Matrix.Translation((-off, u, fz)) @ Matrix.Diagonal((0.02, w * 0.15, bh, 1.0))
                        else: m = Matrix.Translation((off, u, fz)) @ Matrix.Diagonal((0.02, w * 0.15, bh, 1.0))
                        bmesh.ops.create_cube(target, size=1.0, matrix=m)
            bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((0, 0, z0 + fl * fh)) @ Matrix.Diagonal((w + 0.056, w + 0.056, 0.036, 1.0)))
        _box(f"Glass{ti}", w, w, th, (0, 0, z0 + th / 2), mats["glass_arch_v4"], col, sharp=False)
        n_m = 11 - ti * 2
        for k in range(n_m):
            t = -w / 2 + w * (k / (n_m - 1))
            for s in (-w / 2 - 0.028, w / 2 + 0.028):
                # Deeper brise-soleil architectural fins!
                bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((t, s, z0 + th / 2)) @ Matrix.Diagonal((0.022, 0.068, th, 1.0)))
                bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((s, t, z0 + th / 2)) @ Matrix.Diagonal((0.068, 0.022, th, 1.0)))
        bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((0, 0, z0 + th + 0.035)) @ Matrix.Diagonal((w + 0.10, w + 0.10, 0.08, 1.0)))

    for nm, bmo, mt in (("Mullions", mull_bm, mats["titanium_v4"]), ("OffWarm", w_bm, mats["office_warm_v4"]), ("OffDim", d_bm, mats["office_amber_dim"]), ("OffCool", c_bm, mats["office_cool_v4"])):
        me = bpy.data.meshes.new(nm); bmo.to_mesh(me); bmo.free()
        o = bpy.data.objects.new(nm, me); o.data.materials.append(mt)
        if nm == "Mullions": hm.add_sharp_cad_normals(o, 32.0)
        _link(o, col)
    # Diagrid crown louvers + cooling towers + lattice BMU cranes w/ counterweights + spire
    for sz in (6.78, 6.92, 7.06):
        _ring(f"CrownL{sz}", 0.56, 0.50, 0.04, (0, 0, sz), mats["brushed_steel_v4"], col, segs=4, rot=(0, 0, math.pi / 4))
    _box("Pent", 0.72, 0.72, 0.36, (0, 0, 6.92), mats["gunmetal_v4"], col, bevel=0.015)
    for cx in (-0.19, 0.19):
        _cyl(f"CoolT{cx}", 0.145, 0.14, (cx, 0.19, 7.16), mats["brushed_steel_v4"], col, segs=24)
        _cyl(f"CoolB{cx}", 0.11, 0.02, (cx, 0.19, 7.235), mats["rubber_v4"], col, segs=18)
    for sx in (-0.34, 0.34):
        _box(f"BMUCw_{sx}", 0.14, 0.16, 0.10, (sx, -0.10, 7.16), mats["gunmetal_v4"], col, bevel=0.008)
        _rod(f"BMU_{sx}", (sx, -0.14, 7.16), (sx * 1.55, -0.56, 7.50), 0.020, 0.012, mats["safety_yellow"], col, segs=8)
        _rod(f"BMUCab_{sx}", (sx * 1.55, -0.56, 7.50), (sx * 1.55, -0.56, 6.20), 0.006, 0.006, mats["chrome_mirror"], col, segs=6)
    _cyl("Spire", 0.056, 2.15, (0, 0, 8.16), mats["brushed_steel_v4"], col, r_top=0.014, segs=18)
    for rz in (7.45, 8.10, 8.75):
        _ring(f"SpR{rz}", 0.058, 0.032, 0.025, (0, 0, rz), mats["led_red_v4"], col, segs=16)
    _sphere("Beacon", 0.056, (0, 0, 9.26), mats["led_red_v4"], col, segs=14, rings=10)
    return ((8.8, -10.2, 5.10), (0, 0, 4.35), 31.0), "golden_ext", 7.1, -0.30


def build_x02c_v4(mats, col):
    _cyl("Floor", 26.0, 0.08, (0, 0, -0.04), mats["cleanroom_floor_tile"], col, segs=64, sharp=False)
    # Crisp PIL yellow-black chevron hazard perimeter ring!
    _ring("HazardChevron", 3.68, 3.36, 0.020, (0, 0, 0.010), mats["hazard_chevron_mat"], col, segs=96, sharp=False)
    # Perimeter stainless stanchions w/ DUAL tensioned steel cables + angled safety placard!
    for k in range(16):
        a = k * math.tau / 16
        px, py = 3.52 * math.cos(a), 3.52 * math.sin(a)
        _cyl(f"St_{k}", 0.026, 0.68, (px, py, 0.34), mats["brushed_steel_v4"], col, segs=12, bevel=0.004)
        _cyl(f"StBase_{k}", 0.068, 0.025, (px, py, 0.012), mats["gunmetal_v4"], col, segs=16)
    _ring("RailTop", 3.52, 3.48, 0.034, (0, 0, 0.66), mats["chrome_mirror"], col, segs=72)
    _ring("RailMid", 3.52, 3.495, 0.018, (0, 0, 0.36), mats["chrome_mirror"], col, segs=72)

    # Angled CAUTION: 14T SUPERCONDUCTING FIELD placard facing camera!
    _cyl("SignPost", 0.028, 0.88, (2.25, -2.75, 0.44), mats["gunmetal_v4"], col, segs=12)
    s_rot = (math.radians(-22.0), 0, math.radians(42.0))
    s_fwd = Vector((math.sin(math.radians(42.0)) * math.cos(math.radians(22.0)),
                    -math.cos(math.radians(42.0)) * math.cos(math.radians(22.0)),
                    math.sin(math.radians(22.0))))
    _box("SignBack", 0.78, 0.03, 0.49, (2.25, -2.75, 0.90), mats["gunmetal_v4"], col, rot=s_rot, bevel=0.008)
    _uv_quad_front("SignFace", 0.74, 0.46, (2.25 + s_fwd.x * 0.018, -2.75 + s_fwd.y * 0.018, 0.90 + s_fwd.z * 0.018), s_rot, mats["placard_mag_mat"], col)

    _cyl("BasePlinth", 3.00, 0.22, (0, 0, 0.11), mats["gunmetal_v4"], col, segs=64, bevel=0.028)
    bolts = []
    for i in range(8):
        a = i * math.tau / 8; px, py = 2.08 * math.cos(a), 2.08 * math.sin(a)
        _box(f"Leg{i}", 0.38, 0.30, 1.18, (px, py, 0.72), mats["inconel_heat_v4"], col, bevel=0.024, rot=(0, 0, a))
        # Gusset web flange + leveling jack pad!
        _cyl(f"Jack{i}", 0.14, 0.08, (px, py, 0.25), mats["brass_lathe"], col, segs=16)
        for dx in (-0.18, 0.18):
            bolts.append(((px + dx * math.cos(a + math.pi / 2), py + dx * math.sin(a + math.pi / 2), 0.24), (0, 0, 0)))
    _hollow_hex_screws("BaseBolts", bolts, 0.038, 0.05, mats["chrome_mirror"], mats["rubber_v4"], col)

    # Dual-shell turbulent plasma + magnetic ribbon!
    p_pts = [((1.62 + 0.18 * math.cos(5 * (i * math.tau / 160))) * math.cos(i * math.tau / 160),
              (1.62 + 0.18 * math.cos(5 * (i * math.tau / 160))) * math.sin(i * math.tau / 160),
              1.58 + 0.26 * math.sin(5 * (i * math.tau / 160))) for i in range(160)]
    _tube("PlasmaInner", p_pts, 0.185, mats["plasma_core_v4"], col, segs=22, closed=True)
    _tube("PlasmaOuter", p_pts, 0.31, mats["plasma_halo_v4"], col, segs=22, closed=True)

    # 2 corrugated helical copper coil ribbons + bolted heat-blued Inconel C-clamps + porcelain HV insulators!
    for h_idx in range(2):
        phase = h_idx * math.pi; h_pts = []
        for i in range(180):
            u = i * math.tau / 180; th = 5 * u + phase
            rr = 1.62 + 0.18 * math.cos(5 * u) + 0.56 * math.cos(th)
            zz = 1.58 + 0.26 * math.sin(5 * u) + 0.56 * math.sin(th)
            h_pts.append((rr * math.cos(u), rr * math.sin(u), zz))
        _tube(f"HelixCu{h_idx}", h_pts, 0.125, mats["copper_wound"], col, segs=20, closed=True)
        for k in range(0, 180, 9):
            p = Vector(h_pts[k]); nxt = Vector(h_pts[(k + 1) % 180])
            rot = (nxt - p).normalized().to_track_quat("Z", "Y").to_euler()
            _ring(f"Collar_{h_idx}_{k}", 0.172, 0.122, 0.09, p, mats["inconel_heat_v4"], col, segs=28, rot=rot, bevel=0.008)
            _ring(f"Insul_{h_idx}_{k}", 0.135, 0.120, 0.12, p, mats["porcelain_insul"], col, segs=20, rot=rot)

    # 10 diagnostic vacuum ports: 6-fold bellows + CF 8-bolt flanges + copper knife gasket + quartz windows + cryo valve wheels!
    fb = []
    for i in range(10):
        a = i * math.tau / 10 + 0.15
        for bi in range(6):
            rad_p = 2.40 + bi * 0.068
            _ring(f"Bellow_{i}_{bi}", 0.225 if bi % 2 == 0 else 0.172, 0.14, 0.042,
                  (rad_p * math.cos(a), rad_p * math.sin(a), 1.58), mats["brushed_steel_v4"], col, segs=28, rot=(0, math.pi / 2, a))
        # Copper ConFlat knife-edge seal gasket!
        _ring(f"CuGask{i}", 0.275, 0.15, 0.015, (2.86 * math.cos(a), 2.86 * math.sin(a), 1.58), mats["copper_fin"], col, segs=32, rot=(0, math.pi / 2, a))
        _ring(f"Flng{i}", 0.278, 0.142, 0.065, (2.91 * math.cos(a), 2.91 * math.sin(a), 1.58), mats["titanium_v4"], col, segs=36, rot=(0, math.pi / 2, a), bevel=0.008)
        # Clear quartz viewport window reflecting the core plasma!
        _cyl(f"Quartz{i}", 0.14, 0.02, (2.93 * math.cos(a), 2.93 * math.sin(a), 1.58), mats["glass_clear_v4"], col, segs=24, rot=(0, math.pi / 2, a), sharp=False)
        for bj in range(8):
            ba = bj * math.tau / 8
            bv = Vector((0, 0.215 * math.cos(ba), 0.215 * math.sin(ba))); bv.rotate(Euler((0, 0, a)))
            fb.append(((2.96 * math.cos(a) + bv.x, 2.96 * math.sin(a) + bv.y, 1.58 + bv.z), (0, math.pi / 2, a)))
        if i % 2 == 0:
            _tube(f"CoolJmp{i}", [(2.76 * math.cos(a), 2.76 * math.sin(a), 1.38), (3.06 * math.cos(a), 3.06 * math.sin(a), 0.90), (2.56 * math.cos(a), 2.56 * math.sin(a), 0.22)], 0.038, mats["brushed_steel_v4"], col, segs=12)
            # Red ball-valve handwheel on cryo jumper!
            _ring(f"ValveW{i}", 0.075, 0.058, 0.018, (3.12 * math.cos(a), 3.12 * math.sin(a), 0.90), mats["red_anodized"], col, segs=18, rot=(0, math.pi / 2, a))
    _hollow_hex_screws("FlangeBolts", fb, 0.022, 0.036, mats["chrome_mirror"], mats["rubber_v4"], col)

    _cyl("CenterCol", 0.52, 2.70, (0, 0, 1.46), mats["titanium_v4"], col, bevel=0.03, segs=44)
    _ring("TopMan", 0.76, 0.48, 0.16, (0, 0, 2.82), mats["brushed_steel_v4"], col, segs=48, bevel=0.016)
    # Overhead cryo gantry halo ring for photographic lab scale!
    _ring("GantryRing", 3.20, 2.95, 0.14, (0, 0, 4.15), mats["gunmetal_v4"], col, segs=64)
    return ((5.85, -6.55, 3.65), (0.15, -0.20, 1.38), 38.0), "dark_studio", 5.6, 0.05


def build_x11b_v4(mats, col):
    _box("Granite", 5.8, 5.8, 0.24, (0, 0, -0.12), mats["granite_metrology"], col, bevel=0.034, segs=3)
    # Real etched metric mm brass calibration ruler + macro chrome hex wrench on granite plate!
    _box("CalBase", 2.96, 0.34, 0.016, (-0.15, -2.52, 0.008), mats["brass_lathe"], col, bevel=0.003)
    _uv_flat_top("CalScale", 2.94, 0.33, (-0.15, -2.52, 0.017), (0, 0, 0), mats["brass_ruler_mat"], col)
    _hex_wrench_prop("MacroKey", (-2.12, -2.15, 0.022), 0.38, mats["chrome_mirror"], col)
    _box("RedBump", 0.42, 0.42, 0.09, (2.68, -2.68, 0.04), mats["red_anodized"], col, bevel=0.016)
    _cyl("Floor", 22.0, 0.08, (0, 0, -0.28), mats["cleanroom_floor_tile"], col, segs=48, sharp=False)

    _ring("HLow", 2.24, 1.72, 0.56, (0, 0, 0.28), mats["gunmetal_v4"], col, segs=64, bevel=0.020)
    for k in range(4):
        a = k * math.tau / 4 + math.pi / 4
        _box(f"Ear{k}", 0.56, 0.46, 0.18, (2.34 * math.cos(a), 2.34 * math.sin(a), 0.09), mats["gunmetal_v4"], col, bevel=0.016, rot=(0, 0, a))
    _ring("Gasket", 2.25, 1.72, 0.040, (0, 0, 0.578), mats["rubber_v4"], col, segs=64)
    _ring("HHi", 1.98, 1.54, 0.56, (0, 0, 0.88), mats["anodized_navy_v4"], col, segs=64, bevel=0.020)

    # Riveted laser-etched anodized serial nameplate angled toward camera on front skirt!
    pa = math.radians(-68.0); pfwd = Vector((math.cos(pa), math.sin(pa), 0))
    px, py = pfwd.x * 2.255, pfwd.y * 2.255
    p_rot = (0, 0, math.radians(22.0))
    _box("PlateBack", 0.88, 0.03, 0.42, (px, py, 0.30), mats["titanium_v4"], col, rot=p_rot, bevel=0.006)
    _uv_quad_front("SerialPlate", 0.84, 0.39, (px + pfwd.x * 0.018, py + pfwd.y * 0.018, 0.30), p_rot, mats["plate_gbx_mat"], col)

    # Milled cooling scallops / flutes around the anodized navy housing circumference!
    for k in range(24):
        a = k * math.tau / 24
        if abs(math.sin(a) + 1.0) < 0.08: continue
        _box(f"FinH_{k}", 0.06, 0.12, 0.42, (1.98 * math.cos(a), 1.98 * math.sin(a), 0.88), mats["anodized_navy_v4"], col, bevel=0.008, rot=(0, 0, a))

    bolts = [((2.11 * math.cos(k * math.tau / 16), 2.11 * math.sin(k * math.tau / 16), 0.618), (0, 0, 0)) for k in range(16)]
    bolts += [((1.77 * math.cos(k * math.tau / 12), 1.77 * math.sin(k * math.tau / 12), 1.19), (0, 0, 0)) for k in range(12)]
    _hollow_hex_screws("CaseScrews", bolts, 0.052, 0.050, mats["chrome_mirror"], mats["rubber_v4"], col)

    _gear("Sun", 18, 0.56, 0.43, 0.16, 1.24, (0, 0, 0.64), mats["brass_lathe"], col)
    _cyl("Shaft", 0.25, 1.70, (0, 0, 0.84), mats["brushed_steel_v4"], col, bevel=0.02, segs=40)
    _box("Key", 0.068, 0.12, 0.36, (0, 0.24, 1.48), mats["gunmetal_v4"], col, bevel=0.005)
    for i in range(4):
        a = i * math.tau / 4
        _gear(f"PL{i}", 14, 0.48, 0.36, 0.12, 0.48, (1.04 * math.cos(a), 1.04 * math.sin(a), 0.30), mats["titanium_v4"], col)
    for i in range(5):
        a = i * math.tau / 5 + 0.18; px, py = 0.99 * math.cos(a), 0.99 * math.sin(a)
        _gear(f"PH{i}", 14, 0.43, 0.32, 0.14, 0.48, (px, py, 0.92), mats["brushed_steel_v4"], col)
        _cyl(f"Pin{i}", 0.12, 0.58, (px, py, 0.96), mats["brass_lathe"], col, bevel=0.012, segs=24)
        # Retaining C-clip snap ring groove on top of every planet pin!
        _ring(f"CClip{i}", 0.135, 0.092, 0.020, (px, py, 1.255), mats["gunmetal_v4"], col, segs=20)

    # Exposed open ball-bearing raceway: 16 mirror-chrome steel balls in riveted brass retainer cage!
    _ring("RaceOut", 0.53, 0.46, 0.15, (0, 0, 1.27), mats["gunmetal_v4"], col, segs=56, bevel=0.008)
    _ring("RaceIn", 0.32, 0.25, 0.15, (0, 0, 1.27), mats["gunmetal_v4"], col, segs=56, bevel=0.008)
    _ring("BrassCage", 0.415, 0.365, 0.036, (0, 0, 1.32), mats["brass_lathe"], col, segs=56)
    for k in range(16):
        a = k * math.tau / 16
        _sphere(f"Ball{k}", 0.060, (0.39 * math.cos(a), 0.39 * math.sin(a), 1.265), mats["chrome_mirror"], col, segs=20, rings=14)
        am = a + math.pi / 16
        _cyl(f"CageRiv{k}", 0.013, 0.024, (0.39 * math.cos(am), 0.39 * math.sin(am), 1.34), mats["chrome_mirror"], col, segs=10)

    # Copper oil rail angled cleanly toward camera + amber oil sight-glass + REAL PIL 0-120 BAR PRESSURE GAUGE!
    ga = math.radians(-42.0)
    ca, sa = math.cos(ga), math.sin(ga)
    _tube("OilPipe", [(1.98 * ca, 1.98 * sa, 0.30), (2.28 * ca, 2.28 * sa, 0.30), (2.38 * ca, 2.38 * sa, 0.36),
                      (2.40 * ca, 2.40 * sa, 0.60), (2.38 * ca, 2.38 * sa, 0.84),
                      (2.28 * ca, 2.28 * sa, 0.90), (1.98 * ca, 1.98 * sa, 0.90)], 0.056, mats["copper_fin"], col, segs=20)
    _cyl("NutLow", 0.098, 0.085, (2.22 * ca, 2.22 * sa, 0.30), mats["brass_lathe"], col, segs=6, rot=(0, math.pi / 2, ga))
    _cyl("NutHi", 0.098, 0.085, (2.22 * ca, 2.22 * sa, 0.90), mats["brass_lathe"], col, segs=6, rot=(0, math.pi / 2, ga))
    # Amber ISO-46 sight glass midway along oil tube
    _cyl("SightBezel", 0.092, 0.14, (2.39 * ca, 2.39 * sa, 0.60), mats["chrome_mirror"], col, segs=24)
    _cyl("SightOil", 0.068, 0.10, (2.40 * ca, 2.40 * sa, 0.59), mats["oil_amber"], col, segs=20, sharp=False)

    # Upright pressure gauge angled directly toward camera lens with crisp 0-120 BAR dial + curved glass lens!
    gx, gy, gz = 2.40 * ca, 2.40 * sa, 1.28
    g_rot = (0, 0, math.radians(38.0))
    _cyl("GaugeStem", 0.044, 0.24, (gx, gy, 1.00), mats["brass_lathe"], col, segs=16)
    _cyl("GaugeBody", 0.27, 0.11, (gx, gy, gz), mats["chrome_mirror"], col, segs=40, rot=(math.pi / 2, 0, math.radians(38.0)), bevel=0.014)
    fwd = Vector((math.sin(math.radians(38.0)), -math.cos(math.radians(38.0)), 0))
    _uv_disc_front("GaugeDial", 0.228, (gx + fwd.x * 0.056, gy + fwd.y * 0.056, gz), g_rot, mats["gauge_dial_mat"], col, segs=48)
    _ring("GaugeBezel", 0.275, 0.225, 0.045, (gx + fwd.x * 0.052, gy + fwd.y * 0.052, gz), mats["brushed_steel_v4"], col, segs=48, rot=(math.pi / 2, 0, math.radians(38.0)), bevel=0.006)
    _cyl("GaugeGlass", 0.228, 0.012, (gx + fwd.x * 0.068, gy + fwd.y * 0.068, gz), mats["glass_clear_v4"], col, segs=36, rot=(math.pi / 2, 0, math.radians(38.0)), sharp=False)

    return ((4.15, -4.75, 3.45), (0.05, -0.35, 0.62), 44.0), "light_studio", 5.6, 0.05


def setup_v4_render(cam_t, hdri_style, fstop=5.6, exposure=0.0, rx=1080, ry=720, samples=56):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.018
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
    sc.view_settings.exposure = exposure

    hm.build_v4_hdri_world(hdri_style)
    hm.setup_v4_compositor(glare_threshold=1.9, glare_mix=-0.74, use_mist=(hdri_style == "golden_ext"))

    def area(name, loc, tgt, energy, size, col):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    if hdri_style == "golden_ext":
        # Pure Nishita physical sky + subtle soft warm fill only (no competing duplicate sun!)
        area("SkyBounce", (10, -7, 10), (0, 0, 1.8), 110, 9.0, (0.72, 0.85, 1.0))
    else:
        area("SoftKey", (-4.8, -4.4, 5.8), (0, 0, 1.0), 390, 3.2, (1.0, 0.96, 0.90))
        area("CoolFill", (5.8, -3.2, 3.4), (0, 0, 1.0), 120, 4.6, (0.64, 0.83, 1.0))
        area("CrispRim", (2.6, 5.8, 4.4), (0, 0, 1.0), 340, 2.2, (0.86, 0.94, 1.0))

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


HEROES_V4 = [
    ("S01C", "SEC-00027", "Edge NPU (36 Fins + PCB Silkscreen + Serial Plate + Ruler + Allen Key)", build_s01c_v4),
    ("W07B", "SEC-0550002", "Air-Bridge (Nishita Sky + Skyline + Rivets + Turnbuckles + Benches)", build_w07b_v4),
    ("W11A", "SEC-0850001", "White Oak (16K Lobed Leaves + Fungi + 2K Grass + Ferns + Twigs)", build_w11a_v4),
    ("W21A", "SEC-1600001", "Supertall (Wavy Glass + Fins + Courtyard Trees + Diagrid + BMU)", build_w21a_v4),
    ("X02C", "SEC-2578128", "Stellarator (Hazard Chevron + Sign + Heat-Blue Inconel + Quartz)", build_x02c_v4),
    ("X11B", "SEC-3281252", "Gearbox (BAR Gauge + Serial Plate + MM Ruler + Oil Sight + 16 Balls)", build_x11b_v4),
]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="Comma list of hero codes (e.g. S01C,W07B,W11A)")
    ap.add_argument("--samples", type=int, default=56)
    args = ap.parse_args(argv)
    wanted = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None

    for d in (BLEND_DIR, GLB_DIR, RAW_DIR):
        d.mkdir(parents=True, exist_ok=True)
    tex_dir = OUT / "textures"
    tex_paths = {
        "gauge_dial": tex_dir / "gauge_dial_bar.png",
        "plate_npu": tex_dir / "plate_npu_s01c.png",
        "plate_gbx": tex_dir / "plate_gbx_x11b.png",
        "brass_ruler": tex_dir / "brass_ruler_mm.png",
        "pcb_silk": tex_dir / "pcb_silkscreen_s01c.png",
        "hazard_stripe": tex_dir / "hazard_chevron.png",
        "placard_mag": tex_dir / "placard_stellarator.png",
    }
    man_p = OUT / "v4_manifest.json"
    existing = {r["code"]: r for r in json.loads(man_p.read_text())} if man_p.exists() else {}

    for code, sid, label, fn in HEROES_V4:
        if wanted and code not in wanted:
            continue
        t0 = time.perf_counter()
        clear()
        mats = hm.make_hyper_materials(tex_paths)
        col = bpy.data.collections.new(f"{sid}_{code}_V4")
        bpy.context.scene.collection.children.link(col)
        cam_t, hdri, fstop, exp_ev = fn(mats, col)
        try:
            col.asset_mark()
            col.asset_data.description = f"{sid} ({code} Hyper-Real v4): {label}"
        except Exception:
            pass
        t_build = time.perf_counter() - t0

        blend_p = BLEND_DIR / f"{sid}_{code}_V4.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_p), compress=True)

        setup_v4_render(cam_t, hdri, fstop=fstop, exposure=exp_ev, rx=1080, ry=720, samples=args.samples)
        raw_p = RAW_DIR / f"{sid}_{code}_V4.png"
        t2 = time.perf_counter()
        bpy.context.scene.render.filepath = str(raw_p)
        bpy.ops.render.render(write_still=True)
        t_rnd = time.perf_counter() - t2

        for nm in ("Floor", "Plaza", "Stage"):
            o = bpy.data.objects.get(nm)
            if o: bpy.data.objects.remove(o, do_unlink=True)
        glb_p = GLB_DIR / f"{sid}_{code}_V4.glb"
        t1 = time.perf_counter()
        gi = glb_exp._export_scene_to_glb(f"{code}_V4", glb_p)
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
        ordered = [existing[c] for c, _, _, _ in HEROES_V4 if c in existing]
        man_p.write_text(json.dumps(ordered, indent=2), encoding="utf-8")
        print(f"[HYPER-V4] {code} {sid} | {gi['tris']:,} tris | blend={rec['blend_kb']}KB glb={rec['glb_kb']}KB | build={rec['build_s']}s glb={rec['glb_s']}s rnd={rec['render_s']}s", flush=True)

    print("[HYPER-V4] WAVE COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
