#!/usr/bin/env python3
"""Multi-Topology Native Blender 4.0 Mesh Test Factory (18 Real Unique .blend + .glb + Cycles Renders).

Builds 6 hero families x 3 genuinely structurally different Blender 4.0 topologies = 18 assets:
  S01: 8-fin Navy Cube | 12-fin Ti-6Al-4V RISC-V | 18-fin Dual-Heatpipe Edge NPU
  W07: 6-bay eVTOL Skyway | 10-bay Magnetic Ring Bridge | 12-bay Enclosed Boarding Tube
  W11: Broadleaf White Oak | Alpine Ponderosa Pine | Coastal Redwood Spire
  W21: Stepped Glass Supertall | Biophilic Terrace High-Rise | Mass-Timber Office Tower
  X02: 12-Coil D-T Tokamak | 8-Coil Spherical Torus | Twisted Helical Stellarator
  X11: 3-Planet Epicyclic | Dual-Stage 4+5 Planet | Strain-Wave Harmonic Flexspline

Run via Blender 4.0 headless:
  blender --background --python-exit-code 1 --python scripts/world_5m/run_blender_mesh_test.py
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import struct
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parent.parent.parent
OUT = REPO / "media" / "blender_5m_test"
BLEND_DIR = OUT / "blend"
GLB_DIR = OUT / "glb"
RAW_DIR = OUT / "raw"

sys.path.insert(0, str(REPO / "scripts" / "world_5m"))
import export_all_glbs as glb_exp


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr(name, color, metallic=0.0, roughness=0.45, emission=None, em_strength=0.0, alpha=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, alpha)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if alpha < 0.99:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "blend_method"):
            m.blend_method = "BLEND"
    if emission and em_strength > 0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = em_strength
    return m


def _link(obj, col):
    col.objects.link(obj)
    return obj


def _box(name, sx, sy, sz, loc, mat, col, bevel=0.0, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(mat)
    return _link(o, col)


def _cyl(name, r, h, loc, mat, col, r_top=None, segs=24, rot=(0, 0, 0), smooth=True):
    bm = bmesh.new()
    rt = r if r_top is None else r_top
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=rt, depth=h)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = rot
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _ring(name, R, r_in, h, loc, mat, col, segs=36, rot=(0, 0, 0)):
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
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(mat)
    return _link(o, col)


def _torus(name, R, r, loc, mat, col, su=44, sv=18, rot=(0, 0, 0)):
    bm = bmesh.new()
    rings = []
    for iu in range(su):
        u = iu * math.tau / su
        cu, su_ = math.cos(u), math.sin(u)
        ring = []
        for iv in range(sv):
            v = iv * math.tau / sv
            cv, sv_ = math.cos(v), math.sin(v)
            ring.append(bm.verts.new(((R + r * cv) * cu, (R + r * cv) * su_, r * sv_)))
        rings.append(ring)
    for iu in range(su):
        in_ = (iu + 1) % su
        for iv in range(sv):
            ivn = (iv + 1) % sv
            bm.faces.new((rings[iu][iv], rings[in_][iv], rings[in_][ivn], rings[iu][ivn]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = rot
    for p in me.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


def _sphere(name, r, loc, mat, col, subdiv=2, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc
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
        for da, rr in ((0.0, r_in), (step * 0.16, r_out), (step * 0.44, r_out), (step * 0.60, r_in)):
            pts.append((rr * math.cos(a + da), rr * math.sin(a + da)))
    n = len(pts)
    bv_top = [bm.verts.new((x, y, h / 2)) for x, y in pts]
    bv_bot = [bm.verts.new((x, y, -h / 2)) for x, y in pts]
    in_top = [bm.verts.new((r_bore * math.cos(i * math.tau / n), r_bore * math.sin(i * math.tau / n), h / 2)) for i in range(n)]
    in_bot = [bm.verts.new((r_bore * math.cos(i * math.tau / n), r_bore * math.sin(i * math.tau / n), -h / 2)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bv_bot[i], bv_bot[j], bv_top[j], bv_top[i]))
        bm.faces.new((in_top[i], in_top[j], in_bot[j], in_bot[i]))
        bm.faces.new((in_top[i], bv_top[i], bv_top[j], in_top[j]))
        bm.faces.new((bv_bot[i], in_bot[i], in_bot[j], bv_bot[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(mat)
    return _link(o, col)


def _tube_along(name, pts, radius, mat, col, segs=12, closed=False):
    bm = bmesh.new()
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        p_vec = Vector(p)
        nxt = Vector(pts[(i + 1) % n]) if closed or i < n - 1 else p_vec + (p_vec - Vector(pts[i - 1]))
        prv = Vector(pts[(i - 1) % n]) if closed or i > 0 else p_vec - (nxt - p_vec)
        tang = (nxt - prv).normalized()
        up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
        u = tang.cross(up).normalized()
        v = tang.cross(u).normalized()
        ring = [bm.verts.new(p_vec + (u * math.cos(k * math.tau / segs) + v * math.sin(k * math.tau / segs)) * radius) for k in range(segs)]
        rings.append(ring)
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
    for poly in me.polygons:
        poly.use_smooth = True
    o.data.materials.append(mat)
    return _link(o, col)


# ================= 6 FAMILIES x 3 DISTINCT TOPOLOGIES =================

def build_variant(spec: dict, col):
    fid, v = spec["fid"], spec["variant"]

    if fid == "S01":
        if v == "A":
            m_body = make_pbr("S01A_Navy", (0.08, 0.17, 0.32), 0.72, 0.30)
            m_trim = make_pbr("S01A_Brass", (0.86, 0.68, 0.30), 0.92, 0.24)
            m_glow = make_pbr("S01A_GoldLED", (0.95, 0.74, 0.28), 0.2, 0.25, (0.95, 0.72, 0.24), 2.8)
            h, n_fins = 1.05, 8
        elif v == "B":
            m_body = make_pbr("S01B_Ti", (0.58, 0.63, 0.69), 0.92, 0.26)
            m_trim = make_pbr("S01B_Navy", (0.09, 0.22, 0.42), 0.65, 0.34)
            m_glow = make_pbr("S01B_CyanLED", (0.28, 0.85, 0.96), 0.1, 0.2, (0.28, 0.85, 0.96), 3.4)
            h, n_fins = 1.32, 12
        else:
            m_body = make_pbr("S01C_Gunmetal", (0.14, 0.16, 0.19), 0.85, 0.28)
            m_trim = make_pbr("S01C_Copper", (0.84, 0.44, 0.25), 0.94, 0.22)
            m_glow = make_pbr("S01C_AmberLED", (1.0, 0.56, 0.16), 0.1, 0.2, (1.0, 0.52, 0.14), 3.6)
            h, n_fins = 1.65, 18
        m_dark = make_pbr("S01_Dark", (0.06, 0.08, 0.11), 0.6, 0.42)
        _box("Base", 2.15, 2.15, 0.16, (0, 0, 0.08), m_dark, col, bevel=0.03)
        _box("Chassis", 1.92, 1.92, h, (0, 0, 0.16 + h / 2), m_body, col, bevel=0.08)
        for i in range(n_fins):
            t = -0.78 + 1.56 * (i / max(1, n_fins - 1))
            _box(f"FinY{i}", 2.08, 0.04, h * 0.72, (0, t, 0.16 + h / 2), m_trim, col)
            _box(f"FinX{i}", 0.04, 2.08, h * 0.72, (t, 0, 0.16 + h / 2), m_trim, col)
        _ring("CrownRing", 0.66, 0.48, 0.10, (0, 0, 0.16 + h + 0.05), m_glow, col, segs=40)
        _cyl("CoreCap", 0.42, 0.14, (0, 0, 0.16 + h + 0.06), m_dark, col, segs=32)
        for k in range(4 if v == "A" else (8 if v == "B" else 12)):
            a = k * math.tau / (4 if v == "A" else (8 if v == "B" else 12))
            _cyl(f"Bolt{k}", 0.06, 0.08, (0.82 * math.cos(a), 0.82 * math.sin(a), 0.16 + h + 0.03), m_trim, col, segs=6)
        if v == "B":
            for sx in (-0.82, 0.82):
                _cyl(f"Ant{sx}", 0.04, 0.68, (sx, 0.82, 0.16 + h + 0.34), m_trim, col, segs=12)
        if v == "C":
            for sx in (-0.55, 0.55):
                _tube_along(f"Pipe{sx}", [(sx, -0.95, 0.45), (sx, -1.16, 0.85), (sx, -1.16, 0.16 + h - 0.15), (sx, -0.65, 0.16 + h + 0.18)], 0.075, m_trim, col, segs=14)
        cam = ((3.9, -4.1, 3.05), (0, 0, 0.16 + h * 0.52), 40.0)
        return cam, "light"

    elif fid == "W07":
        if v == "A":
            m_truss = make_pbr("W07A_Ti", (0.64, 0.69, 0.74), 0.88, 0.28)
            m_glow = make_pbr("W07A_Cyan", (0.20, 0.86, 0.96), 0.1, 0.2, (0.20, 0.86, 0.96), 3.2)
            span, bays, pylons, rings = 6.2, 6, 2, 3
        elif v == "B":
            m_truss = make_pbr("W07B_Dark", (0.16, 0.22, 0.30), 0.78, 0.32)
            m_glow = make_pbr("W07B_Amber", (1.0, 0.68, 0.20), 0.1, 0.2, (1.0, 0.68, 0.20), 3.4)
            span, bays, pylons, rings = 7.4, 10, 3, 6
        else:
            m_truss = make_pbr("W07C_Alu", (0.78, 0.82, 0.86), 0.82, 0.24)
            m_glow = make_pbr("W07C_Green", (0.22, 0.92, 0.60), 0.1, 0.2, (0.22, 0.92, 0.60), 3.2)
            span, bays, pylons, rings = 7.8, 12, 4, 4
        m_conc = make_pbr("W07_Conc", (0.48, 0.51, 0.55), 0.0, 0.78)
        m_glass = make_pbr("W07_Glass", (0.38, 0.68, 0.88), 0.15, 0.12, alpha=0.45)
        deck_z = 2.0
        _box("Deck", span, 1.05, 0.16, (0, 0, deck_z), m_truss, col, bevel=0.02)
        for sy in (-0.52, 0.52):
            _box(f"Rail{sy}", span, 0.06, 0.10, (0, sy, deck_z + 0.12), m_glow, col)
        for i in range(pylons):
            px = -span * 0.38 + (span * 0.76) * (i / max(1, pylons - 1))
            _cyl(f"Py{i}", 0.22, deck_z, (px, 0, deck_z / 2), m_conc, col, r_top=0.17, segs=18)
            _box(f"PyBase{i}", 0.68, 0.82, 0.18, (px, 0, 0.09), m_conc, col, bevel=0.02)
        for i in range(rings):
            rx = -span * 0.42 + (span * 0.84) * (i / max(1, rings - 1))
            _ring(f"Halo{i}", 0.86 if v != "B" else 1.02, 0.74 if v != "B" else 0.88, 0.11, (rx, 0, deck_z + 0.62), m_truss, col, segs=36, rot=(0, math.pi / 2, 0))
            _ring(f"HaloGlow{i}", 0.76 if v != "B" else 0.90, 0.71 if v != "B" else 0.85, 0.06, (rx, 0, deck_z + 0.62), m_glow, col, segs=36, rot=(0, math.pi / 2, 0))
        if v == "A":
            for i in range(bays):
                bx = -span * 0.45 + (span * 0.9) * (i / max(1, bays - 1))
                _box(f"Tr{i}", 0.08, 1.12, 0.34, (bx, 0, deck_z - 0.22), m_truss, col)
        elif v == "B":
            arch_pts = [(x, 0, deck_z + 0.6 + 1.25 * math.cos(x / (span * 0.55))) for x in [(-span * 0.46 + span * 0.92 * i / 18) for i in range(19)]]
            _tube_along("ArchSpine", arch_pts, 0.12, m_truss, col, segs=12)
        else:
            # Enclosed glazed boarding tube + twin docking vestibules
            _cyl("Tube", 0.68, span * 0.94, (0, 0, deck_z + 0.65), m_glass, col, segs=24, rot=(0, math.pi / 2, 0))
            for sx in (-span * 0.47, span * 0.47):
                _box(f"Vest{sx}", 0.58, 1.48, 1.38, (sx, 0, deck_z + 0.65), m_truss, col, bevel=0.05)
        cam = ((6.8, -7.2, 4.4), (0, 0, 1.6), 38.0)
        return cam, "light"

    elif fid == "W11":
        m_bark_map = {
            "A": make_pbr("W11A_Oak", (0.28, 0.19, 0.12), 0.0, 0.88),
            "B": make_pbr("W11B_Pine", (0.25, 0.16, 0.10), 0.0, 0.90),
            "C": make_pbr("W11C_Redwood", (0.42, 0.18, 0.10), 0.0, 0.86),
        }
        m_leaf_map = {
            "A": make_pbr("W11A_Leaf", (0.14, 0.44, 0.18), 0.0, 0.68),
            "B": make_pbr("W11B_Leaf", (0.09, 0.30, 0.16), 0.0, 0.72),
            "C": make_pbr("W11C_Leaf", (0.22, 0.42, 0.14), 0.0, 0.66),
        }
        mb, ml = m_bark_map[v], m_leaf_map[v]
        m_turf = make_pbr("W11_Turf", (0.18, 0.34, 0.16), 0.0, 0.88)
        _cyl("SoilPad", 1.55, 0.12, (0, 0, 0.06), m_turf, col, segs=24)
        if v == "A":
            _cyl("Trunk", 0.32, 2.0, (0, 0, 1.05), mb, col, r_top=0.18, segs=16)
            rng = random.Random(101)
            for i in range(6):
                a = i * math.tau / 6
                bx, by = 0.85 * math.cos(a), 0.85 * math.sin(a)
                _tube_along(f"Br{i}", [(0, 0, 1.45), (bx * 0.55, by * 0.55, 2.1), (bx, by, 2.65)], 0.11, mb, col, segs=8)
                _sphere(f"Can{i}", 0.72 + rng.uniform(-0.1, 0.14), (bx, by, 2.85 + rng.uniform(-0.1, 0.2)), ml, col, subdiv=2, scale=(1.15, 1.15, 0.82))
            _sphere("CanTop", 1.02, (0, 0, 3.25), ml, col, subdiv=2, scale=(1.2, 1.2, 0.86))
            cam = ((5.2, -5.4, 3.6), (0, 0, 1.9), 38.0)
        elif v == "B":
            _cyl("Trunk", 0.24, 4.1, (0, 0, 2.05), mb, col, r_top=0.04, segs=14)
            for i in range(7):
                t = i / 6.0
                _cyl(f"Tier{i}", 1.55 * (1 - t * 0.72), 0.95 * (1 - t * 0.22), (0, 0, 1.25 + i * 0.48), ml, col, r_top=0.10, segs=18)
            cam = ((5.4, -5.6, 3.5), (0, 0, 2.2), 36.0)
        else:
            _cyl("Trunk", 0.48, 5.4, (0, 0, 2.7), mb, col, r_top=0.09, segs=18)
            for k in range(5):
                a = k * math.tau / 5
                _box(f"Root{k}", 0.65, 0.22, 0.95, (0.45 * math.cos(a), 0.45 * math.sin(a), 0.48), mb, col, rot=(0, 0.35, a))
            for i in range(10):
                t = i / 9.0
                _cyl(f"Wh{i}", 1.15 * (1 - t * 0.68), 0.56, (0, 0, 2.25 + i * 0.36), ml, col, r_top=0.16, segs=16)
            cam = ((6.2, -6.5, 4.2), (0, 0, 2.7), 34.0)
        return cam, "light"

    elif fid == "W21":
        if v == "A":
            m_gl = make_pbr("W21A_Glass", (0.16, 0.38, 0.62), 0.68, 0.14)
            m_fr = make_pbr("W21A_Frame", (0.72, 0.76, 0.82), 0.88, 0.28)
            _box("Podium", 2.2, 2.2, 0.55, (0, 0, 0.275), m_fr, col, bevel=0.02)
            _box("T1", 1.75, 1.75, 2.2, (0, 0, 1.65), m_gl, col)
            _box("T2", 1.32, 1.32, 1.7, (0, 0, 3.60), m_gl, col)
            _box("T3", 0.88, 0.88, 1.25, (0, 0, 5.08), m_gl, col)
            for z in (1.1, 1.65, 2.2, 2.75, 3.3, 3.85, 4.4, 4.95, 5.5):
                w = 1.79 if z < 2.8 else (1.36 if z < 4.5 else 0.92)
                _box(f"Band{z}", w, w, 0.06, (0, 0, z), m_fr, col)
            _cyl("Spire", 0.08, 1.65, (0, 0, 6.52), m_fr, col, r_top=0.015, segs=12)
            cam = ((6.8, -7.2, 5.2), (0, 0, 3.2), 34.0)
        elif v == "B":
            m_br = make_pbr("W21B_Bronze", (0.62, 0.44, 0.26), 0.82, 0.28)
            m_gl = make_pbr("W21B_Gl", (0.18, 0.30, 0.42), 0.65, 0.16)
            m_pl = make_pbr("W21B_Green", (0.16, 0.52, 0.22), 0.0, 0.72)
            for i in range(4):
                w = 2.05 - i * 0.28
                z = 0.6 + i * 1.25
                off = (0.12 if i % 2 == 0 else -0.12)
                _box(f"Core{i}", w, w, 1.15, (off, 0, z), m_gl, col, bevel=0.02)
                _box(f"Slab{i}", w + 0.34, w + 0.34, 0.12, (off, 0, z + 0.62), m_br, col, bevel=0.01)
                _box(f"Planter{i}", w + 0.28, w + 0.28, 0.09, (off, 0, z + 0.72), m_pl, col)
            cam = ((6.8, -7.0, 4.9), (0, 0, 2.7), 36.0)
        else:
            m_tm = make_pbr("W21C_Timber", (0.66, 0.46, 0.28), 0.0, 0.62)
            m_st = make_pbr("W21C_Stucco", (0.86, 0.83, 0.77), 0.0, 0.72)
            m_pv = make_pbr("W21C_Solar", (0.06, 0.14, 0.34), 0.6, 0.18)
            _box("Core", 1.65, 1.45, 4.6, (0, 0, 2.3), m_st, col, bevel=0.03)
            for i in range(5):
                x = -0.82 + 1.64 * (i / 4)
                _box(f"ColF{i}", 0.10, 0.14, 4.7, (x, -0.78, 2.35), m_tm, col)
                _box(f"ColB{i}", 0.10, 0.14, 4.7, (x, 0.78, 2.35), m_tm, col)
            for z in (0.9, 1.8, 2.7, 3.6, 4.5):
                _box(f"Beam{z}", 1.88, 1.68, 0.11, (0, 0, z), m_tm, col)
            _box("Canopy", 2.1, 1.85, 0.08, (0, 0, 4.95), m_pv, col, rot=(0.14, 0, 0))
            _ring("Helipad", 0.56, 0.46, 0.05, (0, 0, 4.64), m_tm, col, segs=32)
            cam = ((6.4, -6.8, 4.6), (0, 0, 2.5), 36.0)
        return cam, "light"

    elif fid == "X02":
        m_dark = make_pbr("X02_Cryo", (0.14, 0.18, 0.24), 0.82, 0.30)
        if v == "A":
            m_coil = make_pbr("X02A_Steel", (0.68, 0.72, 0.78), 0.90, 0.26)
            m_pl = make_pbr("X02A_Plasma", (0.92, 0.28, 0.95), 0.0, 0.2, (0.92, 0.28, 0.95), 4.0)
            _cyl("Base", 2.75, 0.22, (0, 0, 0.11), m_dark, col, segs=40)
            _cyl("Solenoid", 0.48, 2.5, (0, 0, 1.4), m_coil, col, segs=32)
            _torus("Plasma", 1.38, 0.34, (0, 0, 1.4), m_pl, col, su=48, sv=20)
            for i in range(12):
                a = i * math.tau / 12
                _torus(f"Coil{i}", 0.82, 0.10, (1.18 * math.cos(a), 1.18 * math.sin(a), 1.4), m_coil, col, su=28, sv=12, rot=(math.pi / 2, 0, a))
            for i in range(6):
                a = i * math.tau / 6
                _cyl(f"Port{i}", 0.18, 0.9, (2.35 * math.cos(a), 2.35 * math.sin(a), 1.4), m_dark, col, rot=(0, math.pi / 2, a), segs=16)
        elif v == "B":
            m_coil = make_pbr("X02B_Copper", (0.85, 0.47, 0.27), 0.94, 0.22)
            m_pl = make_pbr("X02B_Plasma", (0.18, 0.84, 1.0), 0.0, 0.2, (0.18, 0.84, 1.0), 4.2)
            _cyl("Base", 2.4, 0.22, (0, 0, 0.11), m_dark, col, segs=36)
            _cyl("CenterPost", 0.36, 3.1, (0, 0, 1.65), m_coil, col, segs=28)
            _torus("SphPlasma", 0.96, 0.56, (0, 0, 1.65), m_pl, col, su=48, sv=24)
            for i in range(8):
                a = i * math.tau / 8
                _torus(f"SCoil{i}", 1.05, 0.12, (0.72 * math.cos(a), 0.72 * math.sin(a), 1.65), m_coil, col, su=32, sv=12, rot=(math.pi / 2, 0, a))
        else:
            # Real twisted helical stellarator coils + plasma tube!
            m_coil = make_pbr("X02C_Inconel", (0.42, 0.46, 0.52), 0.90, 0.28)
            m_pl = make_pbr("X02C_Plasma", (1.0, 0.68, 0.18), 0.0, 0.2, (1.0, 0.64, 0.16), 4.2)
            _cyl("Base", 2.8, 0.22, (0, 0, 0.11), m_dark, col, segs=40)
            p_pts = []
            for i in range(96):
                u = i * math.tau / 96
                rad = 1.55 + 0.18 * math.cos(5 * u)
                z = 1.48 + 0.28 * math.sin(5 * u)
                p_pts.append((rad * math.cos(u), rad * math.sin(u), z))
            _tube_along("StellPlasma", p_pts, 0.22, m_pl, col, segs=16, closed=True)
            for h_idx in range(2):
                phase = h_idx * math.pi
                h_pts = []
                for i in range(120):
                    u = i * math.tau / 120
                    theta = 5 * u + phase
                    rr = 1.55 + 0.18 * math.cos(5 * u) + 0.55 * math.cos(theta)
                    zz = 1.48 + 0.28 * math.sin(5 * u) + 0.55 * math.sin(theta)
                    h_pts.append((rr * math.cos(u), rr * math.sin(u), zz))
                _tube_along(f"Helix{h_idx}", h_pts, 0.11, m_coil, col, segs=12, closed=True)
        cam = ((5.2, -5.6, 3.8), (0, 0, 1.35), 38.0)
        return cam, "dark"

    else:  # X11 Planetary Gearbox
        if v == "A":
            m_sun = make_pbr("X11A_Brass", (0.86, 0.66, 0.26), 0.92, 0.22)
            m_st = make_pbr("X11A_Steel", (0.72, 0.76, 0.82), 0.92, 0.26)
            m_hs = make_pbr("X11A_Navy", (0.10, 0.19, 0.34), 0.75, 0.34)
            _ring("Housing", 2.05, 1.62, 0.72, (0, 0, 0.36), m_hs, col, segs=40)
            _gear("Sun", 18, 0.58, 0.44, 0.16, 0.68, (0, 0, 0.42), m_sun, col)
            for i in range(3):
                a = i * math.tau / 3
                _gear(f"Pl{i}", 14, 0.52, 0.39, 0.12, 0.62, (1.06 * math.cos(a), 1.06 * math.sin(a), 0.42), m_st, col)
                _cyl(f"Pin{i}", 0.11, 0.82, (1.06 * math.cos(a), 1.06 * math.sin(a), 0.44), m_sun, col, segs=16)
        elif v == "B":
            m_sun = make_pbr("X11B_Ti", (0.62, 0.66, 0.72), 0.92, 0.24)
            m_st = make_pbr("X11B_Navy", (0.12, 0.28, 0.48), 0.76, 0.30)
            m_hs = make_pbr("X11B_Dark", (0.12, 0.14, 0.18), 0.80, 0.32)
            _ring("H1", 2.1, 1.65, 0.52, (0, 0, 0.26), m_hs, col, segs=40)
            _ring("H2", 1.85, 1.48, 0.52, (0, 0, 0.82), m_st, col, segs=40)
            _gear("Sun1", 16, 0.54, 0.41, 0.14, 1.15, (0, 0, 0.62), m_sun, col)
            for i in range(4):
                a = i * math.tau / 4
                _gear(f"P1_{i}", 12, 0.46, 0.35, 0.10, 0.46, (1.0 * math.cos(a), 1.0 * math.sin(a), 0.30), m_sun, col)
            for i in range(5):
                a = i * math.tau / 5 + 0.2
                _gear(f"P2_{i}", 12, 0.40, 0.30, 0.09, 0.46, (0.94 * math.cos(a), 0.94 * math.sin(a), 0.86), m_sun, col)
        else:
            m_cu = make_pbr("X11C_Copper", (0.85, 0.45, 0.25), 0.94, 0.22)
            m_st = make_pbr("X11C_Black", (0.16, 0.18, 0.22), 0.88, 0.26)
            m_sl = make_pbr("X11C_Silver", (0.80, 0.83, 0.88), 0.94, 0.18)
            _ring("Flange", 2.15, 1.48, 0.24, (0, 0, 0.12), m_st, col, segs=48)
            for k in range(16):
                a = k * math.tau / 16
                _cyl(f"Blt{k}", 0.075, 0.30, (1.86 * math.cos(a), 1.86 * math.sin(a), 0.16), m_sl, col, segs=6)
            _gear("FlexCup", 36, 1.38, 1.24, 1.02, 0.68, (0, 0, 0.56), m_cu, col)
            _cyl("WaveGen", 0.92, 0.88, (0, 0, 0.58), m_sl, col, segs=32)
            _cyl("Shaft", 0.36, 1.35, (0, 0, 0.72), m_st, col, segs=24)
        cam = ((3.8, -4.1, 3.65), (0, 0, 0.48), 40.0)
        return cam, "light"


def setup_render(cam_t, bg, rx=640, ry=420, samples=16):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.samples = samples
    sc.cycles.max_bounces = 4
    sc.render.resolution_x = rx
    sc.render.resolution_y = ry
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.threads_mode = "AUTO"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    bg_n = w.node_tree.nodes.get("Background")
    if bg_n:
        bg_n.inputs["Color"].default_value = (0.04, 0.09, 0.16, 1) if bg == "dark" else (0.86, 0.90, 0.94, 1)
        bg_n.inputs["Strength"].default_value = 0.75 if bg == "dark" else 0.9

    def add_light(name, loc, tgt, energy, size, col):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    add_light("Key", (-5, -4.5, 6.2), (0, 0, 1.0), 420, 4.8, (1.0, 0.97, 0.92))
    add_light("Fill", (5.5, -3.5, 3.8), (0, 0, 1.0), 210, 5.2, (0.78, 0.88, 1.0))
    add_light("Rim", (2.5, 5.5, 4.8), (0, 0, 1.0), 260, 4.0, (0.86, 0.95, 1.0))

    loc, tgt, lens = cam_t
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    co = bpy.data.objects.new("Cam", cd)
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co


SPECS = [
    {"fid": "S01", "variant": "A", "sid": "SEC-00001", "label": "8-Fin Navy Quantum Cube"},
    {"fid": "S01", "variant": "B", "sid": "SEC-00026", "label": "12-Fin Ti-6Al-4V RISC-V SoC"},
    {"fid": "S01", "variant": "C", "sid": "SEC-00027", "label": "18-Fin Dual-Heatpipe Edge NPU"},
    {"fid": "W07", "variant": "A", "sid": "SEC-0550001", "label": "6-Bay Open eVTOL Skyway"},
    {"fid": "W07", "variant": "B", "sid": "SEC-0550002", "label": "10-Bay Magnetic Ring Bridge"},
    {"fid": "W07", "variant": "C", "sid": "SEC-0550003", "label": "12-Bay Enclosed Boarding Tube"},
    {"fid": "W11", "variant": "A", "sid": "SEC-0850001", "label": "Broadleaf White Oak"},
    {"fid": "W11", "variant": "B", "sid": "SEC-0850002", "label": "Alpine Ponderosa Pine"},
    {"fid": "W11", "variant": "C", "sid": "SEC-0850003", "label": "Coastal Redwood Spire"},
    {"fid": "W21", "variant": "A", "sid": "SEC-1600001", "label": "Stepped Glass Supertall"},
    {"fid": "W21", "variant": "B", "sid": "SEC-1600002", "label": "Biophilic Terrace High-Rise"},
    {"fid": "W21", "variant": "C", "sid": "SEC-1600003", "label": "Mass-Timber Office Tower"},
    {"fid": "X02", "variant": "A", "sid": "SEC-2578126", "label": "12-Coil D-T Fusion Tokamak"},
    {"fid": "X02", "variant": "B", "sid": "SEC-2578127", "label": "8-Coil Spherical Torus"},
    {"fid": "X02", "variant": "C", "sid": "SEC-2578128", "label": "Helical Twisted Stellarator"},
    {"fid": "X11", "variant": "A", "sid": "SEC-3281251", "label": "3-Planet Epicyclic Set"},
    {"fid": "X11", "variant": "B", "sid": "SEC-3281252", "label": "Dual-Stage 4+5 Planet"},
    {"fid": "X11", "variant": "C", "sid": "SEC-3281253", "label": "Strain-Wave Harmonic Cup"},
]


def main():
    for d in (BLEND_DIR, GLB_DIR, RAW_DIR):
        d.mkdir(parents=True, exist_ok=True)
    results = []
    for sp in SPECS:
        t0 = time.perf_counter()
        clear_scene()
        col = bpy.data.collections.new(f"{sp['sid']}_{sp['fid']}_{sp['variant']}")
        bpy.context.scene.collection.children.link(col)
        cam_t, bg = build_variant(sp, col)
        # Mark collection as a native Blender Asset Browser asset!
        try:
            col.asset_mark()
            col.asset_data.description = f"{sp['sid']} ({sp['fid']}-{sp['variant']}): {sp['label']}"
            col.asset_data.tags.new(sp["fid"])
            col.asset_data.tags.new("OPO-5M")
        except Exception:
            pass
        t_build = time.perf_counter() - t0

        # 1. Save native .blend file (before camera/lights clutter or keeping clean studio)
        blend_p = BLEND_DIR / f"{sp['sid']}_{sp['fid']}{sp['variant']}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_p), compress=True)

        # 2. Export real PBR .glb (using our proven pure-Python glTF 2.0 writer!)
        t1 = time.perf_counter()
        glb_p = GLB_DIR / f"{sp['sid']}_{sp['fid']}{sp['variant']}.glb"
        g_info = glb_exp._export_scene_to_glb(f"{sp['fid']}{sp['variant']}", glb_p)
        t_glb = time.perf_counter() - t1

        # 3. Rebuild fresh scene with studio lighting for crisp Cycles render preview
        clear_scene()
        col2 = bpy.data.collections.new("Render")
        bpy.context.scene.collection.children.link(col2)
        cam_t, bg = build_variant(sp, col2)
        setup_render(cam_t, bg, rx=640, ry=420, samples=16)
        raw_p = RAW_DIR / f"{sp['sid']}_{sp['fid']}{sp['variant']}.png"
        t2 = time.perf_counter()
        bpy.context.scene.render.filepath = str(raw_p)
        bpy.ops.render.render(write_still=True)
        t_rnd = time.perf_counter() - t2

        rec = {
            **sp,
            "bg": bg,
            "verts": g_info["verts"],
            "tris": g_info["tris"],
            "materials": g_info["materials"],
            "blend_kb": round(blend_p.stat().st_size / 1024, 1),
            "glb_kb": round(glb_p.stat().st_size / 1024, 1),
            "glb_sha256": hashlib.sha256(glb_p.read_bytes()).hexdigest()[:12],
            "blend_sha256": hashlib.sha256(blend_p.read_bytes()).hexdigest()[:12],
            "build_s": round(t_build, 2),
            "glb_s": round(t_glb, 2),
            "render_s": round(t_rnd, 2),
            "blend_path": str(blend_p.relative_to(REPO)),
            "glb_path": str(glb_p.relative_to(REPO)),
            "raw_png": str(raw_p.relative_to(REPO)),
        }
        results.append(rec)
        print(f"[TEST] {sp['fid']}-{sp['variant']} {sp['sid']} | {g_info['tris']} tris | blend={rec['blend_kb']}KB glb={rec['glb_kb']}KB | build={rec['build_s']}s glb={rec['glb_s']}s rnd={rec['render_s']}s", flush=True)

    (OUT / "test_manifest.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"[TEST] COMPLETE: {len(results)} unique native Blender assets built!", flush=True)


if __name__ == "__main__":
    main()
