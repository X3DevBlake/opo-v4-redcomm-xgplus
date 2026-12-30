#!/usr/bin/env python3
"""Headless Blender 4.0 procedural 3D builder & Cycles+Freestyle renderer
for all 32 OPO 2.5M Universe families (W01-W32) + W00_WORLD_DIORAMA.

Zero image_gen: constructs genuine multi-part 3D geometry (heightfields,
cable-stayed bridges, elevated air bridges for flying vehicles, cars, trucks,
eVTOL aerial craft, recursive branching trees, shrubs, grass tufts, wave water,
doors, curtain-wall windows, rooms, houses, skyscrapers, towers, satellites,
articulated fauna, winged insects, sinusoidal corrugated cardboard, curled paper
stacks/rolls, alloy I-beams/flanges, quartz crystals/raw logs, fire plumes,
billowing clouds, and forked lightning bolts).
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import world_materials as wm


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_col(name: str):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def assign_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def add_edge_split(obj, deg=32.0):
    mod = obj.modifiers.new("ES", "EDGE_SPLIT")
    mod.use_edge_angle = True
    mod.split_angle = math.radians(deg)


def make_box(name, sx, sy, sz, loc, mat, col, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    assign_mat(obj, mat)
    if bevel > 0:
        for p in me.polygons:
            p.use_smooth = True
        add_edge_split(obj, 34.0)
    link(obj, col)
    return obj


def make_cyl(name, r, h, loc, mat, col, verts=24, rot=(0, 0, 0), r_top=None):
    bm = bmesh.new()
    rt = r if r_top is None else r_top
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=r, radius2=rt, depth=h)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    for p in me.polygons:
        p.use_smooth = True
    add_edge_split(obj, 42.0)
    assign_mat(obj, mat)
    link(obj, col)
    return obj


def make_sphere(name, r, loc, mat, col, subdiv=2, scale=(1, 1, 1), rot=(0, 0, 0), smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r, matrix=Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    for p in me.polygons:
        p.use_smooth = smooth
    assign_mat(obj, mat)
    link(obj, col)
    return obj


def make_rod(name, p1, p2, r, mat, col, verts=10, r2=None):
    v1, v2 = Vector(p1), Vector(p2)
    diff = v2 - v1
    ln = diff.length
    if ln < 1e-4:
        return None
    mid = (v1 + v2) * 0.5
    q = diff.normalized().to_track_quat("Z", "Y")
    return make_cyl(name, r, ln, mid, mat, col, verts=verts, rot=q.to_euler(), r_top=r2)


def make_heightfield(name, w, d, nx, ny, z_fn, mat, col, loc=(0, 0, 0), base_z=-0.18, skirt_mat=None):
    bm = bmesh.new()
    grid = []
    for iy in range(ny + 1):
        row = []
        v = iy / ny - 0.5
        for ix in range(nx + 1):
            u = ix / nx - 0.5
            x, y = u * w, v * d
            z = z_fn(u, v)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
    # Add vertical cutaway skirt down to base_z
    bgrid_front = [bm.verts.new((grid[0][ix].co.x, grid[0][ix].co.y, base_z)) for ix in range(nx + 1)]
    bgrid_back = [bm.verts.new((grid[ny][ix].co.x, grid[ny][ix].co.y, base_z)) for ix in range(nx + 1)]
    bgrid_left = [bm.verts.new((grid[iy][0].co.x, grid[iy][0].co.y, base_z)) for iy in range(ny + 1)]
    bgrid_right = [bm.verts.new((grid[iy][nx].co.x, grid[iy][nx].co.y, base_z)) for iy in range(ny + 1)]
    for ix in range(nx):
        bm.faces.new((bgrid_front[ix], bgrid_front[ix + 1], grid[0][ix + 1], grid[0][ix]))
        bm.faces.new((grid[ny][ix], grid[ny][ix + 1], bgrid_back[ix + 1], bgrid_back[ix]))
    for iy in range(ny):
        bm.faces.new((bgrid_left[iy + 1], bgrid_left[iy], grid[iy][0], grid[iy + 1][0]))
        bm.faces.new((grid[iy][nx], grid[iy + 1][nx], bgrid_right[iy + 1], bgrid_right[iy]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    for p in me.polygons:
        p.use_smooth = True
    add_edge_split(obj, 48.0)
    assign_mat(obj, mat)
    if skirt_mat:
        pass
    link(obj, col)
    return obj


def _build_tree_mini(prefix, origin, scale, mats, col, seed=7, conifer=False):
    rng = random.Random(seed)
    ox, oy, oz = origin
    if conifer:
        make_cyl(f"{prefix}_tr", 0.08 * scale, 1.35 * scale, (ox, oy, oz + 0.68 * scale), mats["bark_oak"], col, verts=12, r_top=0.025 * scale)
        for i in range(5):
            zf = oz + (0.45 + i * 0.28) * scale
            rf = (0.58 - i * 0.095) * scale
            hf = (0.56 - i * 0.06) * scale
            make_cyl(f"{prefix}_cn{i}", rf, hf, (ox, oy, zf), mats["leaf_pine"], col, verts=11, r_top=0.03 * scale)
        return
    # Flared trunk + recursive branches + clustered foliage lobes
    p0 = Vector((ox, oy, oz))
    p1 = Vector((ox + 0.05 * scale, oy - 0.03 * scale, oz + 0.55 * scale))
    p2 = Vector((ox - 0.02 * scale, oy + 0.04 * scale, oz + 1.05 * scale))
    make_rod(f"{prefix}_t0", p0, p1, 0.13 * scale, mats["bark_oak"], col, verts=12, r2=0.095 * scale)
    make_rod(f"{prefix}_t1", p1, p2, 0.095 * scale, mats["bark_oak"], col, verts=12, r2=0.065 * scale)
    for bi in range(4):
        ang = bi * (math.pi * 0.5) + rng.uniform(-0.3, 0.3)
        b_end = p2 + Vector((math.cos(ang) * 0.55 * scale, math.sin(ang) * 0.55 * scale, rng.uniform(0.35, 0.62) * scale))
        make_rod(f"{prefix}_b{bi}", p2, b_end, 0.052 * scale, mats["bark_oak"], col, verts=8, r2=0.024 * scale)
        make_sphere(f"{prefix}_lf{bi}", rng.uniform(0.32, 0.44) * scale, b_end, mats["leaf_emerald"], col, subdiv=1, scale=(1.15, 1.05, 0.78), smooth=False)
        for sj in (-1, 1):
            sa = ang + sj * 0.55
            s_end = b_end + Vector((math.cos(sa) * 0.30 * scale, math.sin(sa) * 0.30 * scale, 0.20 * scale))
            make_rod(f"{prefix}_s{bi}_{sj}", b_end, s_end, 0.024 * scale, mats["bark_oak"], col, verts=6, r2=0.01 * scale)
            make_sphere(f"{prefix}_sl{bi}_{sj}", 0.26 * scale, s_end, mats["leaf_shrub"], col, subdiv=1, scale=(1.1, 1.0, 0.75), smooth=False)
    make_sphere(f"{prefix}_top", 0.42 * scale, p2 + Vector((0, 0, 0.68 * scale)), mats["leaf_emerald"], col, subdiv=1, scale=(1.2, 1.15, 0.8), smooth=False)


def _build_car_mini(prefix, origin, scale, mats, col, body_mat="paint_cobalt", rot_z=0.0):
    ox, oy, oz = origin
    c, s = math.cos(rot_z), math.sin(rot_z)

    def tf(lx, ly, lz):
        return (ox + (lx * c - ly * s) * scale, oy + (lx * s + ly * c) * scale, oz + lz * scale)

    make_box(f"{prefix}_body", 2.2 * scale, 1.02 * scale, 0.38 * scale, tf(0, 0, 0.36), mats[body_mat], col, rot=(0, 0, rot_z), bevel=0.07 * scale)
    make_box(f"{prefix}_hood", 0.75 * scale, 0.96 * scale, 0.22 * scale, tf(0.75, 0, 0.42), mats[body_mat], col, rot=(0, 0.14, rot_z), bevel=0.05 * scale)
    make_box(f"{prefix}_cab", 1.18 * scale, 0.86 * scale, 0.34 * scale, tf(-0.12, 0, 0.66), mats["glass_arch"], col, rot=(0, 0, rot_z), bevel=0.08 * scale)
    make_box(f"{prefix}_roof", 0.92 * scale, 0.82 * scale, 0.06 * scale, tf(-0.16, 0, 0.83), mats[body_mat], col, rot=(0, 0, rot_z), bevel=0.02 * scale)
    make_box(f"{prefix}_hl", 0.04 * scale, 0.86 * scale, 0.045 * scale, tf(1.11, 0, 0.40), mats["cyan_skyguide"], col, rot=(0, 0, rot_z))
    make_box(f"{prefix}_tl", 0.04 * scale, 0.86 * scale, 0.045 * scale, tf(-1.11, 0, 0.42), mats["paint_crimson"], col, rot=(0, 0, rot_z))
    for wx in (-0.68, 0.68):
        for wy in (-0.51, 0.51):
            make_cyl(f"{prefix}_wh_{wx}_{wy}", 0.21 * scale, 0.14 * scale, tf(wx, wy, 0.21), mats["rubber_tire"], col, verts=20, rot=(math.pi * 0.5, 0, rot_z))
            make_cyl(f"{prefix}_rim_{wx}_{wy}", 0.12 * scale, 0.155 * scale, tf(wx, wy, 0.21), mats["aluminum_brushed"], col, verts=14, rot=(math.pi * 0.5, 0, rot_z))


def make_ring(name, r_outer, r_inner, h, loc, mat, col, verts=28, rot=(0, 0, 0)):
    bm = bmesh.new()
    verts_top_o, verts_top_i, verts_bot_o, verts_bot_i = [], [], [], []
    hz = h * 0.5
    for i in range(verts):
        a = i * math.tau / verts
        ca, sa = math.cos(a), math.sin(a)
        verts_top_o.append(bm.verts.new((ca * r_outer, sa * r_outer, hz)))
        verts_top_i.append(bm.verts.new((ca * r_inner, sa * r_inner, hz)))
        verts_bot_o.append(bm.verts.new((ca * r_outer, sa * r_outer, -hz)))
        verts_bot_i.append(bm.verts.new((ca * r_inner, sa * r_inner, -hz)))
    for i in range(verts):
        j = (i + 1) % verts
        bm.faces.new((verts_top_o[i], verts_top_o[j], verts_top_i[j], verts_top_i[i]))
        bm.faces.new((verts_bot_i[i], verts_bot_i[j], verts_bot_o[j], verts_bot_o[i]))
        bm.faces.new((verts_bot_o[i], verts_bot_o[j], verts_top_o[j], verts_top_o[i]))
        bm.faces.new((verts_top_i[i], verts_top_i[j], verts_bot_i[j], verts_bot_i[i]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    for p in me.polygons:
        p.use_smooth = True
    add_edge_split(obj, 42.0)
    assign_mat(obj, mat)
    link(obj, col)
    return obj


def _build_evtol_mini(prefix, origin, scale, mats, col, rot_z=0.0):
    ox, oy, oz = origin
    c, s = math.cos(rot_z), math.sin(rot_z)

    def tf(lx, ly, lz):
        return (ox + (lx * c - ly * s) * scale, oy + (lx * s + ly * c) * scale, oz + lz * scale)

    make_sphere(f"{prefix}_fuse", 0.55 * scale, tf(0, 0, 0.48), mats["paint_pearl"], col, subdiv=2, scale=(2.05, 0.82, 0.58), rot=(0, 0, rot_z))
    make_sphere(f"{prefix}_gl", 0.46 * scale, tf(0.28, 0, 0.62), mats["glass_arch"], col, subdiv=2, scale=(1.55, 0.72, 0.46), rot=(0, 0, rot_z))
    make_box(f"{prefix}_wing", 0.44 * scale, 2.35 * scale, 0.07 * scale, tf(-0.08, 0, 0.56), mats["paint_pearl"], col, rot=(0, 0, rot_z), bevel=0.02 * scale)
    for sx in (-1, 1):
        make_cyl(f"{prefix}_sk{sx}", 0.03 * scale, 1.45 * scale, tf(0.05, sx * 0.42, 0.06), mats["dark_steel"], col, rot=(0, math.pi * 0.5, rot_z))
        for bx in (-0.52, 0.52):
            px, py, pz = tf(bx, sx * 1.15, 0.62)
            make_box(f"{prefix}_bm{sx}_{bx}", 0.95 * scale, 0.07 * scale, 0.06 * scale, tf(0.0, sx * 1.15, 0.56), mats["anodized_navy"], col, rot=(0, 0, rot_z))
            make_ring(f"{prefix}_d{sx}_{bx}", 0.36 * scale, 0.29 * scale, 0.14 * scale, (px, py, pz), mats["anodized_navy"], col, verts=24)
            make_ring(f"{prefix}_r{sx}_{bx}", 0.37 * scale, 0.33 * scale, 0.035 * scale, (px, py, pz + 0.075 * scale), mats["cyan_skyguide"], col, verts=24)
            make_cyl(f"{prefix}_hub{sx}_{bx}", 0.065 * scale, 0.07 * scale, (px, py, pz), mats["dark_steel"], col, verts=14)
            make_box(f"{prefix}_bl{sx}_{bx}", 0.54 * scale, 0.065 * scale, 0.014 * scale, (px, py, pz + 0.01 * scale), mats["aluminum_brushed"], col, rot=(0, 0, rot_z + 0.5))
            make_box(f"{prefix}_bl2{sx}_{bx}", 0.54 * scale, 0.065 * scale, 0.014 * scale, (px, py, pz + 0.01 * scale), mats["aluminum_brushed"], col, rot=(0, 0, rot_z + 2.07))
    # V-tail
    for sy in (-1, 1):
        make_box(f"{prefix}_vt{sy}", 0.36 * scale, 0.04 * scale, 0.52 * scale, tf(-1.05, sy * 0.24, 0.78), mats["paint_pearl"], col, rot=(sy * 0.42, 0, rot_z), bevel=0.01 * scale)


def _build_lightning_bolt(prefix, p_top, p_bot, mats, col, seed=19, depth=2, r_main=0.048):
    rng = random.Random(seed)

    def subdiv(a: Vector, b: Vector, jitter: float, n: int) -> list[Vector]:
        pts = [a, b]
        for _ in range(n):
            nxt = [pts[0]]
            for i in range(len(pts) - 1):
                m = (pts[i] + pts[i + 1]) * 0.5
                m += Vector((rng.uniform(-jitter, jitter), rng.uniform(-jitter, jitter), 0.0))
                nxt.extend([m, pts[i + 1]])
            pts = nxt
            jitter *= 0.56
        return pts

    main_pts = subdiv(Vector(p_top), Vector(p_bot), 0.34, 4)
    for i in range(len(main_pts) - 1):
        make_rod(f"{prefix}_m{i}", main_pts[i], main_pts[i + 1], r_main * (1.0 - 0.35 * (i / len(main_pts))), mats["lightning_core"], col, verts=8)
    # Forked branches
    for bi in range(4 if depth >= 1 else 2):
        idx = rng.randint(2, len(main_pts) - 4)
        start = main_pts[idx]
        end = start + Vector((rng.choice([-1, 1]) * rng.uniform(0.55, 1.05), rng.uniform(-0.55, 0.55), -rng.uniform(0.65, 1.15)))
        bpts = subdiv(start, end, 0.16, 3)
        for j in range(len(bpts) - 1):
            make_rod(f"{prefix}_b{bi}_{j}", bpts[j], bpts[j + 1], r_main * 0.42 * (1.0 - 0.5 * (j / len(bpts))), mats["lightning_core"], col, verts=6)


def build_world_family(fid: str, mats: dict):
    """Build one of W01-W32 or W00_WORLD_DIORAMA. Returns (anchors_3d, cam_tuple, bg_style)."""
    col = make_col(f"World_{fid}")
    anchors = {"crown": (0.0, 0.0, 1.4), "mid": (0.4, -0.4, 0.7), "base": (-0.6, -0.4, 0.05)}
    cam = ((-4.2, -4.4, 2.35), (0.0, 0.0, 0.65), 44.0)
    bg = "light"

    if fid == "W01":  # Whole Terrain Heightfield
        def zf(u, v):
            ridge = max(0.0, 1.0 - abs(u * 1.4 + 0.15 * math.sin(v * 5.0)))
            return (0.92 * ridge ** 1.6 + 0.28 * math.sin(u * 8.0) * math.cos(v * 7.0)
                    + 0.14 * math.sin((u + v) * 16.0) + 0.08 * math.cos((u - v) * 24.0))
        make_heightfield("Terr_Mesh", 3.4, 3.0, 32, 28, zf, mats["terrain_rock"], col, base_z=-0.28)
        make_box("Terr_Cap", 0.9, 1.1, 0.12, (0.0, 0.05, 0.92), mats["snow_ice"], col, bevel=0.04)
        make_box("Terr_Base", 3.42, 3.02, 0.10, (0, 0, -0.32), mats["soil_clay"], col)
        cam = ((-4.8, -4.8, 3.05), (0.0, 0.0, 0.28), 44.0)
        anchors = {"crown": (0.0, 0.0, 1.05), "mid": (0.95, -0.3, 0.48), "base": (-1.4, -1.2, -0.25)}

    elif fid == "W02":  # Biome Diorama Tile
        def zf(u, v):
            d = math.hypot(u - 0.15, v + 0.12)
            pond = -0.32 * math.exp(-d * d * 18.0)
            hill = 0.52 * math.exp(-((u + 0.35) ** 2 + (v - 0.25) ** 2) * 8.5)
            return pond + hill + 0.06 * math.sin(u * 10.0) * math.cos(v * 9.0)
        make_heightfield("Eco_Ground", 3.0, 3.0, 26, 26, zf, mats["terrain_meadow"], col, base_z=-0.32)
        make_box("Eco_Water", 1.35, 1.25, 0.22, (0.45, -0.36, -0.09), mats["water_ocean"], col)
        _build_tree_mini("EcoT1", (-0.85, 0.55, 0.38), 0.72, mats, col, seed=3)
        _build_tree_mini("EcoT2", (-0.25, 0.85, 0.22), 0.62, mats, col, seed=9, conifer=True)
        make_sphere("EcoSh1", 0.24, (-0.35, -0.55, 0.12), mats["leaf_shrub"], col, subdiv=1, scale=(1.2, 1.0, 0.75), smooth=False)
        make_sphere("EcoRock", 0.22, (0.95, 0.65, 0.08), mats["terrain_rock"], col, subdiv=1, scale=(1.2, 0.9, 0.7), smooth=False)
        cam = ((-4.3, -4.5, 2.75), (0.0, 0.0, 0.35), 44.0)
        anchors = {"crown": (-0.85, 0.55, 1.55), "mid": (0.45, -0.36, 0.04), "base": (-1.35, -1.3, -0.2)}

    elif fid == "W03":  # Civil Infrastructure / Aqueduct & Substation Pier
        make_box("Inf_Pad", 3.2, 2.1, 0.18, (0, 0, 0.09), mats["concrete"], col, bevel=0.02)
        for sx in (-1.05, 0.0, 1.05):
            make_box(f"Inf_P{sx}", 0.42, 0.95, 1.35, (sx, 0.0, 0.82), mats["concrete"], col, bevel=0.02)
        make_box("Inf_Deck", 3.1, 1.18, 0.36, (0, 0, 1.62), mats["concrete"], col, bevel=0.02)
        make_box("Inf_Flow", 3.02, 0.76, 0.14, (0, 0, 1.82), mats["water_ocean"], col)
        for sy in (-0.48, 0.48):
            make_box(f"Inf_Wall{sy}", 3.06, 0.16, 0.28, (0, sy, 1.84), mats["concrete"], col, bevel=0.01)
        make_cyl("Inf_Pipe", 0.16, 3.0, (0, -0.78, 0.55), mats["steel_struct"], col, rot=(0, math.pi * 0.5, 0))
        for fx in (-0.9, 0.0, 0.9):
            make_cyl(f"Inf_Fl{fx}", 0.23, 0.07, (fx, -0.78, 0.55), mats["anodized_navy"], col, rot=(0, math.pi * 0.5, 0))
        cam = ((-4.3, -4.4, 2.35), (0.0, 0.0, 0.92), 44.0)
        anchors = {"crown": (0.0, 0.0, 1.92), "mid": (0.0, -0.78, 0.58), "base": (-1.3, -0.9, 0.12)}

    elif fid == "W04":  # Tower Crane Construction Rig
        make_box("Cr_Base", 1.15, 1.15, 0.22, (-0.55, 0, 0.11), mats["concrete"], col, bevel=0.02)
        for x in (-0.82, -0.28):
            for y in (-0.27, 0.27):
                make_box(f"Cr_Leg{x}_{y}", 0.055, 0.055, 2.65, (x, y, 1.54), mats["safety_yellow"], col)
        for z in (0.65, 1.15, 1.65, 2.15, 2.65):
            make_box(f"Cr_BarX{z}", 0.58, 0.04, 0.04, (-0.55, -0.27, z), mats["safety_yellow"], col)
            make_box(f"Cr_BarX2{z}", 0.58, 0.04, 0.04, (-0.55, 0.27, z), mats["safety_yellow"], col)
            make_rod(f"Cr_X{z}", (-0.82, -0.27, z - 0.48), (-0.28, -0.27, z), 0.022, mats["safety_yellow"], col, verts=6)
        make_box("Cr_Cab", 0.46, 0.48, 0.42, (-0.22, -0.35, 2.68), mats["glass_arch"], col, bevel=0.02)
        make_box("Cr_Jib", 3.35, 0.36, 0.26, (0.48, 0, 2.98), mats["safety_yellow"], col, bevel=0.01)
        make_box("Cr_CW", 0.48, 0.48, 0.38, (-1.05, 0, 2.98), mats["concrete"], col, bevel=0.02)
        make_cyl("Cr_Peak", 0.12, 0.65, (-0.55, 0, 3.38), mats["safety_yellow"], col, verts=4, r_top=0.02)
        make_rod("Cr_StayF", (-0.55, 0, 3.68), (1.75, 0, 3.08), 0.022, mats["dark_steel"], col, verts=6)
        make_rod("Cr_StayB", (-0.55, 0, 3.68), (-1.15, 0, 3.12), 0.022, mats["dark_steel"], col, verts=6)
        make_rod("Cr_HookC", (1.35, 0, 2.86), (1.35, 0, 1.55), 0.018, mats["dark_steel"], col, verts=6)
        make_box("Cr_Hook", 0.28, 0.18, 0.22, (1.35, 0, 1.44), mats["paint_crimson"], col, bevel=0.02)
        cam = ((-4.9, -5.1, 2.85), (0.15, 0.0, 1.75), 38.0)
        anchors = {"crown": (-0.55, 0.0, 3.68), "mid": (1.35, 0.0, 1.44), "base": (-0.95, -0.5, 0.14)}

    elif fid == "W05":  # Multi-Lane Road Deck & Gantry
        make_box("Rd_Sub", 3.6, 2.25, 0.18, (0, 0, 0.09), mats["soil_clay"], col)
        make_box("Rd_Asph", 3.6, 2.15, 0.12, (0, 0, 0.24), mats["asphalt"], col)
        make_box("Rd_Med", 3.6, 0.14, 0.22, (0, 0, 0.39), mats["concrete"], col, bevel=0.02)
        for sy in (-0.95, 0.95):
            make_box(f"Rd_Edge{sy}", 3.6, 0.05, 0.02, (0, sy, 0.31), mats["road_stripe"], col)
        for sy in (-0.48, 0.48):
            for dx in (-1.2, -0.4, 0.4, 1.2):
                make_box(f"Rd_Dash{sy}_{dx}", 0.42, 0.04, 0.02, (dx, sy, 0.31), mats["lane_white"], col)
        for sy in (-1.18, 1.18):
            make_cyl(f"Rd_Post{sy}", 0.06, 1.55, (0.45, sy, 0.95), mats["steel_struct"], col)
        make_box("Rd_Gant", 0.16, 2.52, 0.16, (0.45, 0.0, 1.70), mats["steel_struct"], col)
        make_box("Rd_Sign", 0.12, 1.65, 0.44, (0.35, 0.0, 1.72), mats["anodized_navy"], col, bevel=0.01)
        cam = ((-4.3, -4.3, 2.35), (0.0, 0.0, 0.72), 42.0)
        anchors = {"crown": (0.45, 0.0, 1.92), "mid": (-0.6, 0.0, 0.48), "base": (-1.5, -1.05, 0.18)}

    elif fid == "W06":  # Cable-Stayed Suspension Bridge
        make_box("Br_Water", 4.6, 2.0, 0.18, (0, 0, -0.02), mats["water_ocean"], col)
        make_box("Br_Deck", 4.8, 0.72, 0.14, (0, 0, 0.68), mats["asphalt"], col, bevel=0.015)
        for sy in (-0.36, 0.36):
            make_box(f"Br_Rail{sy}", 4.8, 0.04, 0.09, (0, sy, 0.78), mats["aluminum_brushed"], col)
        for px in (-1.15, 1.15):
            make_box(f"Br_Pier{px}", 0.28, 0.98, 0.66, (px, 0, 0.33), mats["concrete"], col, bevel=0.02)
            for sy in (-0.38, 0.38):
                make_box(f"Br_Pyl{px}_{sy}", 0.14, 0.12, 2.15, (px, sy, 1.68), mats["concrete"], col, bevel=0.015)
                for ci in range(1, 5):
                    dx = ci * 0.27
                    make_rod(f"Br_C1_{px}_{sy}_{ci}", (px, sy, 2.55 - ci * 0.22), (px + dx, sy * 0.92, 0.74), 0.012, mats["aluminum_brushed"], col, verts=6)
                    make_rod(f"Br_C2_{px}_{sy}_{ci}", (px, sy, 2.55 - ci * 0.22), (px - dx, sy * 0.92, 0.74), 0.012, mats["aluminum_brushed"], col, verts=6)
            make_box(f"Br_Beam{px}", 0.13, 0.80, 0.12, (px, 0, 2.38), mats["concrete"], col)
            make_box(f"Br_Beam2{px}", 0.13, 0.80, 0.10, (px, 0, 1.48), mats["concrete"], col)
        cam = ((-4.8, -5.2, 2.45), (0.0, 0.0, 1.12), 40.0)
        anchors = {"crown": (1.15, 0.0, 2.75), "mid": (0.0, -0.36, 0.74), "base": (-1.15, -0.49, 0.20)}

    elif fid == "W07":  # Elevated Air Bridge for Flying Vehicles!
        # Sculpted Ti/concrete twin arches carrying dual eVTOL glowing skyway & hollow docking rings
        for px in (-1.45, 1.45):
            make_cyl(f"AB_Pier{px}", 0.24, 1.85, (px, 0, 0.92), mats["concrete"], col, verts=20, r_top=0.16)
            make_cyl(f"AB_Pad{px}", 0.54, 0.09, (px, 0, 1.91), mats["dark_steel"], col, verts=28)
            make_ring(f"AB_Glow{px}", 0.58, 0.50, 0.045, (px, 0, 1.96), mats["cyan_skyguide"], col, verts=32)
        make_box("AB_Deck", 4.1, 0.86, 0.14, (0, 0, 1.88), mats["dark_steel"], col, bevel=0.02)
        make_box("AB_Spine", 4.1, 0.18, 0.24, (0, 0, 1.72), mats["aluminum_brushed"], col, bevel=0.02)
        for sy in (-0.43, 0.43):
            make_box(f"AB_Guide{sy}", 4.1, 0.045, 0.05, (0, sy, 1.98), mats["cyan_skyguide"], col)
        for rx in (-0.95, -0.32, 0.32, 0.95):
            make_ring(f"AB_Arch{rx}", 0.56, 0.49, 0.06, (rx, 0, 2.08), mats["aluminum_brushed"], col, verts=28, rot=(0, math.pi * 0.5, 0))
        make_box("AB_Canopy", 2.35, 0.92, 0.04, (0, 0, 2.52), mats["glass_arch"], col, bevel=0.015)
        _build_evtol_mini("AB_Craft", (1.45, 0.0, 2.02), 0.46, mats, col, rot_z=0.35)
        cam = ((4.5, -4.9, 2.95), (0.0, 0.0, 1.55), 40.0)
        anchors = {"crown": (0.0, 0.0, 2.54), "mid": (1.45, 0.0, 2.25), "base": (-1.45, -0.22, 0.28)}

    elif fid == "W08":  # Car (Passenger EV Coupe)
        _build_car_mini("Car", (0, 0, 0.0), 1.35, mats, col, body_mat="paint_cobalt", rot_z=-0.12)
        cam = ((3.9, -4.0, 1.72), (0.0, 0.0, 0.55), 48.0)
        anchors = {"crown": (-0.15, 0.0, 1.15), "mid": (0.95, -0.58, 0.35), "base": (-0.95, -0.68, 0.14)}

    elif fid == "W09":  # Heavy Truck (Class-8 Semi + Box Trailer)
        make_box("Tr_Chassis", 4.1, 0.62, 0.16, (0.0, 0, 0.44), mats["dark_steel"], col, bevel=0.02)
        make_box("Tr_Cab", 1.18, 0.96, 1.05, (1.42, 0, 1.02), mats["paint_orange"], col, bevel=0.05)
        make_box("Tr_Glass", 0.32, 0.86, 0.42, (1.89, 0, 1.18), mats["glass_arch"], col, bevel=0.02)
        make_box("Tr_Fair", 0.88, 0.92, 0.28, (1.28, 0, 1.66), mats["paint_orange"], col, rot=(0, -0.30, 0), bevel=0.03)
        make_box("Tr_Grille", 0.06, 0.62, 0.46, (2.02, 0, 0.78), mats["aluminum_brushed"], col)
        make_box("Tr_Box", 2.75, 1.04, 1.28, (-0.68, 0, 1.18), mats["paint_pearl"], col, bevel=0.03)
        make_box("Tr_Stripe", 2.77, 1.06, 0.12, (-0.68, 0, 1.06), mats["anodized_navy"], col)
        for wx in (-1.52, -1.02, 0.32, 1.56):
            for wy in (-0.52, 0.52):
                make_cyl(f"Tr_Wh{wx}_{wy}", 0.27, 0.18, (wx, wy, 0.27), mats["rubber_tire"], col, verts=22, rot=(math.pi * 0.5, 0, 0))
                make_cyl(f"Tr_Rm{wx}_{wy}", 0.14, 0.20, (wx, wy, 0.27), mats["aluminum_brushed"], col, verts=14, rot=(math.pi * 0.5, 0, 0))
        cam = ((4.9, -5.2, 2.25), (0.05, 0.0, 0.92), 42.0)
        anchors = {"crown": (-0.68, 0.0, 1.82), "mid": (1.92, -0.35, 1.15), "base": (-1.52, -0.56, 0.20)}

    elif fid == "W10":  # Aerial Craft (Arielle / eVTOL Air-Taxi)
        _build_evtol_mini("Air", (0, 0, 0.25), 1.30, mats, col, rot_z=0.10)
        cam = ((4.2, -3.9, 2.25), (0.0, 0.0, 0.85), 42.0)
        anchors = {"crown": (0.32, 0.0, 1.22), "mid": (0.68, -1.48, 1.05), "base": (0.05, -0.55, 0.32)}

    elif fid == "W11":  # Tree (Procedural Branching Oak)
        make_cyl("Tr_Soil", 0.95, 0.14, (0, 0, 0.07), mats["soil_clay"], col, verts=24)
        _build_tree_mini("Oak", (0, 0, 0.14), 1.48, mats, col, seed=17, conifer=False)
        cam = ((-4.6, -4.8, 2.55), (0.0, 0.0, 1.65), 40.0)
        anchors = {"crown": (0.0, 0.0, 2.85), "mid": (0.72, -0.35, 1.95), "base": (-0.25, -0.25, 0.22)}

    elif fid == "W12":  # Shrub / Bush with Blossoms
        rng = random.Random(31)
        make_box("Sh_Bed", 2.0, 1.8, 0.16, (0, 0, 0.08), mats["soil_clay"], col, bevel=0.03)
        for i in range(6):
            a = i * math.tau / 6
            make_rod(f"Sh_St{i}", (0, 0, 0.14), (math.cos(a) * 0.45, math.sin(a) * 0.42, 0.65), 0.038, mats["bark_oak"], col, verts=7, r2=0.015)
        for i in range(18):
            ang = rng.uniform(0, math.tau)
            rad = rng.uniform(0.0, 0.68)
            z = rng.uniform(0.32, 0.92) * (1.0 - 0.35 * rad)
            make_sphere(f"Sh_L{i}", rng.uniform(0.22, 0.34), (math.cos(ang) * rad, math.sin(ang) * rad, z), mats["leaf_shrub"], col, subdiv=1, scale=(1.1, 1.0, 0.8), smooth=False)
        for i in range(8):
            ang = rng.uniform(0, math.tau)
            rad = rng.uniform(0.28, 0.72)
            make_sphere(f"Sh_F{i}", 0.075, (math.cos(ang) * rad, math.sin(ang) * rad, rng.uniform(0.55, 0.98)), mats["flower_accent"], col, subdiv=1)
        cam = ((-3.4, -3.5, 1.85), (0.0, 0.0, 0.55), 46.0)
        anchors = {"crown": (0.0, 0.0, 1.05), "mid": (0.55, -0.35, 0.68), "base": (-0.9, -0.75, 0.14)}

    elif fid == "W13":  # Grass & Groundcover Patch
        rng = random.Random(42)
        make_box("Gr_Sod", 2.2, 2.2, 0.18, (0, 0, 0.09), mats["soil_clay"], col, bevel=0.02)
        for i in range(85):
            gx, gy = rng.uniform(-0.98, 0.98), rng.uniform(-0.98, 0.98)
            gh = rng.uniform(0.36, 0.95)
            lean_x, lean_y = rng.uniform(-0.28, 0.28), rng.uniform(-0.28, 0.28)
            make_rod(f"Gr_B{i}", (gx, gy, 0.16), (gx + lean_x, gy + lean_y, 0.16 + gh), 0.024, mats["grass_blade"], col, verts=5, r2=0.003)
        cam = ((-3.3, -3.5, 1.95), (0.0, 0.0, 0.45), 46.0)
        anchors = {"crown": (0.1, 0.0, 1.02), "mid": (0.55, -0.45, 0.58), "base": (-0.95, -0.95, 0.14)}

    elif fid == "W14":  # Water Body Wave Cutaway
        def wz(u, v):
            return 0.55 + 0.12 * math.sin(u * 14.0 + v * 6.0) + 0.06 * math.cos(v * 20.0 - u * 8.0)
        make_box("Wa_Bed", 2.8, 2.8, 0.16, (0, 0, 0.08), mats["terrain_sand"], col)
        make_heightfield("Wa_Vol", 2.76, 2.76, 30, 30, wz, mats["water_ocean"], col, base_z=0.14)
        for fi in range(6):
            fx = -0.9 + fi * 0.36
            make_sphere(f"Wa_Fm{fi}", 0.08, (fx, 0.25 * math.sin(fi), 0.68), mats["foam_white"], col, subdiv=1, scale=(2.2, 0.75, 0.28))
        cam = ((-4.0, -4.1, 2.35), (0.0, 0.0, 0.38), 44.0)
        anchors = {"crown": (0.1, 0.2, 0.72), "mid": (0.85, -0.85, 0.44), "base": (-1.3, -1.3, 0.12)}

    elif fid == "W15":  # Door Assembly
        make_box("Dr_Wall", 1.85, 0.22, 2.42, (0, 0, 1.21), mats["stucco_warm"], col, bevel=0.01)
        make_box("Dr_Frame", 1.18, 0.28, 2.26, (0, 0, 1.13), mats["anodized_navy"], col, bevel=0.01)
        make_box("Dr_Slab", 0.98, 0.12, 2.12, (0, -0.05, 1.07), mats["wood_walnut"], col, bevel=0.01)
        for rz in (0.45, 1.08, 1.72):
            make_box(f"Dr_Pan{rz}", 0.66, 0.04, 0.42, (-0.06, -0.11, rz), mats["wood_timber"], col, bevel=0.01)
        make_box("Dr_Lite", 0.14, 0.06, 1.72, (0.34, -0.09, 1.12), mats["glass_arch"], col)
        make_box("Dr_Handle", 0.16, 0.07, 0.03, (-0.34, -0.15, 1.02), mats["brass_alloy"], col, bevel=0.006)
        make_box("Dr_Thresh", 1.22, 0.34, 0.05, (0, -0.03, 0.025), mats["aluminum_brushed"], col)
        cam = ((-3.3, -3.9, 1.75), (0.0, 0.0, 1.18), 44.0)
        anchors = {"crown": (0.0, -0.12, 2.25), "mid": (-0.34, -0.18, 1.02), "base": (-0.58, -0.18, 0.05)}

    elif fid == "W16":  # Window Curtain-Wall Bay
        make_box("Win_Back", 2.6, 0.22, 2.2, (0, 0.08, 1.12), mats["brick_terracotta"], col)
        make_box("Win_Frame", 2.12, 0.26, 1.78, (0, -0.02, 1.12), mats["anodized_navy"], col, bevel=0.01)
        for ix in (-0.64, 0.0, 0.64):
            for iz in (0.72, 1.52):
                make_box(f"Win_G{ix}_{iz}", 0.56, 0.05, 0.68, (ix, -0.05, iz), mats["glass_arch"], col)
        make_box("Win_Sill", 2.28, 0.42, 0.08, (0, -0.12, 0.20), mats["aluminum_brushed"], col, bevel=0.01)
        cam = ((-3.6, -4.1, 1.65), (0.0, 0.0, 1.08), 44.0)
        anchors = {"crown": (0.0, -0.12, 2.02), "mid": (0.64, -0.08, 1.12), "base": (-1.05, -0.26, 0.20)}

    elif fid == "W17":  # Interior Decor & Furniture Set
        make_box("ID_Floor", 2.8, 2.2, 0.12, (0, 0, 0.06), mats["wood_timber"], col, bevel=0.01)
        make_box("ID_Back", 2.8, 0.14, 1.85, (0, 1.05, 0.98), mats["stucco_warm"], col)
        # Sculpted Lounge Chair
        make_box("ID_Seat", 0.88, 0.78, 0.24, (-0.42, -0.1, 0.46), mats["fabric_cream"], col, bevel=0.06)
        make_box("ID_Bck", 0.88, 0.22, 0.62, (-0.42, 0.24, 0.78), mats["fabric_cream"], col, rot=(-0.18, 0, 0), bevel=0.06)
        for lx in (-0.75, -0.09):
            for ly in (-0.38, 0.16):
                make_cyl(f"ID_Lg{lx}_{ly}", 0.032, 0.34, (lx, ly, 0.22), mats["wood_walnut"], col)
        # Marble Side Table + Vase
        make_cyl("ID_Tbl", 0.38, 0.07, (0.58, -0.15, 0.56), mats["marble_vein"], col, verts=28)
        make_cyl("ID_TblP", 0.08, 0.44, (0.58, -0.15, 0.32), mats["brass_alloy"], col, verts=20)
        make_sphere("ID_Vase", 0.13, (0.58, -0.15, 0.73), mats["ceramic_white"], col, subdiv=2, scale=(0.8, 0.8, 1.35))
        # Arc Lamp + Art Frame
        make_rod("ID_Lamp", (1.05, 0.42, 0.12), (0.35, 0.05, 1.65), 0.025, mats["brass_alloy"], col, verts=10)
        make_cyl("ID_Shade", 0.20, 0.16, (0.35, 0.05, 1.56), mats["amber_beacon"], col, verts=20, r_top=0.11)
        make_box("ID_Art", 1.15, 0.06, 0.78, (-0.15, 0.96, 1.32), mats["anodized_navy"], col, bevel=0.01)
        cam = ((-3.9, -4.1, 2.05), (0.05, 0.1, 0.85), 42.0)
        anchors = {"crown": (0.35, 0.05, 1.68), "mid": (0.58, -0.15, 0.72), "base": (-1.2, -0.95, 0.10)}

    elif fid == "W18":  # Exterior Decor & Streetscape
        make_box("ED_Pave", 3.2, 2.6, 0.14, (0, 0, 0.07), mats["concrete"], col, bevel=0.02)
        # Pergola
        for px in (-1.05, 1.05):
            for py in (-0.85, 0.85):
                make_box(f"ED_Post{px}_{py}", 0.12, 0.12, 1.95, (px, py, 1.05), mats["dark_steel"], col)
        for sx in range(8):
            make_box(f"ED_Slat{sx}", 0.08, 2.05, 0.12, (-0.98 + sx * 0.28, 0, 2.06), mats["wood_timber"], col, bevel=0.01)
        # Park bench + Bollard + Planter
        make_box("ED_BSeat", 1.35, 0.44, 0.08, (0.0, 0.15, 0.48), mats["wood_timber"], col, bevel=0.015)
        for lx in (-0.52, 0.52):
            make_box(f"ED_BLeg{lx}", 0.10, 0.42, 0.36, (lx, 0.15, 0.28), mats["concrete"], col)
        make_box("ED_Planter", 0.72, 0.62, 0.48, (-1.05, -0.25, 0.36), mats["brick_terracotta"], col, bevel=0.02)
        make_sphere("ED_Bush", 0.34, (-1.05, -0.25, 0.74), mats["leaf_shrub"], col, subdiv=1, smooth=False)
        make_cyl("ED_Bol", 0.07, 0.78, (1.12, -0.82, 0.52), mats["anodized_navy"], col, verts=16)
        make_cyl("ED_BolL", 0.072, 0.10, (1.12, -0.82, 0.84), mats["cyan_skyguide"], col, verts=16)
        cam = ((-4.5, -4.7, 2.45), (0.0, 0.0, 0.98), 42.0)
        anchors = {"crown": (0.0, 0.0, 2.12), "mid": (1.12, -0.82, 0.84), "base": (-1.4, -1.15, 0.12)}

    elif fid == "W19":  # Cutaway House Room
        make_box("Rm_Fl", 3.0, 2.6, 0.14, (0, 0, 0.07), mats["wood_timber"], col)
        make_box("Rm_W1", 3.0, 0.16, 1.85, (0, 1.24, 1.02), mats["stucco_warm"], col)
        make_box("Rm_W2", 0.16, 2.6, 1.85, (1.42, 0, 1.02), mats["stucco_warm"], col)
        make_box("Rm_Win", 0.08, 1.25, 0.95, (1.36, 0.15, 1.18), mats["glass_arch"], col)
        make_box("Rm_Door", 0.72, 0.09, 1.48, (-0.95, 1.15, 0.88), mats["wood_walnut"], col)
        make_box("Rm_Sofa", 1.65, 0.72, 0.42, (0.28, 0.78, 0.34), mats["fabric_slate"], col, bevel=0.05)
        make_box("Rm_SofaB", 1.65, 0.22, 0.45, (0.28, 1.04, 0.62), mats["fabric_slate"], col, bevel=0.05)
        make_box("Rm_Table", 0.98, 0.56, 0.08, (0.28, -0.05, 0.36), mats["marble_vein"], col, bevel=0.015)
        make_box("Rm_Rug", 1.95, 1.35, 0.025, (0.25, 0.05, 0.155), mats["fabric_cream"], col)
        cam = ((-4.3, -4.3, 2.95), (0.15, 0.15, 0.78), 42.0)
        anchors = {"crown": (1.38, 0.15, 1.62), "mid": (0.28, 0.78, 0.62), "base": (-1.3, -1.2, 0.12)}

    elif fid == "W20":  # Full Modern Two-Story House
        make_box("Hs_Lot", 3.6, 3.0, 0.12, (0, 0, 0.06), mats["terrain_meadow"], col)
        make_box("Hs_Fnd", 2.35, 1.85, 0.16, (0, 0, 0.18), mats["concrete"], col)
        make_box("Hs_G1", 2.25, 1.65, 0.88, (-0.08, 0.05, 0.70), mats["stucco_warm"], col, bevel=0.02)
        make_box("Hs_G2", 2.48, 1.52, 0.82, (0.18, 0.08, 1.52), mats["wood_timber"], col, bevel=0.02)
        make_box("Hs_Roof", 2.75, 1.88, 0.14, (0.18, 0.08, 1.98), mats["slate_roof"], col, bevel=0.02)
        make_box("Hs_Win1", 1.15, 0.08, 0.56, (-0.35, -0.78, 0.74), mats["glass_arch"], col)
        make_box("Hs_Win2", 1.62, 0.08, 0.48, (0.25, -0.68, 1.54), mats["glass_arch"], col)
        make_box("Hs_Door", 0.44, 0.08, 0.68, (0.65, -0.78, 0.58), mats["wood_walnut"], col)
        make_box("Hs_Deck", 1.45, 0.72, 0.08, (-0.42, -1.12, 0.18), mats["wood_timber"], col)
        _build_tree_mini("Hs_Tr", (-1.35, -0.45, 0.12), 0.58, mats, col, seed=55)
        cam = ((-4.8, -4.9, 2.55), (0.0, 0.0, 0.92), 42.0)
        anchors = {"crown": (0.18, 0.08, 2.04), "mid": (0.65, -0.82, 0.62), "base": (-1.2, -1.35, 0.14)}

    elif fid == "W21":  # Stepped Glass Skyscraper
        make_box("Sk_Podium", 2.2, 2.0, 0.48, (0, 0, 0.24), mats["concrete"], col, bevel=0.02)
        make_box("Sk_T1", 1.55, 1.42, 1.75, (0, 0, 1.32), mats["glass_arch"], col, bevel=0.02)
        make_box("Sk_T2", 1.18, 1.08, 1.25, (0, 0, 2.75), mats["glass_arch"], col, bevel=0.02)
        make_box("Sk_T3", 0.78, 0.72, 0.78, (0, 0, 3.68), mats["glass_arch"], col, bevel=0.02)
        for z in (0.75, 1.15, 1.55, 1.95, 2.38, 2.78, 3.18, 3.58, 3.92):
            w = 1.60 if z < 2.2 else (1.22 if z < 3.4 else 0.82)
            d = 1.47 if z < 2.2 else (1.12 if z < 3.4 else 0.76)
            make_box(f"Sk_Bd{z}", w, d, 0.055, (0, 0, z), mats["anodized_navy"], col)
        make_cyl("Sk_Spire", 0.045, 0.95, (0, 0, 4.48), mats["aluminum_brushed"], col, verts=12, r_top=0.01)
        make_sphere("Sk_Bcn", 0.075, (0, 0, 4.96), mats["amber_beacon"], col, subdiv=1)
        cam = ((-5.4, -5.6, 2.95), (0.0, 0.0, 2.25), 38.0)
        anchors = {"crown": (0.0, 0.0, 4.96), "mid": (0.61, -0.56, 2.75), "base": (-1.05, -0.95, 0.24)}

    elif fid == "W22":  # Lattice Telecom / Observation Tower
        make_box("Tw_Pad", 1.55, 1.55, 0.18, (0, 0, 0.09), mats["concrete"], col, bevel=0.02)
        pts_b = [(-0.62, -0.62, 0.18), (0.62, -0.62, 0.18), (0.62, 0.62, 0.18), (-0.62, 0.62, 0.18)]
        pts_t = [(-0.18, -0.18, 3.35), (0.18, -0.18, 3.35), (0.18, 0.18, 3.35), (-0.18, 0.18, 3.35)]
        for i in range(4):
            make_rod(f"Tw_Leg{i}", pts_b[i], pts_t[i], 0.045, mats["steel_struct"], col, verts=10)
        for ti in range(1, 6):
            t = ti / 6.0
            ring = [Vector(pts_b[i]).lerp(Vector(pts_t[i]), t) for i in range(4)]
            ring_p = [Vector(pts_b[i]).lerp(Vector(pts_t[i]), (ti - 1) / 6.0) for i in range(4)]
            for i in range(4):
                j = (i + 1) % 4
                make_rod(f"Tw_H{ti}_{i}", ring[i], ring[j], 0.025, mats["steel_struct"], col, verts=6)
                make_rod(f"Tw_D{ti}_{i}", ring_p[i], ring[j], 0.018, mats["aluminum_brushed"], col, verts=6)
        make_cyl("Tw_Deck", 0.56, 0.16, (0, 0, 3.38), mats["anodized_navy"], col, verts=28)
        make_cyl("Tw_Cab", 0.44, 0.34, (0, 0, 3.62), mats["glass_arch"], col, verts=28)
        make_cyl("Tw_Mast", 0.055, 1.05, (0, 0, 4.25), mats["paint_crimson"], col, verts=12, r_top=0.02)
        make_sphere("Tw_Bcn", 0.08, (0, 0, 4.78), mats["amber_beacon"], col, subdiv=1)
        cam = ((-5.2, -5.4, 2.85), (0.0, 0.0, 2.25), 38.0)
        anchors = {"crown": (0.0, 0.0, 4.78), "mid": (0.45, -0.35, 3.55), "base": (-0.75, -0.75, 0.18)}

    elif fid == "W23":  # Satellite (Gold MLI + Dual Solar Wings + Parabolic Dish)
        make_cyl("Sat_Bus", 0.62, 1.05, (0, 0, 1.25), mats["gold_mli"], col, verts=8)
        make_cyl("Sat_Dish", 0.68, 0.18, (0, -0.78, 1.38), mats["aluminum_brushed"], col, verts=28, rot=(math.pi * 0.45, 0, 0), r_top=0.12)
        make_rod("Sat_Feed", (0, -0.78, 1.38), (0, -1.22, 1.48), 0.028, mats["dark_steel"], col, verts=8)
        make_cyl("Sat_Noz", 0.16, 0.28, (0, 0, 0.62), mats["dark_steel"], col, verts=18, r_top=0.24)
        for sx in (-1, 1):
            make_box(f"Sat_Yoke{sx}", 0.45, 0.08, 0.08, (sx * 0.72, 0, 1.25), mats["aluminum_brushed"], col)
            for wi in range(3):
                make_box(f"Sat_PV{sx}_{wi}", 0.72, 0.04, 0.88, (sx * (1.25 + wi * 0.78), 0, 1.25), mats["solar_cell"], col, rot=(0.25, 0, 0), bevel=0.01)
                make_box(f"Sat_Fr{sx}_{wi}", 0.74, 0.025, 0.90, (sx * (1.25 + wi * 0.78), 0.025, 1.25), mats["aluminum_brushed"], col, rot=(0.25, 0, 0))
        cam = ((-6.2, -6.8, 2.75), (0.0, 0.0, 1.22), 34.0)
        anchors = {"crown": (0.0, 0.0, 1.78), "mid": (0.0, -1.22, 1.48), "base": (-2.4, 0.0, 1.25)}

    elif fid == "W24":  # Animal (Articulated Highland Stag / Elk)
        make_sphere("An_Torso", 0.42, (0, 0, 1.08), mats["fur_fawn"], col, subdiv=2, scale=(1.75, 0.72, 0.82))
        make_sphere("An_Chest", 0.36, (0.58, 0, 1.15), mats["fur_cream"], col, subdiv=2, scale=(1.05, 0.82, 0.88))
        make_rod("An_Neck", (0.68, 0, 1.26), (1.02, 0, 1.78), 0.19, mats["fur_fawn"], col, verts=14, r2=0.13)
        make_sphere("An_Head", 0.20, (1.16, 0, 1.84), mats["fur_fawn"], col, subdiv=2, scale=(1.35, 0.72, 0.75))
        make_sphere("An_Muz", 0.10, (1.42, 0, 1.78), mats["fur_cream"], col, subdiv=1)
        for sy in (-1, 1):
            make_sphere(f"An_Ear{sy}", 0.08, (1.04, sy * 0.16, 1.98), mats["fur_fawn"], col, subdiv=1, scale=(0.45, 0.65, 1.35))
            make_rod(f"An_Ant1_{sy}", (1.08, sy * 0.09, 1.98), (1.02, sy * 0.38, 2.48), 0.028, mats["fur_cream"], col, verts=8, r2=0.012)
            make_rod(f"An_Ant2_{sy}", (1.05, sy * 0.26, 2.26), (1.32, sy * 0.48, 2.45), 0.020, mats["fur_cream"], col, verts=6, r2=0.008)
            make_rod(f"An_Ant3_{sy}", (1.03, sy * 0.32, 2.38), (0.85, sy * 0.56, 2.58), 0.018, mats["fur_cream"], col, verts=6, r2=0.007)
            # Front & Hind Legs
            make_rod(f"An_FL{sy}", (0.58, sy * 0.22, 0.92), (0.62, sy * 0.22, 0.06), 0.075, mats["fur_fawn"], col, verts=10, r2=0.042)
            make_rod(f"An_HL{sy}", (-0.56, sy * 0.22, 0.92), (-0.64, sy * 0.22, 0.06), 0.088, mats["fur_fawn"], col, verts=10, r2=0.042)
            make_cyl(f"An_HF{sy}", 0.055, 0.07, (0.62, sy * 0.22, 0.035), mats["dark_steel"], col, verts=10)
            make_cyl(f"An_HH{sy}", 0.055, 0.07, (-0.64, sy * 0.22, 0.035), mats["dark_steel"], col, verts=10)
        make_sphere("An_Tail", 0.10, (-0.82, 0, 1.15), mats["fur_cream"], col, subdiv=1, scale=(1.1, 0.65, 0.7))
        cam = ((-4.2, -4.4, 2.05), (0.18, 0.0, 1.15), 42.0)
        anchors = {"crown": (1.02, 0.38, 2.48), "mid": (0.58, -0.25, 1.15), "base": (-0.64, -0.22, 0.08)}

    elif fid == "W25":  # Insect (Macro Iridescent Dragonfly)
        make_sphere("In_Head", 0.22, (0.95, 0, 0.78), mats["chitin_irid"], col, subdiv=2)
        for sy in (-1, 1):
            make_sphere(f"In_Eye{sy}", 0.14, (1.04, sy * 0.14, 0.82), mats["chitin_amber"], col, subdiv=2)
            make_rod(f"In_Ant{sy}", (1.12, sy * 0.08, 0.86), (1.36, sy * 0.20, 0.98), 0.014, mats["dark_steel"], col, verts=6)
        make_sphere("In_Thx", 0.28, (0.48, 0, 0.74), mats["chitin_irid"], col, subdiv=2, scale=(1.35, 0.92, 0.88))
        for si in range(7):
            make_sphere(f"In_Ab{si}", 0.145 - si * 0.011, (0.05 - si * 0.28, 0, 0.72 - si * 0.02), mats["chitin_irid"] if si % 2 == 0 else mats["chitin_amber"], col, subdiv=1, scale=(1.55, 0.72, 0.65))
        # 4 translucent veined wings
        for sy in (-1, 1):
            make_box(f"In_WF{sy}", 0.34, 1.95, 0.016, (0.52, sy * 1.08, 0.92), mats["wing_membrane"], col, rot=(sy * 0.06, 0.05, sy * -0.10), bevel=0.005)
            make_box(f"In_WB{sy}", 0.30, 1.72, 0.016, (0.16, sy * 0.95, 0.86), mats["wing_membrane"], col, rot=(sy * 0.08, -0.04, sy * 0.16), bevel=0.005)
            for li, lx in enumerate((0.62, 0.44, 0.26)):
                knee = (lx + 0.10, sy * 0.38, 0.46)
                foot = (lx + 0.18, sy * 0.56, 0.04)
                make_rod(f"In_L1_{sy}_{li}", (lx, sy * 0.18, 0.62), knee, 0.022, mats["dark_steel"], col, verts=6)
                make_rod(f"In_L2_{sy}_{li}", knee, foot, 0.016, mats["dark_steel"], col, verts=6)
        cam = ((-3.9, -4.3, 2.35), (0.05, 0.0, 0.72), 42.0)
        anchors = {"crown": (0.52, 0.0, 0.95), "mid": (0.52, -1.35, 0.92), "base": (0.44, -0.56, 0.06)}

    elif fid == "W26":  # Cardboard & Sinusoidal A-Flute Corrugated Cutaway
        # Open-flap RSC Kraft Box (left) + Zoomed Corrugated Flute Sandwich (right)
        make_box("Cb_Base", 1.15, 0.95, 0.04, (-0.75, 0, 0.02), mats["cardboard_kraft"], col)
        for sx in (-0.56, 0.56):
            make_box(f"Cb_WX{sx}", 0.04, 0.95, 0.76, (-0.75 + sx, 0, 0.40), mats["cardboard_kraft"], col)
            make_box(f"Cb_FlX{sx}", 0.42, 0.94, 0.035, (-0.75 + sx + (0.18 if sx > 0 else -0.18), 0, 0.88), mats["cardboard_kraft"], col, rot=(0, -0.65 if sx > 0 else 0.65, 0))
        for sy in (-0.46, 0.46):
            make_box(f"Cb_WY{sy}", 1.15, 0.04, 0.76, (-0.75, sy, 0.40), mats["cardboard_kraft"], col)
        # Cutaway sinusoidal corrugated board cross-section
        make_box("Cb_Bot", 1.45, 0.95, 0.045, (0.95, 0, 0.14), mats["cardboard_kraft"], col)
        make_box("Cb_Top", 1.45, 0.95, 0.045, (0.95, 0, 0.46), mats["cardboard_kraft"], col)
        for fi in range(14):
            t0 = fi / 13.0
            x0 = 0.28 + t0 * 1.34
            z0 = 0.30 + 0.12 * math.sin(fi * math.pi)
            if fi < 13:
                x1 = 0.28 + ((fi + 1) / 13.0) * 1.34
                z1 = 0.30 + 0.12 * math.sin((fi + 1) * math.pi)
                mid_x, mid_z = (x0 + x1) * 0.5, (z0 + z1) * 0.5
                ang = math.atan2(z1 - z0, x1 - x0)
                make_box(f"Cb_Fl{fi}", math.hypot(x1 - x0, z1 - z0) + 0.02, 0.93, 0.032, (mid_x, 0, mid_z), mats["cardboard_flute"], col, rot=(0, -ang, 0))
        cam = ((-3.9, -4.4, 2.25), (0.05, 0.0, 0.45), 42.0)
        anchors = {"crown": (-0.75, 0.0, 0.92), "mid": (0.95, -0.45, 0.30), "base": (-1.3, -0.46, 0.06)}

    elif fid == "W27":  # Paper Ream Stack + Curled Sheet + Jumbo Paper Roll
        for i in range(14):
            dx = 0.015 * math.sin(i * 0.9)
            dy = 0.015 * math.cos(i * 0.7)
            make_box(f"Pp_S{i}", 1.35, 1.02, 0.028, (-0.52 + dx, dy, 0.02 + i * 0.036), mats["paper_rag"], col)
        # Gently curled top blueprint/sheet arc
        for ci in range(8):
            ang = ci * 0.18
            make_box(f"Pp_Curl{ci}", 0.18, 1.02, 0.014, (0.05 + ci * 0.08, 0.0, 0.54 + 0.06 * ci * ci * 0.3), mats["paper_ink"], col, rot=(0, -ang, 0))
        make_cyl("Pp_Roll", 0.42, 1.18, (1.02, 0.08, 0.42), mats["paper_rag"], col, verts=32, rot=(math.pi * 0.5, 0, 0))
        make_cyl("Pp_Core", 0.16, 1.24, (1.02, 0.08, 0.42), mats["cardboard_kraft"], col, verts=22, rot=(math.pi * 0.5, 0, 0))
        cam = ((-3.8, -4.1, 2.25), (0.12, 0.0, 0.38), 44.0)
        anchors = {"crown": (1.02, 0.08, 0.84), "mid": (0.28, -0.42, 0.62), "base": (-1.18, -0.51, 0.06)}

    elif fid == "W28":  # Metals & Alloys Specimen Array
        make_box("Mt_Base", 2.9, 1.95, 0.12, (0, 0, 0.06), mats["dark_steel"], col, bevel=0.015)
        # Wide-flange Steel I-Beam
        make_box("Mt_IB_W", 1.15, 0.08, 0.64, (-0.72, 0.28, 0.44), mats["steel_struct"], col)
        make_box("Mt_IB_T", 1.15, 0.46, 0.07, (-0.72, 0.28, 0.74), mats["steel_struct"], col, bevel=0.008)
        make_box("Mt_IB_B", 1.15, 0.46, 0.07, (-0.72, 0.28, 0.15), mats["steel_struct"], col, bevel=0.008)
        # Copper Billet & Brass Hex Ingot
        make_cyl("Mt_Cu", 0.20, 0.96, (0.42, 0.35, 0.60), mats["copper_raw"], col, verts=28)
        make_cyl("Mt_Br", 0.24, 0.62, (0.98, 0.28, 0.43), mats["brass_alloy"], col, verts=6)
        # Welded Aluminum Pipe Flange & Anodized Plate
        make_cyl("Mt_Fl", 0.34, 0.12, (-0.52, -0.52, 0.18), mats["aluminum_brushed"], col, verts=28)
        make_cyl("Mt_FlP", 0.16, 0.38, (-0.52, -0.52, 0.38), mats["aluminum_brushed"], col, verts=24)
        make_box("Mt_Pl", 0.95, 0.62, 0.12, (0.58, -0.52, 0.18), mats["anodized_navy"], col, bevel=0.01)
        cam = ((-4.1, -4.3, 2.35), (0.0, 0.0, 0.45), 42.0)
        anchors = {"crown": (0.42, 0.35, 1.08), "mid": (-0.72, 0.28, 0.74), "base": (-1.38, -0.92, 0.08)}

    elif fid == "W29":  # All Raw Materials & Minerals
        make_box("Rm_Base", 2.9, 2.0, 0.12, (0, 0, 0.06), mats["concrete"], col, bevel=0.02)
        # Quartz Crystal Cluster
        for i, (cx, cy, h, r, rx, ry, m) in enumerate([
            (-0.78, 0.22, 0.95, 0.16, 0.12, -0.18, "ore_crystal"),
            (-0.56, 0.02, 0.72, 0.13, -0.25, 0.22, "ore_quartz"),
            (-0.98, 0.05, 0.58, 0.12, 0.28, 0.15, "ore_crystal"),
            (-0.72, 0.42, 0.62, 0.11, -0.15, -0.26, "ore_quartz"),
        ]):
            make_cyl(f"Rm_Cr{i}", r, h, (cx, cy, 0.12 + h * 0.45), mats[m], col, verts=6, rot=(rx, ry, 0), r_top=0.01)
        # Kiln Timber Logs
        for ly, lz in ((0.42, 0.26), (0.02, 0.26), (0.22, 0.54)):
            make_cyl(f"Rm_Log_{ly}_{lz}", 0.18, 1.15, (0.62, ly, lz), mats["bark_oak"], col, verts=16, rot=(0, math.pi * 0.5, 0))
        # Granite Core & Cullet Chunks
        make_cyl("Rm_Gr", 0.26, 0.48, (0.25, -0.58, 0.36), mats["ore_granite"], col, verts=22)
        for ci in range(5):
            make_sphere(f"Rm_Cu{ci}", 0.14, (-0.35 + ci * 0.14, -0.55 + (ci % 2) * 0.16, 0.22), mats["glass_cullet"], col, subdiv=0, smooth=False)
        cam = ((-4.1, -4.3, 2.35), (0.0, 0.0, 0.45), 42.0)
        anchors = {"crown": (-0.78, 0.22, 1.05), "mid": (0.62, 0.22, 0.68), "base": (-1.38, -0.95, 0.08)}

    elif fid == "W30":  # Fire & Combustion Plume
        bg = "dark"
        make_cyl("Fr_Ring", 0.85, 0.18, (0, 0, 0.09), mats["dark_steel"], col, verts=24)
        for li in range(3):
            a = li * math.tau / 3
            make_cyl(f"Fr_Log{li}", 0.11, 1.15, (0, 0, 0.24), mats["bark_oak"], col, rot=(0.15, math.pi * 0.46, a))
        for i in range(6):
            a = i * math.tau / 6
            make_cyl(f"Fr_Out{i}", 0.36, 1.25 + (i % 2) * 0.38, (math.cos(a) * 0.26, math.sin(a) * 0.26, 0.88), mats["fire_outer"], col, verts=14, rot=(math.sin(a) * 0.24, -math.cos(a) * 0.24, 0), r_top=0.02)
        make_cyl("Fr_Core", 0.20, 0.92, (0, 0, 0.68), mats["fire_core"], col, verts=14, r_top=0.02)
        for si in range(7):
            make_sphere(f"Fr_Smk{si}", 0.24 + si * 0.055, (0.08 * math.sin(si * 1.4), 0.08 * math.cos(si * 1.1), 1.68 + si * 0.26), mats["smoke_plume"], col, subdiv=2)
        cam = ((-4.8, -5.0, 2.25), (0.0, 0.0, 1.62), 34.0)
        anchors = {"crown": (0.0, 0.0, 3.25), "mid": (0.28, -0.22, 0.92), "base": (-0.82, -0.2, 0.14)}

    elif fid == "W31":  # Clouds & Weather Deck
        bg = "dark"
        rng = random.Random(77)
        for i in range(20):
            cx, cy = rng.uniform(-1.55, 1.55), rng.uniform(-0.85, 0.85)
            make_sphere(f"Cl_B{i}", rng.uniform(0.38, 0.62), (cx, cy, 0.85 + rng.uniform(-0.08, 0.12)), mats["cloud_storm"], col, subdiv=2, scale=(1.35, 1.1, 0.52))
        for i in range(18):
            cx, cy = rng.uniform(-1.15, 1.15), rng.uniform(-0.55, 0.55)
            rad = math.hypot(cx * 0.8, cy)
            make_sphere(f"Cl_T{i}", rng.uniform(0.36, 0.68), (cx, cy, 1.25 + max(0.0, 0.95 - rad * 0.55)), mats["cloud_puff"], col, subdiv=2, scale=(1.1, 1.0, 0.88))
        cam = ((-4.6, -4.8, 2.15), (0.0, 0.0, 1.25), 40.0)
        anchors = {"crown": (0.0, 0.0, 2.38), "mid": (1.15, -0.4, 1.08), "base": (-1.45, -0.5, 0.72)}

    elif fid == "W32":  # Lightning & Electrical Discharge
        bg = "dark"
        def zf(u, v):
            return 0.28 + 0.25 * math.exp(-(u * u + v * v) * 9.0) + 0.08 * math.sin(u * 12) * math.cos(v * 12)
        make_heightfield("Lt_Ground", 3.0, 2.4, 18, 16, zf, mats["terrain_rock"], col, base_z=-0.04)
        for i in range(12):
            a = i * math.tau / 12
            make_sphere(f"Lt_Cl{i}", 0.52 if i % 2 == 0 else 0.42, (math.cos(a) * 0.75 * (i % 2 + 0.3), math.sin(a) * 0.48, 2.95 + 0.12 * (i % 3)), mats["cloud_storm"], col, subdiv=2, scale=(1.4, 1.0, 0.48))
        _build_lightning_bolt("Lt", (0.0, 0.0, 2.75), (0.05, 0.0, 0.52), mats, col, seed=91, depth=2, r_main=0.055)
        make_sphere("Lt_Hit", 0.18, (0.05, 0.0, 0.54), mats["lightning_core"], col, subdiv=1)
        cam = ((-5.4, -5.8, 2.18), (0.0, 0.0, 1.65), 34.0)
        anchors = {"crown": (0.0, 0.0, 3.08), "mid": (0.28, 0.0, 1.65), "base": (0.05, 0.0, 0.54)}

    elif fid == "W00":  # FLAGSHIP COMPOSITE LIVING WORLD DIORAMA!
        bg = "dark"
        # Terrain base with valley river channel
        def zf(u, v):
            river = -0.35 * math.exp(-((u + 0.02) * 5.2) ** 2)
            ridge = 0.85 * max(0.0, (-u - 0.12)) ** 1.3 * (0.65 + 0.35 * math.cos(v * 3.8))
            east = 0.18 * (u > 0.12)
            return river + ridge + east + 0.04 * math.sin(u * 14) * math.cos(v * 14)
        make_heightfield("DW_Terr", 6.8, 5.4, 34, 28, zf, mats["terrain_meadow"], col, base_z=-0.42)
        make_box("DW_Water", 1.35, 5.36, 0.18, (-0.08, 0, -0.14), mats["water_ocean"], col)
        # Road + Cable-stayed bridge crossing river
        make_box("DW_Road", 6.75, 0.72, 0.09, (0, -1.35, 0.24), mats["asphalt"], col)
        for px in (-0.82, 0.72):
            make_box(f"DW_BP{px}", 0.16, 0.86, 1.35, (px, -1.35, 0.72), mats["concrete"], col)
            for ci in (1, 2, 3):
                make_rod(f"DW_BC{px}_{ci}", (px, -1.68, 1.32 - ci * 0.14), (px + (0.24 * ci if px < 0 else -0.24 * ci), -1.68, 0.29), 0.012, mats["aluminum_brushed"], col, verts=6)
        _build_car_mini("DW_Car", (1.65, -1.35, 0.29), 0.34, mats, col, body_mat="paint_cobalt")
        _build_car_mini("DW_Car2", (-1.55, -1.35, 0.29), 0.34, mats, col, body_mat="paint_crimson", rot_z=math.pi)
        # Skyscraper (right) + House (left-mid) + Telecom Tower
        make_box("DW_Sky1", 1.15, 1.10, 2.35, (2.25, 0.85, 1.35), mats["glass_arch"], col, bevel=0.02)
        make_box("DW_Sky2", 0.82, 0.78, 1.15, (2.25, 0.85, 3.05), mats["glass_arch"], col, bevel=0.02)
        for z in (0.95, 1.45, 1.95, 2.45, 2.95, 3.45):
            w = 1.20 if z < 2.6 else 0.86
            make_box(f"DW_SB{z}", w, w - 0.05, 0.045, (2.25, 0.85, z), mats["anodized_navy"], col)
        make_box("DW_Hs", 1.05, 0.85, 0.58, (-1.85, 0.65, 0.56), mats["stucco_warm"], col, bevel=0.02)
        make_box("DW_HsR", 1.18, 0.96, 0.12, (-1.85, 0.65, 0.90), mats["slate_roof"], col)
        # Elevated glowing Air Bridge linking skyscraper to ridge landing pad + eVTOL!
        make_box("DW_AB", 3.95, 0.44, 0.09, (0.15, 0.85, 1.88), mats["dark_steel"], col)
        for sy in (0.63, 1.07):
            make_box(f"DW_ABG{sy}", 3.95, 0.035, 0.04, (0.15, sy, 1.94), mats["cyan_skyguide"], col)
        make_cyl("DW_ABP", 0.14, 1.85, (-1.45, 0.85, 0.95), mats["concrete"], col)
        make_cyl("DW_ABPad", 0.46, 0.07, (-1.45, 0.85, 1.94), mats["cyan_skyguide"], col)
        _build_evtol_mini("DW_Air", (-0.15, 0.85, 2.38), 0.36, mats, col, rot_z=0.28)
        # Trees + Shrubs + Campfire beacon
        for idx, (tx, ty, tz, con) in enumerate([(-2.55, -0.35, 0.42, True), (-1.15, -0.25, 0.22, False), (1.35, -0.25, 0.18, False), (2.75, -0.85, 0.18, True)]):
            _build_tree_mini(f"DW_T{idx}", (tx, ty, tz), 0.52, mats, col, seed=10 + idx, conifer=con)
        make_cyl("DW_FC", 0.14, 0.52, (1.15, 1.78, 0.42), mats["fire_core"], col, r_top=0.02)
        make_cyl("DW_FO", 0.20, 0.65, (1.15, 1.78, 0.46), mats["fire_outer"], col, r_top=0.02)
        # Storm Cloud + Forked Lightning Bolt on far ridge!
        for i, (cx, cy, cz, r) in enumerate([(-2.2, 1.8, 3.65, 0.56), (-1.55, 1.85, 3.78, 0.62), (-0.95, 1.7, 3.55, 0.48)]):
            make_sphere(f"DW_Cl{i}", r, (cx, cy, cz), mats["cloud_storm"], col, subdiv=2, scale=(1.35, 0.9, 0.48))
        _build_lightning_bolt("DW_Lt", (-1.65, 1.8, 3.35), (-1.65, 1.75, 0.62), mats, col, seed=404, depth=1, r_main=0.042)
        cam = ((-6.8, -7.2, 3.65), (0.15, 0.25, 1.25), 34.0)
        anchors = {"crown": (2.25, 0.85, 3.62), "mid": (-0.15, 0.85, 2.55), "base": (-1.65, 1.75, 0.62)}

    return anchors, cam, bg


def setup_scene_lighting(cam_tuple, bg_style="light", mats=None):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 3
    sc.cycles.transparent_max_bounces = 4
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass

    world = bpy.data.worlds.new("World")
    sc.world = world
    world.use_nodes = True
    bg_n = world.node_tree.nodes.get("Background")
    if bg_n:
        bg_n.inputs["Color"].default_value = (0.14, 0.17, 0.23, 1.0) if bg_style == "dark" else (0.78, 0.81, 0.86, 1.0)
        bg_n.inputs["Strength"].default_value = 0.65 if bg_style == "dark" else 0.78

    # Key, Fill, Rim Area Lights
    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    add_area("Key", (-5.5, -4.8, 6.2), (0, 0, 0.8), 380.0 if bg_style == "dark" else 420.0, 4.8, (1.0, 0.97, 0.92))
    add_area("Fill", (5.8, -3.2, 3.6), (0, 0, 0.8), 185.0, 5.2, (0.78, 0.88, 1.0))
    add_area("Rim", (2.8, 5.8, 4.5), (0, 0, 0.9), 260.0, 4.2, (0.85, 0.94, 1.0))

    # Shadow Catcher
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=14.0)
    me = bpy.data.meshes.new("ShadowFloor")
    bm.to_mesh(me)
    bm.free()
    fl = bpy.data.objects.new("ShadowFloor", me)
    fl.location = (0, 0, -0.06)
    fl.is_shadow_catcher = True
    if mats and "shadow_floor" in mats:
        fl.data.materials.append(mats["shadow_floor"])
    sc.collection.objects.link(fl)

    loc, tgt, lens = cam_tuple
    cd = bpy.data.cameras.new("MainCam")
    cd.lens = lens
    cd.clip_start = 0.05
    cd.clip_end = 100.0
    co = bpy.data.objects.new("MainCam", cd)
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co
    return co


def render_family(fid: str, out_dir: Path, res_x: int, res_y: int, samples: int, threads: int = 2):
    t0 = time.perf_counter()
    clear_scene()
    mats = wm.make_world_materials()
    anchors_3d, cam_tuple, bg_style = build_world_family(fid, mats)
    cam = setup_scene_lighting(cam_tuple, bg_style, mats)
    sc = bpy.context.scene
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.cycles.samples = samples
    sc.render.threads_mode = "FIXED"
    sc.render.threads = threads

    raw_p = out_dir / f"raw_{fid}.png"
    sc.render.use_freestyle = False
    sc.render.filepath = str(raw_p)
    bpy.ops.render.render(write_still=True)

    anchors_2d = {}
    for k, xyz in anchors_3d.items():
        c = world_to_camera_view(sc, cam, Vector(xyz))
        anchors_2d[k] = [round(c.x * res_x, 1), round((1.0 - c.y) * res_y, 1)]
    (out_dir / f"anchors_{fid}.json").write_text(json.dumps({"fid": fid, "res": [res_x, res_y], "bg": bg_style, "anchors": anchors_2d}, indent=2))

    # Crisp white Freestyle CAD edge pass on black
    line_p = out_dir / f"lines_{fid}.png"
    for obj in list(sc.objects):
        if obj.name == "ShadowFloor":
            obj.hide_render = True
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    bg_n = sc.world.node_tree.nodes.get("Background")
    if bg_n:
        bg_n.inputs["Color"].default_value = (0, 0, 0, 1)
        bg_n.inputs["Strength"].default_value = 0.0
    vl = bpy.context.view_layer
    vl.material_override = mats["__fs_black__"]
    sc.cycles.samples = 1
    sc.cycles.use_adaptive_sampling = False
    sc.render.use_freestyle = True
    vl.use_freestyle = True
    fs = vl.freestyle_settings
    fs.crease_angle = math.radians(34.0)
    for ls in list(fs.linesets):
        fs.linesets.remove(ls)
    ls = fs.linesets.new("Edges")
    ls.select_silhouette = True
    ls.select_border = True
    ls.select_crease = True
    ls.select_contour = True
    ls.linestyle.color = (0.94, 0.98, 1.0)
    ls.linestyle.thickness = 1.35
    sc.render.filepath = str(line_p)
    bpy.ops.render.render(write_still=True)

    print(f"[UNIVERSE] {fid} rendered in {time.perf_counter() - t0:.2f}s (bg={bg_style})", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--fids", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default="800x500")
    ap.add_argument("--samples", type=int, default=10)
    ap.add_argument("--threads", type=int, default=2)
    args = ap.parse_args(argv)
    rx, ry = [int(v) for v in args.res.lower().split("x")]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for fid in [x.strip() for x in args.fids.split(",") if x.strip()]:
        render_family(fid, out_dir, rx, ry, args.samples, threads=args.threads)


if __name__ == "__main__":
    main()
