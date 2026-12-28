#!/usr/bin/env python3
"""OPO v5 Cinema Feature-Film Benchmark (6 Heroes, Lazy Shared-Atlas Architecture).

Pure Python / Blender 4.0.2 (zero image_gen, zero external downloads, zero GPU):
  - Global: 1152x768 @ 64 spp, AgX - Punchy, physical Nishita + golden cloud wisps,
    Mist aerial perspective, Fog Glow + subtle 4-point specular Streaks, film vignette,
    Kodak lift-gamma-gain grading, ShaderNodeBevel, parallel-transport tubing, and
    lazy material loading so each .blend packs ONLY the textures it actually uses.
  - S01C: Keynote macro w/ braided dark SFP+ fiber cables + glowing LC tips, 36 fins,
    brass tie-bars, silkscreen PCB, serial plate, kill-switch LEDs, ruler & Allen key.
  - W07B: Wet basalt pavers + lit dusk skyscraper skyline + Nishita clouds + Mist.
  - W11A: Deeply furrowed bark PBR, organic radial moss humus (zero moss balls!),
    angular fractured rocks, rolling hazy woodland hills, 4K+ grass, ~21K lobed leaves.
  - W21A: Lit dusk skyscraper skyline encircling wet basalt mirror-puddle plaza,
    wavy double-glazed curtain wall, mini forked courtyard trees, spire & BMU cranes.
  - X02C: Enclosed clean-room steel bay w/ glowing control-room observation window bokeh,
    braided stainless flex hoses, hazard chevrons, 14T placard, bellows & plasma.
  - X11B: Enclosed metrology lab bay, Starrett black-granite plate, 10-20-30 gauge block,
    smooth oil line + amber sight glass + 0-120 BAR gauge + riveted serial plate + ruler.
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
OUT = REPO / "media" / "blender_5m_cinema_v5"
BLEND_DIR = OUT / "blend"
GLB_DIR = OUT / "glb"
RAW_DIR = OUT / "raw"
TEX_DIR = OUT / "textures"

sys.path.insert(0, str(REPO / "scripts" / "world_5m"))
import cinema_materials_v5 as cm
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


def _ring(name, R, r_in, h, loc, mat, col, segs=56, rot=(0, 0, 0), bevel=0.0, sharp=True):
    bm = bmesh.new()
    for i in range(segs):
        a = i * math.tau / segs; ca, sa = math.cos(a), math.sin(a)
        bm.verts.new((R * ca, R * sa, -h / 2)); bm.verts.new((R * ca, R * sa, h / 2))
        bm.verts.new((r_in * ca, r_in * sa, h / 2)); bm.verts.new((r_in * ca, r_in * sa, -h / 2))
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
    if sharp: cm.add_sharp_cad_normals(o, 32.0)
    return _link(o, col)


def _sphere(name, r, loc, mat, col, segs=24, rings=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _rock(name, r, loc, mat, col, seed=0):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    for v in bm.verts:
        p = v.co
        n = 1.0 + 0.24 * math.sin(p.x * 11 + seed) * math.cos(p.y * 9 - seed) + 0.16 * math.cos(p.z * 14 + p.x * 7)
        v.co *= n
        if v.co.z < -r * 0.35: v.co.z *= 0.45
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc
    o.scale = (rng.uniform(1.05, 1.5), rng.uniform(0.75, 1.15), rng.uniform(0.38, 0.62))
    o.rotation_euler = (rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(0, math.tau))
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
            if u.length < 1e-4:
                up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
                u = tang.cross(up).normalized()
            else: u.normalize()
        v = tang.cross(u).normalized(); u_prev = u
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
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((-w / 2, 0, -h / 2)), bm.verts.new((w / 2, 0, -h / 2)),
          bm.verts.new((w / 2, 0, h / 2)), bm.verts.new((-w / 2, 0, h / 2))]
    f = bm.faces.new(vs)
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): lp[uv_l].uv = uv
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); return _link(o, col)


def _uv_flat_top(name, w, d, loc, rot, mat, col):
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((-w / 2, -d / 2, 0)), bm.verts.new((w / 2, -d / 2, 0)),
          bm.verts.new((w / 2, d / 2, 0)), bm.verts.new((-w / 2, d / 2, 0))]
    f = bm.faces.new(vs)
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): lp[uv_l].uv = uv
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); return _link(o, col)


def _uv_disc_front(name, r, loc, rot, mat, col, segs=48):
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((r * math.cos(i * math.tau / segs), 0, r * math.sin(i * math.tau / segs))) for i in range(segs)]
    f = bm.faces.new(vs)
    for i, lp in enumerate(f.loops):
        a = i * math.tau / segs; lp[uv_l].uv = (0.5 + 0.49 * math.cos(a), 0.5 + 0.49 * math.sin(a))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); return _link(o, col)


def _gear(name, teeth, r_out, r_in, r_bore, h, loc, mat, col, rot=(0, 0, 0)):
    bm = bmesh.new(); pts = []; step = math.tau / teeth
    for i in range(teeth):
        a = i * step
        for da, rr in ((0.0, r_in), (step * 0.12, r_out * 0.96), (step * 0.19, r_out),
                       (step * 0.37, r_out), (step * 0.44, r_out * 0.96), (step * 0.56, r_in)):
            pts.append((rr * math.cos(a + da), rr * math.sin(a + da)))
    n = len(pts)
    bt = [bm.verts.new((x, y, h / 2)) for x, y in pts]; bb = [bm.verts.new((x, y, -h / 2)) for x, y in pts]
    it = [bm.verts.new((r_bore * math.cos(i * math.tau / n), r_bore * math.sin(i * math.tau / n), h / 2)) for i in range(n)]
    ib = [bm.verts.new((r_bore * math.cos(i * math.tau / n), r_bore * math.sin(i * math.tau / n), -h / 2)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bb[i], bb[j], bt[j], bt[i])); bm.faces.new((it[i], it[j], ib[j], ib[i]))
        bm.faces.new((it[i], bt[i], bt[j], it[j])); bm.faces.new((bb[i], ib[i], ib[j], bb[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); cm.add_sharp_cad_normals(o, 28.0); return _link(o, col)


def _hollow_hex_screws(name, coords_and_rot, r, h, mat_metal, mat_dark, col):
    bm_m = bmesh.new(); bm_d = bmesh.new(); segs = 20
    for loc, rot in coords_and_rot:
        mx = Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm_m, cap_ends=True, segments=segs, radius1=r * 1.32, radius2=r * 1.32, depth=h * 0.18,
                              matrix=mx @ Matrix.Translation((0, 0, -h * 0.43)))
        bmesh.ops.create_cone(bm_m, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=h * 0.64,
                              matrix=mx @ Matrix.Translation((0, 0, -h * 0.08)))
        ri = r * 0.50; z_lo = h * 0.24; z_hi = h * 0.48
        vo_b, vo_t, vi_b, vi_t = [], [], [], []
        for k in range(6):
            a = k * math.tau / 6; ca, sa = math.cos(a), math.sin(a)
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
        cm.add_sharp_cad_normals(o, 34.0); _link(o, col)


def _hex_wrench_prop(name, loc, zrot, mat, col):
    pts = [(0, 0, 0), (0, 0.56, 0), (0.04, 0.62, 0), (0.20, 0.62, 0)]
    bm = bmesh.new(); rings = []
    for i, p in enumerate(pts):
        pv = Vector(p); nxt = Vector(pts[min(i + 1, len(pts) - 1)]); prv = Vector(pts[max(i - 1, 0)])
        tang = (nxt - prv).normalized(); up = Vector((0, 0, 1))
        u = tang.cross(up).normalized(); v = tang.cross(u).normalized()
        rings.append([bm.verts.new(pv + (u * math.cos(k * math.tau / 6) + v * math.sin(k * math.tau / 6)) * 0.022) for k in range(6)])
    for i in range(len(pts) - 1):
        for k in range(6):
            kn = (k + 1) % 6; bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][kn], rings[i][kn]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = (0, 0, zrot)
    o.data.materials.append(mat); cm.add_sharp_cad_normals(o, 32.0); _link(o, col)


def _cleanroom_backdrop(mats, col, dist=11.5, with_window=True):
    """Enclosed steel acoustic bay walls + dado stripe + distant glowing control window bokeh."""
    _box("LabBackY", 28, 0.3, 12, (0, dist, 5.5), mats["cleanroom_wall_v5"], col, sharp=False)
    _box("LabBackX", 0.3, 28, 12, (-dist, 0, 5.5), mats["cleanroom_wall_v5"], col, sharp=False)
    # Recessed conduit pipes along back wall
    for pz in (2.8, 3.3, 3.8):
        _rod(f"CondY_{pz}", (-12, dist - 0.35, pz), (12, dist - 0.35, pz), 0.09, 0.09, mats["brushed_steel_v5"], col, segs=12)
    if with_window:
        _box("CtrlFrame", 6.2, 0.25, 2.2, (-2.6, dist - 0.12, 2.8), mats["gunmetal_v5"], col, bevel=0.04)
        _box("CtrlGlow", 5.8, 0.10, 1.85, (-2.6, dist - 0.20, 2.8), mats["lab_ctrl_glow"], col)
        for mx in (-4.4, -2.6, -0.8):
            _box(f"CtrlM_{mx}", 0.08, 0.28, 2.0, (mx, dist - 0.18, 2.8), mats["gunmetal_v5"], col)


# ==================== 6 V5 CINEMA HEROES ====================

def build_s01c_v5(mats, col):
    _box("Stage", 20.0, 20.0, 0.12, (0, 0, -0.06), mats["breadboard_stage"], col)
    # Etched brass metric mm ruler + spare chrome hex key + pair of dowel pins
    _box("RulerBase", 1.38, 0.17, 0.014, (0.32, -1.66, 0.007), mats["brass_lathe"], col, bevel=0.002, rot=(0, 0, 0.11))
    _uv_flat_top("RulerScale", 1.36, 0.16, (0.32, -1.66, 0.0148), (0, 0, 0.11), mats["brass_ruler_mat"], col)
    _hex_wrench_prop("AllenKey", (-1.18, -1.58, 0.022), 0.72, mats["chrome_mirror"], col)
    for dx, dy in ((1.52, -1.05), (1.52, -0.35)):
        _cyl(f"Dowel_{dy}", 0.036, 0.12, (dx, dy, 0.06), mats["brushed_steel_v5"], col, bevel=0.006, segs=18)

    for sx in (-0.88, 0.88):
        for sy in (-0.88, 0.88):
            _cyl(f"Foot_{sx}_{sy}", 0.17, 0.08, (sx, sy, 0.04), mats["rubber_v5"], col, r_top=0.145, bevel=0.012)
            _ring(f"FtRing_{sx}_{sy}", 0.145, 0.115, 0.025, (sx, sy, 0.085), mats["chrome_mirror"], col, segs=32)

    _box("BasePlate", 2.24, 2.24, 0.14, (0, 0, 0.15), mats["gunmetal_v5"], col, bevel=0.022, segs=3)
    _box("PCB", 2.12, 2.12, 0.052, (0, 0, 0.25), mats["rubber_v5"], col, bevel=0.004)
    _uv_flat_top("PCBSkin", 2.10, 2.10, (0, 0, 0.277), (0, 0, 0), mats["pcb_silk_mat"], col)
    for k in range(20):
        p = -0.88 + 1.76 * (k / 19)
        _box(f"PadF{k}", 0.038, 0.028, 0.026, (p, -1.062, 0.25), mats["gold_pad"], col)
        _box(f"PadR{k}", 0.028, 0.038, 0.026, (1.062, p, 0.25), mats["gold_pad"], col)
        if k % 2 == 0:
            _cyl(f"CapF{k}", 0.020, 0.042, (p, -1.01, 0.296), mats["chrome_mirror"], col, segs=12)
            _box(f"ResF{k}", 0.028, 0.018, 0.014, (p + 0.045, -1.02, 0.284), mats["gold_pad"], col)
            _box(f"ChkR{k}", 0.038, 0.048, 0.038, (1.01, p, 0.296), mats["rubber_v5"], col, bevel=0.004)
    _box("BGA_U1", 0.22, 0.14, 0.028, (0.28, -0.96, 0.292), mats["rubber_v5"], col, bevel=0.004)

    _box("Core", 1.74, 1.74, 1.50, (0, 0, 1.03), mats["anodized_navy_v5"], col, bevel=0.06, segs=3)
    bm = bmesh.new()
    for i in range(36):
        t = -0.80 + 1.60 * (i / 35)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, t, 1.02)) @ Matrix.Diagonal((2.14, 0.016, 1.26, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((t, 0, 1.02)) @ Matrix.Diagonal((0.016, 2.14, 1.26, 1.0)))
    me = bpy.data.meshes.new("CopperFins36"); bm.to_mesh(me); bm.free()
    fins = bpy.data.objects.new("CopperFins36", me); fins.data.materials.append(mats["copper_fin"])
    cm.add_sharp_cad_normals(fins, 30.0); _link(fins, col)
    for tz in (0.64, 1.40):
        for s in (-1.04, 1.04):
            _rod(f"TieX_{s}_{tz}", (-0.86, s, tz), (0.86, s, tz), 0.014, 0.014, mats["brass_lathe"], col, segs=10)
            _rod(f"TieY_{s}_{tz}", (s, -0.86, tz), (s, 0.86, tz), 0.014, 0.014, mats["brass_lathe"], col, segs=10)

    for sx in (-0.98, 0.98):
        for sy in (-0.98, 0.98):
            _box(f"Rib_{sx}_{sy}", 0.19, 0.19, 1.68, (sx, sy, 1.02), mats["titanium_v5"], col, bevel=0.028, segs=3)
            _box(f"Pocket_{sx}_{sy}", 0.06, 0.205, 0.86, (sx, sy, 1.02), mats["gunmetal_v5"], col)
    _box("NameBack", 0.64, 0.02, 0.32, (0.0, -1.09, 1.54), mats["titanium_v5"], col, bevel=0.004)
    _uv_quad_front("NamePlate", 0.60, 0.29, (0.0, -1.102, 1.54), (0, 0, 0), mats["plate_npu_mat"], col)

    _box("KillBezel", 0.22, 0.08, 0.30, (0.98, -1.08, 1.38), mats["red_anodized"], col, bevel=0.012)
    _ring("KillNut", 0.055, 0.032, 0.03, (0.98, -1.13, 1.40), mats["chrome_mirror"], col, segs=6, rot=(math.pi / 2, 0, 0))
    _cyl("KillToggle", 0.022, 0.12, (0.98, -1.16, 1.42), mats["chrome_mirror"], col, rot=(math.radians(60), 0, 0), segs=14)
    for li, (lz, lm) in enumerate(((1.10, "led_green_v5"), (1.01, "led_cyan_v5"), (0.92, "led_amber_v5"))):
        _ring(f"LEDBez{li}", 0.026, 0.016, 0.02, (0.98, -1.08, lz), mats["chrome_mirror"], col, segs=16, rot=(math.pi / 2, 0, 0))
        _sphere(f"LEDPip{li}", 0.015, (0.98, -1.092, lz), mats[lm], col, segs=12, rings=8)

    # Real braided dark-nylon SFP+ fiber cables w/ machined LC boots & subtle cyan/amber link LEDs!
    for idx, py in enumerate((-0.24, 0.0, 0.24)):
        _box(f"SFP{idx}", 0.11, 0.14, 0.11, (1.07, py, 0.56), mats["brushed_steel_v5"], col, bevel=0.008)
        _box(f"SFPPort{idx}", 0.02, 0.09, 0.07, (1.12, py, 0.56), mats["rubber_v5"], col)
        _rod(f"Bail{idx}", (1.13, py - 0.045, 0.52), (1.13, py + 0.045, 0.52), 0.006, 0.006, mats["gold_pad"], col, segs=8)
        if idx in (0, 2):
            _box(f"LCBoot{idx}", 0.08, 0.055, 0.045, (1.16, py, 0.56), mats["gunmetal_v5"], col, bevel=0.006)
            _sphere(f"LCLED{idx}", 0.010, (1.14, py + 0.032, 0.585), mats["led_cyan_v5" if idx == 0 else "led_amber_v5"], col, segs=10, rings=8)
            _tube(f"BraidCab{idx}", [(1.19, py, 0.56), (1.28, py, 0.52), (1.36, py, 0.36), (1.34, py, 0.14), (1.24, py, 0.028), (1.08, py, 0.024)],
                  0.019, mats["braid_fiber_dark"], col, segs=14)

    _box("TopDeck", 2.16, 2.16, 0.14, (0, 0, 1.80), mats["gunmetal_v5"], col, bevel=0.032, segs=3)
    _ring("FanShroud", 0.74, 0.58, 0.12, (0, 0, 1.89), mats["titanium_v5"], col, segs=64, bevel=0.014)
    _ring("FanLouver", 0.46, 0.43, 0.026, (0, 0, 1.915), mats["chrome_mirror"], col, segs=48)
    _ring("LED_Diff", 0.59, 0.55, 0.036, (0, 0, 1.92), mats["led_amber_v5"], col, segs=56)
    _cyl("FanHub", 0.20, 0.11, (0, 0, 1.88), mats["brushed_steel_v5"], col, bevel=0.012)
    _ring("StatorCu", 0.26, 0.21, 0.045, (0, 0, 1.84), mats["copper_wound"], col, segs=32)
    for b in range(11):
        a = b * math.tau / 11; bm_bl = bmesh.new()
        for si in range(5):
            r = 0.18 + 0.37 * (si / 4); chord = 0.075 + 0.032 * math.sin(si * 0.7)
            pitch = 0.58 - 0.18 * (si / 4); ang_c = a + 0.12 * si
            p = Vector((r * math.cos(ang_c), r * math.sin(ang_c), 1.87))
            tv = Vector((-math.sin(ang_c), math.cos(ang_c), math.sin(pitch))) * (chord * 0.5)
            bm_bl.verts.new(p - tv); bm_bl.verts.new(p + tv)
        bm_bl.verts.ensure_lookup_table()
        for si in range(4):
            i0 = si * 2; bm_bl.faces.new((bm_bl.verts[i0], bm_bl.verts[i0 + 1], bm_bl.verts[i0 + 3], bm_bl.verts[i0 + 2]))
        bmesh.ops.solidify(bm_bl, geom=bm_bl.faces[:], thickness=0.012)
        me = bpy.data.meshes.new(f"Airfoil{b}"); bm_bl.to_mesh(me); bm_bl.free()
        ob = bpy.data.objects.new(f"Airfoil{b}", me); ob.data.materials.append(mats["rubber_v5"])
        for p in me.polygons: p.use_smooth = True
        _link(ob, col)

    for sx in (-0.44, 0.44):
        _tube(f"Pipe{sx}", [(sx, -0.92, 0.36), (sx, -1.26, 0.54), (sx, -1.26, 1.70), (sx, -0.82, 1.88)], 0.068, mats["copper_wound"], col, segs=24)
        for cz in (0.76, 1.14, 1.52):
            _ring(f"Cl_{sx}_{cz}", 0.100, 0.066, 0.062, (sx, -1.26, cz), mats["brass_lathe"], col, segs=28, bevel=0.006)
    bolts = [((0.88 * math.cos(k * math.tau / 16), 0.88 * math.sin(k * math.tau / 16), 1.895), (0, 0, 0)) for k in range(16)]
    _hollow_hex_screws("TopScrews", bolts, 0.048, 0.048, mats["chrome_mirror"], mats["rubber_v5"], col)
    return ((3.75, -4.35, 2.75), (0.04, -0.25, 0.88), 46.0), "dark_studio", 5.6, 0.0


def build_w07b_v5(mats, col):
    span = 8.8; dz = 2.32
    _box("Plaza", 190, 190, 0.2, (0, 0, -0.1), mats["stone_paver_v5"], col, sharp=False)
    # Lit dusk curtain-wall skyscraper skyline! (Zero blank grey boxes!)
    rng = random.Random(707)
    for k in range(22):
        ang = rng.uniform(0.32, 2.82); dist = rng.uniform(44, 84)
        h = rng.uniform(10.0, 28.0); w = rng.uniform(3.6, 6.8)
        _box(f"SkyT_{k}", w, w * rng.uniform(0.7, 1.2), h, (dist * math.cos(ang), dist * math.sin(ang), h / 2), mats["skyline_tower_v5"], col, sharp=False)
        _sphere(f"SkyBeac_{k}", 0.16, (dist * math.cos(ang), dist * math.sin(ang), h + 0.3), mats["led_red_v5"], col, segs=8, rings=6)

    for bx in (-1.65, 1.65):
        _box(f"Bench_{bx}", 1.15, 0.36, 0.06, (bx, -1.85, 0.34), mats["oak_bark_v5"], col, bevel=0.008)
        for sx in (-0.42, 0.42): _box(f"BLeg_{bx}_{sx}", 0.06, 0.32, 0.32, (bx + sx, -1.85, 0.16), mats["gunmetal_v5"], col)
        _cyl(f"PlBoll_{bx}", 0.045, 0.56, (bx * 1.65, -2.05, 0.28), mats["gunmetal_v5"], col, segs=12)
        _cyl(f"PlBollL_{bx}", 0.042, 0.06, (bx * 1.65, -2.05, 0.55), mats["led_amber_v5"], col, segs=12)

    bolts = []
    for i, px in enumerate((-3.2, 0.0, 3.2)):
        _box(f"Ft{i}", 1.32, 1.84, 0.28, (px, 0, 0.14), mats["concrete_poured_v5"], col, bevel=0.032)
        _box(f"StPl{i}", 0.96, 1.36, 0.07, (px, 0, 0.305), mats["gunmetal_v5"], col, bevel=0.01)
        for bx in (-0.38, 0.0, 0.38):
            for by in (-0.54, 0.54): bolts.append(((px + bx, by, 0.36), (0, 0, 0)))
        for sy in (-0.36, 0.36):
            _cyl(f"Pier_{i}_{sy}", 0.21, dz - 0.32, (px, sy, 0.31 + (dz - 0.32) / 2), mats["concrete_poured_v5"], col, r_top=0.16, segs=12, bevel=0.018)
            for rz in (0.72, 1.24, 1.76): _ring(f"Tie_{i}_{sy}_{rz}", 0.205, 0.162, 0.032, (px, sy, rz), mats["inconel_heat_v5"], col, segs=24)
        _box(f"Cap{i}", 0.52, 1.40, 0.24, (px, 0, dz - 0.19), mats["titanium_v5"], col, bevel=0.024)
    _hollow_hex_screws("PierBolts", bolts, 0.036, 0.05, mats["chrome_mirror"], mats["rubber_v5"], col)

    _box("Deck", span, 1.32, 0.16, (0, 0, dz), mats["asphalt_wet"], col, bevel=0.018)
    for k in range(12): _box(f"Dash{k}", 0.42, 0.052, 0.012, (-3.85 + k * 0.70, 0, dz + 0.086), mats["safety_yellow"], col)
    for ex in (-2.9, 2.9): _box(f"ExpJ{ex}", 0.08, 1.24, 0.015, (ex, 0, dz + 0.085), mats["brushed_steel_v5"], col)
    for sy in (-0.34, 0.34): _box(f"MagRail{sy}", span * 0.96, 0.075, 0.016, (0, sy, dz + 0.084), mats["copper_wound"], col)

    for sy in (-0.66, 0.66):
        _box(f"Curb{sy}", span, 0.09, 0.19, (0, sy, dz + 0.08), mats["titanium_v5"], col, bevel=0.012)
        _box(f"LEDRail{sy}", span, 0.032, 0.038, (0, sy, dz + 0.22), mats["led_amber_v5"], col)
        for k in range(10):
            gx = -3.9 + k * (7.8 / 9.0)
            _cyl(f"Post_{sy}_{k}", 0.020, 0.46, (gx, sy, dz + 0.36), mats["chrome_mirror"], col, segs=12)
            _box(f"Spider_{sy}_{k}", 0.06, 0.04, 0.05, (gx, sy, dz + 0.48), mats["gunmetal_v5"], col)
            if k < 9:
                _box(f"GlassP_{sy}_{k}", 0.78, 0.022, 0.34, (gx + 0.43, sy, dz + 0.38), mats["glass_clear_v5"], col, sharp=False)
                _box(f"Gasket_{sy}_{k}", 0.80, 0.032, 0.020, (gx + 0.43, sy, dz + 0.555), mats["rubber_v5"], col)

    nb = 12; xs = [-span * 0.47 + span * 0.94 * i / nb for i in range(nb + 1)]
    bm_r = bmesh.new()
    for sy in (-0.56, 0.56):
        _rod(f"Ch{sy}", (xs[0], sy, dz - 0.46), (xs[-1], sy, dz - 0.46), 0.044, 0.044, mats["gunmetal_v5"], col, segs=12)
        for i in range(nb):
            mx = 0.5 * (xs[i] + xs[i + 1])
            _rod(f"D1_{sy}_{i}", (xs[i], sy, dz - 0.06), (mx, sy, dz - 0.46), 0.028, 0.028, mats["brushed_steel_v5"], col, segs=8)
            _rod(f"D2_{sy}_{i}", (mx, sy, dz - 0.46), (xs[i + 1], sy, dz - 0.06), 0.028, 0.028, mats["brushed_steel_v5"], col, segs=8)
            _box(f"Gus_{sy}_{i}", 0.16, 0.028, 0.14, (mx, sy * 1.035, dz - 0.43), mats["inconel_heat_v5"], col, bevel=0.005)
            for rx in (-0.05, 0.0, 0.05):
                for rz in (-0.04, 0.04):
                    bmesh.ops.create_icosphere(bm_r, subdivisions=1, radius=0.011, matrix=Matrix.Translation((mx + rx, sy * 1.06, dz - 0.43 + rz)))
    me = bpy.data.meshes.new("TrussRivets"); bm_r.to_mesh(me); bm_r.free()
    ro = bpy.data.objects.new("TrussRivets", me); ro.data.materials.append(mats["chrome_mirror"]); _link(ro, col)

    for i in range(7):
        rx = -3.6 + i * (7.2 / 6.0)
        _ring(f"MagO{i}", 1.16, 1.00, 0.15, (rx, 0, dz + 0.72), mats["gunmetal_v5"], col, segs=64, rot=(0, math.pi / 2, 0), bevel=0.016)
        _ring(f"MagT{i}", 1.01, 0.94, 0.17, (rx, 0, dz + 0.72), mats["titanium_v5"], col, segs=64, rot=(0, math.pi / 2, 0))
        _ring(f"MagG{i}", 0.94, 0.90, 0.06, (rx, 0, dz + 0.72), mats["led_amber_v5"], col, segs=64, rot=(0, math.pi / 2, 0))
    for sy in (-0.70, 0.70):
        pts = [(x, sy, dz + 0.78 + 1.62 * math.cos(x / 3.1)) for x in [-4.2 + 8.4 * i / 36 for i in range(37)]]
        _tube(f"Arch{sy}", pts, 0.084, mats["brushed_steel_v5"], col, segs=16)
        for j in range(2, 35, 2):
            p = pts[j]; _rod(f"Su_{sy}_{j}", p, (p[0], sy, dz + 0.12), 0.018, 0.018, mats["chrome_mirror"], col, segs=8)
            _cyl(f"TurnB_{sy}_{j}", 0.032, 0.14, (p[0], sy, dz + 0.44), mats["brass_lathe"], col, segs=6)
    return ((8.8, -9.8, 4.30), (0, 0, 1.90), 36.0), "golden_ext", 7.1, -0.30


def build_w11a_v5(mats, col):
    rng = random.Random(2029)
    # Seamless organic mossy-root-to-humus undulating woodland floor (NO green moss pancakes!)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=52, y_segments=52, size=56.0)
    for v in bm.verts:
        d = math.hypot(v.co.x, v.co.y)
        v.co.z = 0.38 * math.exp(-d * d * 0.34) + 0.065 * math.sin(v.co.x * 1.4) * math.cos(v.co.y * 1.15)
        if d > 11.0:
            v.co.z += (d - 11.0) * 0.08 * (0.65 + 0.35 * math.sin(math.atan2(v.co.y, v.co.x) * 5.0))
    me = bpy.data.meshes.new("ForestFloor"); bm.to_mesh(me); bm.free()
    gnd = bpy.data.objects.new("ForestFloor", me)
    for p in me.polygons: p.use_smooth = True
    gnd.data.materials.append(mats["forest_floor_v5"]); _link(gnd, col)

    # Distant hazy woodland tree line made from real airy leaf-quad silhouettes (zero cartoon spheres!)
    bm_bg = bmesh.new()
    for k in range(22):
        a = rng.uniform(0.28, 2.86); rr = rng.uniform(22.0, 40.0)
        tr_x, tr_y = rr * math.cos(a), rr * math.sin(a)
        _rod(f"BgTr_{k}", (tr_x, tr_y, -0.1), (tr_x, tr_y, 2.5), 0.16, 0.08, mats["oak_bark_v5"], col, segs=6)
        for bi in range(4):
            ba = bi * math.tau / 4 + rng.uniform(-0.4, 0.4)
            bx, by, bz = tr_x + math.cos(ba) * rng.uniform(0.6, 1.3), tr_y + math.sin(ba) * rng.uniform(0.6, 1.3), rng.uniform(2.8, 4.2)
            _rod(f"BgBr_{k}_{bi}", (tr_x, tr_y, 2.0), (bx, by, bz), 0.07, 0.03, mats["oak_bark_v5"], col, segs=5)
            for _ in range(95):
                lp = Vector((bx + rng.gauss(0, 0.72), by + rng.gauss(0, 0.72), bz + rng.gauss(0, 0.55)))
                rt = Euler((rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3), rng.uniform(0, 6.28))).to_matrix().to_4x4()
                bm_bg.faces.new([bm_bg.verts.new(lp + rt @ p) for p in (Vector((-0.14, 0, 0)), Vector((0, 0.19, 0.03)), Vector((0.14, 0, 0)), Vector((0, -0.06, -0.02)))])
    me_bg = bpy.data.meshes.new("BgWoodlandLeaves"); bm_bg.to_mesh(me_bg); bm_bg.free()
    for p in me_bg.polygons: p.use_smooth = True
    ob_bg = bpy.data.objects.new("BgWoodlandLeaves", me_bg); ob_bg.data.materials.append(mats["horizon_forest"]); _link(ob_bg, col)

    # Angular Voronoi-fractured granite rocks (NOT smooth spheres!)
    rock_pts = []
    for k in range(16):
        a = k * math.tau / 16 + rng.uniform(-0.18, 0.18); rr = rng.uniform(0.95, 3.4)
        rx, ry = rr * math.cos(a), rr * math.sin(a); rock_pts.append((rx, ry))
        _rock(f"Rock{k}", rng.uniform(0.14, 0.34), (rx, ry, 0.06), mats["boulder_v5"], col, seed=k + 17)

    # Deeply furrowed dark oak roots & trunk (real 1K albedo+bump PBR!)
    for k in range(8):
        a = k * math.tau / 8 + rng.uniform(-0.2, 0.2)
        _tube(f"Rt{k}", [(0, 0, 0.80), (0.38 * math.cos(a), 0.38 * math.sin(a), 0.30), (1.02 * math.cos(a), 1.02 * math.sin(a), 0.01)],
              0.145, mats["oak_bark_v5"], col, segs=18, bark_ridge=0.18)
    _tube("Trunk", [(0, 0, -0.05), (0.04, -0.03, 0.62), (0.11, 0.04, 1.32), (0.06, 0.08, 2.02)], 0.315, mats["oak_bark_v5"], col, segs=32, bark_ridge=0.22)
    for fi in range(4):
        fa = -1.6 + fi * 0.48; fz = 0.70 + fi * 0.22
        sh = _sphere(f"Burl{fi}", rng.uniform(0.05, 0.08), (0.28 * math.cos(fa), 0.28 * math.sin(fa), fz), mats["oak_bark_v5"], col, segs=10, rings=6)
        sh.scale = (0.9, 0.9, 0.65)

    bms = {k: bmesh.new() for k in ("leaf_deep", "leaf_mid", "leaf_sun", "leaf_olive", "leaf_dry", "grass_blade", "fern_frond")}

    def add_lobed_oak_leaves(center: Vector, cnt: int, spread: float):
        for _ in range(cnt):
            pos = center + Vector((rng.gauss(0, spread), rng.gauss(0, spread), rng.gauss(0, spread * 0.56)))
            rot = Euler((rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3), rng.uniform(0, math.tau))).to_matrix().to_4x4()
            w = rng.uniform(0.040, 0.068); L = rng.uniform(0.082, 0.140)
            key = ("leaf_sun" if rng.random() > 0.35 else "leaf_olive") if pos.z > 3.25 + rng.uniform(-0.25, 0.25) else ("leaf_mid" if rng.random() > 0.42 else "leaf_deep")
            bm_l = bms[key]
            pts = [Vector((0, 0, 0)), Vector((-w * 0.72, L * 0.24, 0.014)), Vector((-w * 1.05, L * 0.50, 0.022)), Vector((-w * 0.58, L * 0.78, 0.010)),
                   Vector((0, L, -0.020)), Vector((w * 0.58, L * 0.78, 0.010)), Vector((w * 1.05, L * 0.50, 0.022)), Vector((w * 0.72, L * 0.24, 0.014)),
                   Vector((0, L * 0.48, -0.010))]
            vs = [bm_l.verts.new(pos + (rot @ p)) for p in pts]
            for i in range(8): bm_l.faces.new((vs[8], vs[i], vs[(i + 1) % 8]))

    for i in range(9):
        az = i * math.tau / 9 + rng.uniform(-0.18, 0.18); el = rng.uniform(0.36, 0.88)
        p0 = Vector((0.05, 0.06, rng.uniform(1.62, 2.02)))
        p1 = p0 + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * rng.uniform(0.95, 1.42)
        _rod(f"Lm{i}", p0, p1, 0.135, 0.072, mats["oak_bark_v5"], col, segs=12, displace=0.14)
        for j in range(4):
            az2 = az + (j - 1.5) * 0.54 + rng.uniform(-0.18, 0.18); el2 = el + rng.uniform(-0.22, 0.34)
            p2 = p1 + Vector((math.cos(az2) * math.cos(el2), math.sin(az2) * math.cos(el2), math.sin(el2))) * rng.uniform(0.60, 1.02)
            _rod(f"Br_{i}_{j}", p1, p2, 0.062, 0.030, mats["oak_bark_v5"], col, segs=8, displace=0.08)
            for t in range(3):
                az3 = az2 + (t - 1) * 0.52 + rng.uniform(-0.22, 0.22); el3 = el2 + rng.uniform(0.02, 0.42)
                p3 = p2 + Vector((math.cos(az3) * math.cos(el3), math.sin(az3) * math.cos(el3), math.sin(el3))) * rng.uniform(0.35, 0.65)
                _rod(f"Tw_{i}_{j}_{t}", p2, p3, 0.024, 0.011, mats["oak_bark_v5"], col, segs=6)
                add_lobed_oak_leaves(p3, 165, 0.34)
    p_top = Vector((0.02, 0.04, 3.48))
    _rod("Leader", Vector((0.05, 0.08, 2.02)), p_top, 0.15, 0.045, mats["oak_bark_v5"], col, segs=10, displace=0.12)
    add_lobed_oak_leaves(p_top + Vector((0, 0, 0.28)), 1650, 0.66)

    # 3,800+ lush dense natural meadow grass blades + wild fern rosettes + 600 fallen leaves!
    for ci in range(68):
        cx, cy = (rock_pts[ci % len(rock_pts)][0] + rng.uniform(-0.45, 0.45), rock_pts[ci % len(rock_pts)][1] + rng.uniform(-0.45, 0.45)) if ci < 24 else (rng.uniform(-4.8, 4.8), rng.uniform(-4.8, 4.8))
        for _ in range(56):
            gx = cx + rng.gauss(0, 0.38); gy = cy + rng.gauss(0, 0.38); rr = math.hypot(gx, gy)
            if rr < 0.36: continue
            gz = 0.34 * math.exp(-rr * rr * 0.34) + 0.05 * math.sin(gx * 1.4) * math.cos(gy * 1.15)
            gh = rng.uniform(0.14, 0.40); lean = rng.uniform(-0.14, 0.14)
            rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z"); bm_g = bms["grass_blade"]
            v0 = bm_g.verts.new((gx, gy, gz)); v1 = bm_g.verts.new(Vector((gx, gy, gz)) + rot @ Vector((0.026, 0, 0)))
            vm = bm_g.verts.new(Vector((gx, gy, gz)) + rot @ Vector((0.013, lean * 0.4, gh * 0.55)))
            v2 = bm_g.verts.new(Vector((gx, gy, gz)) + rot @ Vector((0.013, lean, gh)))
            bm_g.faces.new((v0, v1, vm)); bm_g.faces.new((v1, v2, vm))
    for fx, fy in rock_pts[:10]:
        fz = 0.34 * math.exp(-(fx * fx + fy * fy) * 0.34) + 0.06
        for fi in range(7):
            fa = fi * math.tau / 7 + rng.uniform(-0.2, 0.2); fl = rng.uniform(0.32, 0.56); bm_f = bms["fern_frond"]
            for seg in range(5):
                t0, t1 = seg / 5, (seg + 1) / 5; r0, r1 = t0 * fl, t1 * fl; w = 0.068 * math.sin(t0 * math.pi + 0.2)
                z0, z1 = fz + 0.28 * math.sin(t0 * 2.2), fz + 0.28 * math.sin(t1 * 2.2)
                p0 = Vector((fx + r0 * math.cos(fa), fy + r0 * math.sin(fa), z0)); p1 = Vector((fx + r1 * math.cos(fa), fy + r1 * math.sin(fa), z1))
                side = Vector((-math.sin(fa), math.cos(fa), 0)) * w
                bm_f.faces.new((bm_f.verts.new(p0 - side), bm_f.verts.new(p0 + side), bm_f.verts.new(p1 + side * 0.6), bm_f.verts.new(p1 - side * 0.6)))
    for _ in range(600):
        a = rng.uniform(0, math.tau); rr = rng.uniform(0.42, 4.4); lx, ly = rr * math.cos(a), rr * math.sin(a)
        lz = 0.37 * math.exp(-rr * rr * 0.34) + 0.05 * math.sin(lx * 1.4) * math.cos(ly * 1.15) + 0.025
        rot = Euler((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0, math.tau))).to_matrix().to_4x4()
        bm_d = bms["leaf_dry"]
        bm_d.faces.new([bm_d.verts.new(Vector((lx, ly, lz)) + (rot @ p)) for p in (Vector((0, 0, 0.01)), Vector((-0.055, 0.06, 0.025)), Vector((0, 0.13, 0.0)), Vector((0.055, 0.06, 0.025)))])
    for ti in range(14):
        ta = rng.uniform(0, math.tau); tr = rng.uniform(0.9, 3.0); tx, ty = tr * math.cos(ta), tr * math.sin(ta)
        _rod(f"DeadTw{ti}", (tx, ty, 0.03), (tx + rng.uniform(-0.5, 0.5), ty + rng.uniform(-0.5, 0.5), 0.05), 0.022, 0.012, mats["oak_bark_v5"], col, segs=6)

    for nm, bmo in bms.items():
        me = bpy.data.meshes.new(f"Org_{nm}"); bmo.to_mesh(me); bmo.free()
        for p in me.polygons: p.use_smooth = True
        o = bpy.data.objects.new(f"Org_{nm}", me); o.data.materials.append(mats[nm]); _link(o, col)
    return ((7.8, -8.4, 3.05), (0, 0, 2.45), 38.0), "golden_ext", 6.3, -0.45


def build_w21a_v5(mats, col):
    rng = random.Random(914)
    _box("Plaza", 190, 190, 0.16, (0, 0, -0.08), mats["stone_paver_v5"], col, sharp=False)
    # Lit dusk curtain-wall skyscraper skyline! (Zero blank grey boxes!)
    for k in range(20):
        ang = rng.uniform(0.32, 2.82); dist = rng.uniform(34, 72)
        h = rng.uniform(9.0, 28.0); w = rng.uniform(3.4, 6.4)
        _box(f"CityB_{k}", w, w * rng.uniform(0.7, 1.3), h, (dist * math.cos(ang), dist * math.sin(ang), h / 2), mats["skyline_tower_v5"], col, sharp=False)
        _sphere(f"CityBeac_{k}", 0.15, (dist * math.cos(ang), dist * math.sin(ang), h + 0.3), mats["led_red_v5"], col, segs=8, rings=6)

    bm_cl = bmesh.new()
    for s in (-1.75, 1.75):
        _box(f"Planter{s}", 1.05, 2.3, 0.24, (s, -1.95, 0.12), mats["concrete_poured_v5"], col, bevel=0.02)
        _box(f"PlSoil{s}", 0.90, 2.12, 0.06, (s, -1.95, 0.24), mats["forest_floor_v5"], col)
        for ty in (-1.35, -2.55):
            _rod(f"CT_{s}_{ty}", (s, ty, 0.24), (s + 0.03, ty, 0.62), 0.036, 0.020, mats["oak_bark_v5"], col, segs=8)
            for bi in range(4):
                ba = bi * math.tau / 4 + rng.uniform(-0.3, 0.3)
                tip = Vector((s + 0.03 + 0.19 * math.cos(ba), ty + 0.19 * math.sin(ba), 0.84 + rng.uniform(-0.05, 0.08)))
                _rod(f"CB_{s}_{ty}_{bi}", (s + 0.03, ty, 0.56), tip, 0.016, 0.008, mats["oak_bark_v5"], col, segs=6)
                for _ in range(48):
                    lp = tip + Vector((rng.gauss(0, 0.11), rng.gauss(0, 0.11), rng.gauss(0, 0.08)))
                    rt = Euler((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0, 6.28))).to_matrix().to_4x4()
                    bm_cl.faces.new([bm_cl.verts.new(lp + rt @ p) for p in (Vector((-0.035, 0, 0)), Vector((0, 0.048, 0.01)), Vector((0.035, 0, 0)), Vector((0, -0.02, -0.008)))])
        for by in (-1.1, -2.5):
            _cyl(f"Boll_{s}_{by}", 0.045, 0.44, (s * 0.68, by, 0.22), mats["gunmetal_v5"], col, segs=12)
            _cyl(f"BollL_{s}_{by}", 0.042, 0.055, (s * 0.68, by, 0.42), mats["led_amber_v5"], col, segs=12)
    me_cl = bpy.data.meshes.new("CourtyardLeaves"); bm_cl.to_mesh(me_cl); bm_cl.free()
    for p in me_cl.polygons: p.use_smooth = True
    ob_cl = bpy.data.objects.new("CourtyardLeaves", me_cl); ob_cl.data.materials.append(mats["leaf_mid"]); _link(ob_cl, col)

    _box("LobbyWarm", 2.02, 2.02, 0.72, (0, 0, 0.36), mats["office_warm_v5"], col)
    _cyl("Revolve", 0.36, 0.48, (0, -1.04, 0.24), mats["glass_clear_v5"], col, segs=24, sharp=False)
    _box("Canopy", 1.24, 0.64, 0.042, (0, -1.32, 0.56), mats["glass_arch_v5"], col)
    for sx in (-0.52, 0.52): _rod(f"CanTie{sx}", (sx, -1.06, 0.82), (sx, -1.58, 0.58), 0.014, 0.014, mats["chrome_mirror"], col, segs=8)
    _box("PodiumCap", 2.46, 2.46, 0.14, (0, 0, 0.76), mats["titanium_v5"], col, bevel=0.016)
    for k in range(7):
        t = -1.08 + 2.16 * (k / 6)
        for s in (-1.08, 1.08):
            _box(f"ColX_{k}_{s}", 0.085, 0.085, 0.72, (t, s, 0.36), mats["gunmetal_v5"], col)
            _box(f"ColY_{k}_{s}", 0.085, 0.085, 0.72, (s, t, 0.36), mats["gunmetal_v5"], col)

    tiers = [(1.94, 0.83, 2.40, 12), (1.46, 3.23, 1.98, 9), (0.98, 5.21, 1.50, 6)]
    mull_bm, w_bm, d_bm, c_bm = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    for ti, (w, z0, th, floors) in enumerate(tiers):
        _box(f"Core{ti}", w - 0.18, w - 0.18, th, (0, 0, z0 + th / 2), mats["concrete_poured_v5"], col)
        fh = th / floors
        for fl in range(floors):
            fz = z0 + (fl + 0.5) * fh; is_skylobby = (fl == floors // 2 and ti == 0)
            for side in range(4):
                for seg in range(5):
                    u = -w * 0.38 + w * 0.76 * (seg / 4)
                    if is_skylobby or rng.random() > 0.36:
                        target = w_bm if (is_skylobby or rng.random() > 0.54) else (d_bm if rng.random() > 0.45 else c_bm)
                        bh = fh * (0.64 if is_skylobby else rng.uniform(0.24, 0.52)); off = w * 0.5 - 0.075
                        if side == 0: m = Matrix.Translation((u, -off, fz)) @ Matrix.Diagonal((w * 0.15, 0.02, bh, 1.0))
                        elif side == 1: m = Matrix.Translation((u, off, fz)) @ Matrix.Diagonal((w * 0.15, 0.02, bh, 1.0))
                        elif side == 2: m = Matrix.Translation((-off, u, fz)) @ Matrix.Diagonal((0.02, w * 0.15, bh, 1.0))
                        else: m = Matrix.Translation((off, u, fz)) @ Matrix.Diagonal((0.02, w * 0.15, bh, 1.0))
                        bmesh.ops.create_cube(target, size=1.0, matrix=m)
            bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((0, 0, z0 + fl * fh)) @ Matrix.Diagonal((w + 0.056, w + 0.056, 0.036, 1.0)))
        _box(f"Glass{ti}", w, w, th, (0, 0, z0 + th / 2), mats["glass_arch_v5"], col, sharp=False)
        n_m = 11 - ti * 2
        for k in range(n_m):
            t = -w / 2 + w * (k / (n_m - 1))
            for s in (-w / 2 - 0.028, w / 2 + 0.028):
                bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((t, s, z0 + th / 2)) @ Matrix.Diagonal((0.022, 0.068, th, 1.0)))
                bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((s, t, z0 + th / 2)) @ Matrix.Diagonal((0.068, 0.022, th, 1.0)))
        bmesh.ops.create_cube(mull_bm, size=1.0, matrix=Matrix.Translation((0, 0, z0 + th + 0.035)) @ Matrix.Diagonal((w + 0.10, w + 0.10, 0.08, 1.0)))
    for nm, bmo, mt in (("Mullions", mull_bm, mats["titanium_v5"]), ("OffWarm", w_bm, mats["office_warm_v5"]), ("OffDim", d_bm, mats["office_amber_dim"]), ("OffCool", c_bm, mats["office_cool_v5"])):
        me = bpy.data.meshes.new(nm); bmo.to_mesh(me); bmo.free()
        o = bpy.data.objects.new(nm, me); o.data.materials.append(mt)
        if nm == "Mullions": cm.add_sharp_cad_normals(o, 32.0)
        _link(o, col)
    for sz in (6.78, 6.92, 7.06): _ring(f"CrownL{sz}", 0.56, 0.50, 0.04, (0, 0, sz), mats["brushed_steel_v5"], col, segs=4, rot=(0, 0, math.pi / 4))
    _box("Pent", 0.72, 0.72, 0.36, (0, 0, 6.92), mats["gunmetal_v5"], col, bevel=0.015)
    for cx in (-0.19, 0.19):
        _cyl(f"CoolT{cx}", 0.145, 0.14, (cx, 0.19, 7.16), mats["brushed_steel_v5"], col, segs=24)
        _cyl(f"CoolB{cx}", 0.11, 0.02, (cx, 0.19, 7.235), mats["rubber_v5"], col, segs=18)
    for sx in (-0.34, 0.34):
        _box(f"BMUCw_{sx}", 0.14, 0.16, 0.10, (sx, -0.10, 7.16), mats["gunmetal_v5"], col, bevel=0.008)
        _rod(f"BMU_{sx}", (sx, -0.14, 7.16), (sx * 1.55, -0.56, 7.50), 0.020, 0.012, mats["safety_yellow"], col, segs=8)
        _rod(f"BMUCab_{sx}", (sx * 1.55, -0.56, 7.50), (sx * 1.55, -0.56, 6.20), 0.006, 0.006, mats["chrome_mirror"], col, segs=6)
    _cyl("Spire", 0.056, 2.15, (0, 0, 8.16), mats["brushed_steel_v5"], col, r_top=0.014, segs=18)
    for rz in (7.45, 8.10, 8.75): _ring(f"SpR{rz}", 0.058, 0.032, 0.025, (0, 0, rz), mats["led_red_v5"], col, segs=16)
    _sphere("Beacon", 0.056, (0, 0, 9.26), mats["led_red_v5"], col, segs=14, rings=10)
    return ((8.8, -10.2, 5.10), (0, 0, 4.35), 31.0), "golden_ext", 7.1, -0.28


def build_x02c_v5(mats, col):
    _cyl("Floor", 28.0, 0.08, (0, 0, -0.04), mats["cleanroom_floor_tile"], col, segs=64, sharp=False)
    _cleanroom_backdrop(mats, col, dist=9.6, with_window=True)
    _ring("HazardChevron", 3.68, 3.36, 0.020, (0, 0, 0.010), mats["hazard_chevron_mat"], col, segs=96, sharp=False)
    for k in range(16):
        a = k * math.tau / 16; px, py = 3.52 * math.cos(a), 3.52 * math.sin(a)
        _cyl(f"St_{k}", 0.026, 0.68, (px, py, 0.34), mats["brushed_steel_v5"], col, segs=12, bevel=0.004)
        _cyl(f"StBase_{k}", 0.068, 0.025, (px, py, 0.012), mats["gunmetal_v5"], col, segs=16)
    _ring("RailTop", 3.52, 3.48, 0.034, (0, 0, 0.66), mats["chrome_mirror"], col, segs=72)
    _ring("RailMid", 3.52, 3.495, 0.018, (0, 0, 0.36), mats["chrome_mirror"], col, segs=72)

    _cyl("SignPost", 0.028, 0.88, (2.25, -2.75, 0.44), mats["gunmetal_v5"], col, segs=12)
    s_rot = (math.radians(-22.0), 0, math.radians(42.0))
    s_fwd = Vector((math.sin(math.radians(42.0)) * math.cos(math.radians(22.0)), -math.cos(math.radians(42.0)) * math.cos(math.radians(22.0)), math.sin(math.radians(22.0))))
    _box("SignBack", 0.78, 0.03, 0.49, (2.25, -2.75, 0.90), mats["gunmetal_v5"], col, rot=s_rot, bevel=0.008)
    _uv_quad_front("SignFace", 0.74, 0.46, (2.25 + s_fwd.x * 0.018, -2.75 + s_fwd.y * 0.018, 0.90 + s_fwd.z * 0.018), s_rot, mats["placard_mag_mat"], col)

    _cyl("BasePlinth", 3.00, 0.22, (0, 0, 0.11), mats["gunmetal_v5"], col, segs=64, bevel=0.028)
    bolts = []
    for i in range(8):
        a = i * math.tau / 8; px, py = 2.08 * math.cos(a), 2.08 * math.sin(a)
        _box(f"Leg{i}", 0.38, 0.30, 1.18, (px, py, 0.72), mats["inconel_heat_v5"], col, bevel=0.024, rot=(0, 0, a))
        _cyl(f"Jack{i}", 0.14, 0.08, (px, py, 0.25), mats["brass_lathe"], col, segs=16)
        for dx in (-0.18, 0.18):
            bolts.append(((px + dx * math.cos(a + math.pi / 2), py + dx * math.sin(a + math.pi / 2), 0.24), (0, 0, 0)))
    _hollow_hex_screws("BaseBolts", bolts, 0.038, 0.05, mats["chrome_mirror"], mats["rubber_v5"], col)

    p_pts = [((1.62 + 0.18 * math.cos(5 * (i * math.tau / 160))) * math.cos(i * math.tau / 160),
              (1.62 + 0.18 * math.cos(5 * (i * math.tau / 160))) * math.sin(i * math.tau / 160),
              1.58 + 0.26 * math.sin(5 * (i * math.tau / 160))) for i in range(160)]
    _tube("PlasmaInner", p_pts, 0.185, mats["plasma_core_v5"], col, segs=22, closed=True)
    _tube("PlasmaOuter", p_pts, 0.31, mats["plasma_halo_v5"], col, segs=22, closed=True)

    for h_idx in range(2):
        phase = h_idx * math.pi; h_pts = []
        for i in range(180):
            u = i * math.tau / 180; th = 5 * u + phase
            rr = 1.62 + 0.18 * math.cos(5 * u) + 0.56 * math.cos(th); zz = 1.58 + 0.26 * math.sin(5 * u) + 0.56 * math.sin(th)
            h_pts.append((rr * math.cos(u), rr * math.sin(u), zz))
        _tube(f"HelixCu{h_idx}", h_pts, 0.125, mats["copper_wound"], col, segs=20, closed=True)
        for k in range(0, 180, 9):
            p = Vector(h_pts[k]); nxt = Vector(h_pts[(k + 1) % 180])
            rot = (nxt - p).normalized().to_track_quat("Z", "Y").to_euler()
            _ring(f"Collar_{h_idx}_{k}", 0.172, 0.122, 0.09, p, mats["inconel_heat_v5"], col, segs=28, rot=rot, bevel=0.008)
            _ring(f"Insul_{h_idx}_{k}", 0.135, 0.120, 0.12, p, mats["porcelain_insul"], col, segs=20, rot=rot)

    fb = []
    for i in range(10):
        a = i * math.tau / 10 + 0.15
        for bi in range(6):
            rad_p = 2.40 + bi * 0.068
            _ring(f"Bellow_{i}_{bi}", 0.225 if bi % 2 == 0 else 0.172, 0.14, 0.042, (rad_p * math.cos(a), rad_p * math.sin(a), 1.58), mats["brushed_steel_v5"], col, segs=28, rot=(0, math.pi / 2, a))
        _ring(f"CuGask{i}", 0.275, 0.15, 0.015, (2.86 * math.cos(a), 2.86 * math.sin(a), 1.58), mats["copper_fin"], col, segs=32, rot=(0, math.pi / 2, a))
        _ring(f"Flng{i}", 0.278, 0.142, 0.065, (2.91 * math.cos(a), 2.91 * math.sin(a), 1.58), mats["titanium_v5"], col, segs=36, rot=(0, math.pi / 2, a), bevel=0.008)
        _cyl(f"Quartz{i}", 0.14, 0.02, (2.93 * math.cos(a), 2.93 * math.sin(a), 1.58), mats["glass_clear_v5"], col, segs=24, rot=(0, math.pi / 2, a), sharp=False)
        for bj in range(8):
            ba = bj * math.tau / 8; bv = Vector((0, 0.215 * math.cos(ba), 0.215 * math.sin(ba))); bv.rotate(Euler((0, 0, a)))
            fb.append(((2.96 * math.cos(a) + bv.x, 2.96 * math.sin(a) + bv.y, 1.58 + bv.z), (0, math.pi / 2, a)))
        if i % 2 == 0:
            _tube(f"CoolJmp{i}", [(2.76 * math.cos(a), 2.76 * math.sin(a), 1.38), (3.06 * math.cos(a), 3.06 * math.sin(a), 0.90), (2.56 * math.cos(a), 2.56 * math.sin(a), 0.22)], 0.042, mats["braid_hose_v5"], col, segs=14)
            _ring(f"ValveW{i}", 0.078, 0.058, 0.020, (3.13 * math.cos(a), 3.13 * math.sin(a), 0.90), mats["red_anodized"], col, segs=18, rot=(0, math.pi / 2, a))
    _hollow_hex_screws("FlangeBolts", fb, 0.022, 0.036, mats["chrome_mirror"], mats["rubber_v5"], col)
    _cyl("CenterCol", 0.52, 2.70, (0, 0, 1.46), mats["titanium_v5"], col, bevel=0.03, segs=44)
    _ring("TopMan", 0.76, 0.48, 0.16, (0, 0, 2.82), mats["brushed_steel_v5"], col, segs=48, bevel=0.016)
    _ring("GantryRing", 3.20, 2.95, 0.14, (0, 0, 4.15), mats["gunmetal_v5"], col, segs=64)
    return ((5.85, -6.55, 3.65), (0.15, -0.20, 1.38), 38.0), "dark_studio", 5.6, 0.05


def build_x11b_v5(mats, col):
    _cyl("Floor", 28.0, 0.08, (0, 0, -0.28), mats["cleanroom_floor_tile"], col, segs=48, sharp=False)
    _cleanroom_backdrop(mats, col, dist=10.5, with_window=False)
    # Starrett-style black/quartz/mica speckled granite metrology surface plate!
    _box("Granite", 5.8, 5.8, 0.24, (0, 0, -0.12), mats["granite_starrett_v5"], col, bevel=0.034, segs=3)
    _box("CalBase", 2.96, 0.34, 0.016, (-0.15, -2.52, 0.008), mats["brass_lathe"], col, bevel=0.003)
    _uv_flat_top("CalScale", 2.94, 0.33, (-0.15, -2.52, 0.017), (0, 0, 0), mats["brass_ruler_mat"], col)
    _hex_wrench_prop("MacroKey", (-2.12, -2.15, 0.022), 0.38, mats["chrome_mirror"], col)
    # Precision ground steel 1-2-3 metrology gauge block beside brass ruler!
    _box("Block123", 0.44, 0.24, 0.14, (1.88, -2.48, 0.07), mats["brushed_steel_v5"], col, bevel=0.010, rot=(0, 0, -0.22))
    _box("RedBump", 0.42, 0.42, 0.09, (2.68, -2.68, 0.04), mats["red_anodized"], col, bevel=0.016)

    _ring("HLow", 2.24, 1.72, 0.56, (0, 0, 0.28), mats["gunmetal_v5"], col, segs=64, bevel=0.020)
    for k in range(4):
        a = k * math.tau / 4 + math.pi / 4
        _box(f"Ear{k}", 0.56, 0.46, 0.18, (2.34 * math.cos(a), 2.34 * math.sin(a), 0.09), mats["gunmetal_v5"], col, bevel=0.016, rot=(0, 0, a))
    _ring("Gasket", 2.25, 1.72, 0.040, (0, 0, 0.578), mats["rubber_v5"], col, segs=64)
    _ring("HHi", 1.98, 1.54, 0.56, (0, 0, 0.88), mats["anodized_navy_v5"], col, segs=64, bevel=0.020)

    pa = math.radians(-68.0); pfwd = Vector((math.cos(pa), math.sin(pa), 0)); px, py = pfwd.x * 2.255, pfwd.y * 2.255
    p_rot = (0, 0, math.radians(22.0))
    _box("PlateBack", 0.88, 0.03, 0.42, (px, py, 0.30), mats["titanium_v5"], col, rot=p_rot, bevel=0.006)
    _uv_quad_front("SerialPlate", 0.84, 0.39, (px + pfwd.x * 0.018, py + pfwd.y * 0.018, 0.30), p_rot, mats["plate_gbx_mat"], col)

    for k in range(24):
        a = k * math.tau / 24
        if abs(math.sin(a) + 1.0) < 0.08: continue
        _box(f"FinH_{k}", 0.06, 0.12, 0.42, (1.98 * math.cos(a), 1.98 * math.sin(a), 0.88), mats["anodized_navy_v5"], col, bevel=0.008, rot=(0, 0, a))

    bolts = [((2.11 * math.cos(k * math.tau / 16), 2.11 * math.sin(k * math.tau / 16), 0.618), (0, 0, 0)) for k in range(16)]
    bolts += [((1.77 * math.cos(k * math.tau / 12), 1.77 * math.sin(k * math.tau / 12), 1.19), (0, 0, 0)) for k in range(12)]
    _hollow_hex_screws("CaseScrews", bolts, 0.052, 0.050, mats["chrome_mirror"], mats["rubber_v5"], col)

    _gear("Sun", 18, 0.56, 0.43, 0.16, 1.24, (0, 0, 0.64), mats["brass_lathe"], col)
    _cyl("Shaft", 0.25, 1.70, (0, 0, 0.84), mats["brushed_steel_v5"], col, bevel=0.02, segs=40)
    _box("Key", 0.068, 0.12, 0.36, (0, 0.24, 1.48), mats["gunmetal_v5"], col, bevel=0.005)
    for i in range(4):
        a = i * math.tau / 4; _gear(f"PL{i}", 14, 0.48, 0.36, 0.12, 0.48, (1.04 * math.cos(a), 1.04 * math.sin(a), 0.30), mats["titanium_v5"], col)
    for i in range(5):
        a = i * math.tau / 5 + 0.18; px2, py2 = 0.99 * math.cos(a), 0.99 * math.sin(a)
        _gear(f"PH{i}", 14, 0.43, 0.32, 0.14, 0.48, (px2, py2, 0.92), mats["brushed_steel_v5"], col)
        _cyl(f"Pin{i}", 0.12, 0.58, (px2, py2, 0.96), mats["brass_lathe"], col, bevel=0.012, segs=24)
        _ring(f"CClip{i}", 0.135, 0.092, 0.020, (px2, py2, 1.255), mats["gunmetal_v5"], col, segs=20)

    _ring("RaceOut", 0.53, 0.46, 0.15, (0, 0, 1.27), mats["gunmetal_v5"], col, segs=56, bevel=0.008)
    _ring("RaceIn", 0.32, 0.25, 0.15, (0, 0, 1.27), mats["gunmetal_v5"], col, segs=56, bevel=0.008)
    _ring("BrassCage", 0.415, 0.365, 0.036, (0, 0, 1.32), mats["brass_lathe"], col, segs=56)
    for k in range(16):
        a = k * math.tau / 16
        _sphere(f"Ball{k}", 0.060, (0.39 * math.cos(a), 0.39 * math.sin(a), 1.265), mats["chrome_mirror"], col, segs=20, rings=14)
        am = a + math.pi / 16; _cyl(f"CageRiv{k}", 0.013, 0.024, (0.39 * math.cos(am), 0.39 * math.sin(am), 1.34), mats["chrome_mirror"], col, segs=10)

    ga = math.radians(-42.0); ca, sa = math.cos(ga), math.sin(ga)
    _tube("OilPipe", [(1.98 * ca, 1.98 * sa, 0.30), (2.28 * ca, 2.28 * sa, 0.30), (2.38 * ca, 2.38 * sa, 0.36),
                      (2.40 * ca, 2.40 * sa, 0.60), (2.38 * ca, 2.38 * sa, 0.84),
                      (2.28 * ca, 2.28 * sa, 0.90), (1.98 * ca, 1.98 * sa, 0.90)], 0.056, mats["copper_fin"], col, segs=20)
    _cyl("NutLow", 0.098, 0.085, (2.22 * ca, 2.22 * sa, 0.30), mats["brass_lathe"], col, segs=6, rot=(0, math.pi / 2, ga))
    _cyl("NutHi", 0.098, 0.085, (2.22 * ca, 2.22 * sa, 0.90), mats["brass_lathe"], col, segs=6, rot=(0, math.pi / 2, ga))
    _cyl("SightBezel", 0.092, 0.14, (2.39 * ca, 2.39 * sa, 0.60), mats["chrome_mirror"], col, segs=24)
    _cyl("SightOil", 0.068, 0.10, (2.40 * ca, 2.40 * sa, 0.59), mats["oil_amber"], col, segs=20, sharp=False)

    gx, gy, gz = 2.40 * ca, 2.40 * sa, 1.28; g_rot = (0, 0, math.radians(38.0))
    fwd = Vector((math.sin(math.radians(38.0)), -math.cos(math.radians(38.0)), 0))
    _cyl("GaugeStem", 0.044, 0.24, (gx, gy, 1.00), mats["brass_lathe"], col, segs=16)
    _cyl("GaugeBody", 0.27, 0.11, (gx, gy, gz), mats["chrome_mirror"], col, segs=40, rot=(math.pi / 2, 0, math.radians(38.0)), bevel=0.014)
    _uv_disc_front("GaugeDial", 0.228, (gx + fwd.x * 0.056, gy + fwd.y * 0.056, gz), g_rot, mats["gauge_dial_mat"], col, segs=48)
    _ring("GaugeBezel", 0.275, 0.225, 0.045, (gx + fwd.x * 0.052, gy + fwd.y * 0.052, gz), mats["brushed_steel_v5"], col, segs=48, rot=(math.pi / 2, 0, math.radians(38.0)), bevel=0.006)
    _cyl("GaugeGlass", 0.228, 0.012, (gx + fwd.x * 0.068, gy + fwd.y * 0.068, gz), mats["glass_clear_v5"], col, segs=36, rot=(math.pi / 2, 0, math.radians(38.0)), sharp=False)
    return ((4.15, -4.75, 3.45), (0.05, -0.35, 0.62), 44.0), "light_studio", 5.6, 0.05


def setup_v5_render(cam_t, hdri_style, fstop=5.6, exposure=0.0, rx=1152, ry=768, samples=64):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.016; sc.cycles.samples = samples
    sc.cycles.max_bounces = 6; sc.cycles.diffuse_bounces = 3; sc.cycles.glossy_bounces = 3; sc.cycles.transmission_bounces = 5
    sc.render.resolution_x = rx; sc.render.resolution_y = ry
    sc.render.film_transparent = False; sc.render.image_settings.file_format = "PNG"; sc.render.threads_mode = "AUTO"
    try:
        sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
    except Exception: sc.view_settings.view_transform = "Filmic"
    sc.view_settings.exposure = exposure
    cm.build_v5_hdri_world(hdri_style)
    cm.setup_v5_compositor(glare_threshold=1.8, glare_mix=-0.72, use_mist=(hdri_style == "golden_ext"))

    def area(name, loc, tgt, energy, size, col):
        ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(name, ld); lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    if hdri_style == "golden_ext":
        area("SkyBounce", (10, -7, 10), (0, 0, 1.8), 115, 9.0, (0.72, 0.85, 1.0))
    else:
        area("SoftKey", (-4.8, -4.4, 5.8), (0, 0, 1.0), 420, 3.2, (1.0, 0.96, 0.90))
        area("CoolFill", (5.8, -3.2, 3.4), (0, 0, 1.0), 130, 4.6, (0.64, 0.83, 1.0))
        area("CrispRim", (2.6, 5.8, 4.4), (0, 0, 1.0), 380, 2.2, (0.86, 0.94, 1.0))

    loc, tgt, lens = cam_t
    cd = bpy.data.cameras.new("Cam"); cd.lens = lens
    cd.dof.use_dof = True; cd.dof.focus_distance = (Vector(tgt) - Vector(loc)).length; cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new("Cam", cd); co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co); sc.camera = co


HEROES_V5 = [
    ("S01C", "SEC-00027", "Edge NPU (Braided SFP+ Fiber + 36 Fins + PCB + Serial Plate + Ruler)", build_s01c_v5),
    ("W07B", "SEC-0550002", "Air-Bridge (Lit Skyline + Basalt Pavers + Clouds + Mist + Rivets)", build_w07b_v5),
    ("W11A", "SEC-0850001", "White Oak (21K Lobed Leaves + Bark PBR + Moss Humus + Forest Ridge)", build_w11a_v5),
    ("W21A", "SEC-1600001", "Supertall (Lit Skyline + Basalt Pavers + Clouds + Courtyard Trees)", build_w21a_v5),
    ("X02C", "SEC-2578128", "Stellarator (Clean-Room Bay + Control Window + Braided Cryo Hoses)", build_x02c_v5),
    ("X11B", "SEC-3281252", "Gearbox (Lab Bay + Starrett Granite + 1-2-3 Block + BAR Gauge + Plate)", build_x11b_v5),
]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--rx", type=int, default=1152)
    ap.add_argument("--ry", type=int, default=768)
    args = ap.parse_args(argv)
    wanted = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None
    for d in (BLEND_DIR, GLB_DIR, RAW_DIR): d.mkdir(parents=True, exist_ok=True)
    tex_paths = {
        "gauge_dial": TEX_DIR / "gauge_dial_bar.png",
        "plate_npu": TEX_DIR / "plate_npu_s01c.png",
        "plate_gbx": TEX_DIR / "plate_gbx_x11b.png",
        "brass_ruler": TEX_DIR / "brass_ruler_mm.png",
        "pcb_silk": TEX_DIR / "pcb_silkscreen_s01c.png",
        "hazard_stripe": TEX_DIR / "hazard_chevron.png",
        "placard_mag": TEX_DIR / "placard_stellarator.png",
        "skyline_facade": TEX_DIR / "skyline_facade.png",
        "skyline_emit": TEX_DIR / "skyline_facade_emit.png",
        "oak_bark_albedo": TEX_DIR / "oak_bark_albedo.png",
        "oak_bark_bump": TEX_DIR / "oak_bark_bump.png",
        "stone_paver_albedo": TEX_DIR / "stone_paver_albedo.png",
        "stone_paver_bump": TEX_DIR / "stone_paver_bump.png",
        "granite_speckle": TEX_DIR / "granite_speckle.png",
        "braid_weave": TEX_DIR / "braid_weave_bump.png",
        "cleanroom_wall": TEX_DIR / "cleanroom_panel.png",
    }
    man_p = OUT / "v5_manifest.json"
    existing = {r["code"]: r for r in json.loads(man_p.read_text())} if man_p.exists() else {}

    for code, sid, label, fn in HEROES_V5:
        if wanted and code not in wanted: continue
        t0 = time.perf_counter()
        clear()
        mats = cm.LazyMaterialLibrary(tex_paths, pack_images=True)
        col = bpy.data.collections.new(f"{sid}_{code}_V5")
        bpy.context.scene.collection.children.link(col)
        cam_t, hdri, fstop, exp_ev = fn(mats, col)
        try:
            col.asset_mark(); col.asset_data.description = f"{sid} ({code} Cinema v5): {label}"
        except Exception: pass
        t_build = time.perf_counter() - t0

        # Save BOTH packed standalone AND shared-library un-packed .blend sizes!
        blend_p = BLEND_DIR / f"{sid}_{code}_V5.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_p), compress=True)
        blend_kb = round(blend_p.stat().st_size / 1024, 1)

        # Measure real linked (unpacked) .blend size for accurate 5M Drive projection!
        try:
            for im in list(bpy.data.images):
                if im.packed_file: im.unpack(method="REMOVE")
        except Exception: pass
        blend_lk = BLEND_DIR / f"{sid}_{code}_V5_SHARED.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_lk), compress=True)
        blend_shared_kb = round(blend_lk.stat().st_size / 1024, 1)
        blend_lk.unlink(missing_ok=True)
        # Re-open packed file for clean Cycles render
        bpy.ops.wm.open_mainfile(filepath=str(blend_p))

        setup_v5_render(cam_t, hdri, fstop=fstop, exposure=exp_ev, rx=args.rx, ry=args.ry, samples=args.samples)
        raw_p = RAW_DIR / f"{sid}_{code}_V5.png"
        t2 = time.perf_counter()
        bpy.context.scene.render.filepath = str(raw_p)
        bpy.ops.render.render(write_still=True)
        t_rnd = time.perf_counter() - t2

        for nm in ("Floor", "Plaza", "Stage", "LabBackY", "LabBackX", "CtrlFrame", "CtrlGlow"):
            o = bpy.data.objects.get(nm)
            if o: bpy.data.objects.remove(o, do_unlink=True)
        glb_p = GLB_DIR / f"{sid}_{code}_V5.glb"
        t1 = time.perf_counter()
        gi = glb_exp._export_scene_to_glb(f"{code}_V5", glb_p)
        t_glb = time.perf_counter() - t1

        rec = {
            "code": code, "sid": sid, "label": label, "hdri": hdri,
            "tris": gi["tris"], "verts": gi["verts"], "materials": gi["materials"],
            "blend_kb": blend_kb, "blend_shared_kb": blend_shared_kb,
            "glb_kb": round(glb_p.stat().st_size / 1024, 1),
            "glb_sha256": hashlib.sha256(glb_p.read_bytes()).hexdigest()[:12],
            "build_s": round(t_build, 2), "glb_s": round(t_glb, 2), "render_s": round(t_rnd, 2),
            "blend_path": str(blend_p.relative_to(REPO)),
            "glb_path": str(glb_p.relative_to(REPO)),
            "raw_png": str(raw_p.relative_to(REPO)),
        }
        existing[code] = rec
        ordered = [existing[c] for c, _, _, _ in HEROES_V5 if c in existing]
        man_p.write_text(json.dumps(ordered, indent=2), encoding="utf-8")
        print(f"[CINEMA-V5] {code} {sid} | {gi['tris']:,} tris | packed={blend_kb}KB shared={blend_shared_kb}KB glb={rec['glb_kb']}KB | build={rec['build_s']}s rnd={rec['render_s']}s", flush=True)

    print("[CINEMA-V5] WAVE COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
