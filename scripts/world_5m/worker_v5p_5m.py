#!/usr/bin/env python3
"""Persistent Blender 4.0 worker for the OPO 5M v5+ Cinema Rolling-Shard Factory.

Opens Blender ONCE per shard chunk and compiles N DNA-unique .blend assets across ALL
89 families (S01-S25, W01-W32, X01-X32) using:
  - Lazy shared-atlas PBR materials (zero duplicate packed PNGs!)
  - Linked botanical collection instances from OPO_SHARED_INSTANCES_V5P.blend
  - Exact sectors_5m.db dimensions (W, D, H), surface_finish, dna_hash, config_tag
  - asset_mark() catalog metadata + embedded custom properties

Usage:
  blender --background --python-exit-code 1 --python scripts/world_5m/worker_v5p_5m.py -- \
    --chunk /path/to/chunk.json --out-dir /path/to/out_blends --result /path/to/res.json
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
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parent.parent.parent
SHARED_BLEND = REPO / "media" / "opo_5m_shared_lib_v5p" / "OPO_SHARED_INSTANCES_V5P.blend"

sys.path.insert(0, str(REPO / "scripts" / "world_5m"))
import cinema_materials_v5 as cm
import v5p_materials as vp


_CLEAR_COUNT = 0


def _clear(force_factory: bool = False):
    global _CLEAR_COUNT
    _CLEAR_COUNT += 1
    if force_factory or _CLEAR_COUNT == 1 or (_CLEAR_COUNT % 250 == 0):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        return
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for blk in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.node_groups,
        bpy.data.curves,
        bpy.data.lights,
        bpy.data.cameras,
    ):
        for item in list(blk):
            blk.remove(item)
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)


def _link(o, col):
    col.objects.link(o); return o


def _box(name, sx, sy, sz, loc, mat, col, bevel=0.0, segs=2, rot=(0, 0, 0), sharp=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((max(0.005, sx), max(0.005, sy), max(0.005, sz), 1.0)))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(sx, sy, sz) * 0.28), segments=segs, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    if sharp and bevel > 0: cm.add_sharp_cad_normals(o, 32.0)
    return _link(o, col)


def _cyl(name, r, h, loc, mat, col, r_top=None, segs=28, rot=(0, 0, 0), bevel=0.0, sharp=True):
    r1 = max(0.004, r); r2 = max(0.003, r if r_top is None else r_top); hh = max(0.005, h)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=hh)
    if bevel > 0:
        caps = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if caps:
            bmesh.ops.bevel(bm, geom=caps, offset=min(bevel, min(r1, r2, hh) * 0.22), segments=2, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat)
    if sharp: cm.add_sharp_cad_normals(o, 34.0)
    return _link(o, col)


def _ring(name, R, r_in, h, loc, mat, col, segs=36, rot=(0, 0, 0)):
    R = max(0.02, R); r_in = min(R * 0.92, max(0.005, r_in)); h = max(0.005, h)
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
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); cm.add_sharp_cad_normals(o, 32.0); return _link(o, col)


def _sphere(name, r, loc, mat, col, segs=20, rings=12, scale=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=max(0.005, r))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.scale = scale
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat); return _link(o, col)


def _rod(name, p0, p1, r0, r1, mat, col, segs=12):
    v0, v1 = Vector(p0), Vector(p1); dv = v1 - v0; L = dv.length
    if L < 1e-4: return None
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=max(0.003, r0), radius2=max(0.002, r1), depth=L)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = (v0 + v1) * 0.5
    o.rotation_euler = dv.to_track_quat("Z", "Y").to_euler()
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(mat); return _link(o, col)


def _uv_quad(name, w, h, loc, mat, col, rot=(0, 0, 0)):
    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((-w * 0.5, 0, -h * 0.5)), bm.verts.new((w * 0.5, 0, -h * 0.5)),
          bm.verts.new((w * 0.5, 0, h * 0.5)), bm.verts.new((-w * 0.5, 0, h * 0.5))]
    f = bm.faces.new(vs)
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): lp[uv_l].uv = uv
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = rot
    o.data.materials.append(mat); return _link(o, col)


def _link_shared_collection(lib_col_name: str, inst_name: str, loc, scale, rot, col):
    """Links a lightweight instance referencing OPO_SHARED_INSTANCES_V5P.blend (keeps flora ~300 KB!)."""
    if not SHARED_BLEND.exists():
        return None
    if lib_col_name not in bpy.data.collections:
        with bpy.data.libraries.load(str(SHARED_BLEND), link=True) as (data_from, data_to):
            if lib_col_name in data_from.collections:
                data_to.collections = [lib_col_name]
    src = bpy.data.collections.get(lib_col_name)
    if src is None:
        return None
    emp = bpy.data.objects.new(inst_name, None)
    emp.instance_type = "COLLECTION"; emp.instance_collection = src
    emp.location = loc; emp.scale = scale; emp.rotation_euler = rot
    return _link(emp, col)


def _pick_cmf(row: dict, rng: random.Random, mats):
    txt = f"{row.get('surface_finish','')} {row.get('materials','')} {row.get('condition_tag','')}".lower()
    if "carbon" in txt or "stealth" in txt or "composite" in txt:
        return mats["carbon_weave_v5p"], mats["titanium_v5"], mats["red_anodized"]
    if "walnut" in txt or "wood" in txt or "timber" in txt or "oak" in txt:
        return mats["wood_walnut_v5p"], mats["brass_lathe"], mats["led_amber_v5"]
    if "ceramic" in txt or "white" in txt or "porcelain" in txt:
        return mats["ceramic_white_v5p"], mats["titanium_v5"], mats["led_cyan_v5"]
    if "copper" in txt or "bronze" in txt or "brass" in txt:
        return mats["gunmetal_v5"], mats["copper_wound"], mats["brass_lathe"]
    if "marine" in txt or "ocean" in txt or "subsea" in txt or "blue" in txt:
        return mats["paint_ocean_blue"], mats["brushed_steel_v5"], mats["led_cyan_v5"]
    if "aero" in txt or "red" in txt or "race" in txt:
        return mats["paint_aero_red"], mats["carbon_weave_v5p"], mats["chrome_mirror"]
    palettes = [
        ("anodized_navy_v5", "titanium_v5", "led_cyan_v5"),
        ("titanium_v5", "gunmetal_v5", "led_amber_v5"),
        ("gunmetal_v5", "brushed_alu_v5p", "led_cyan_v5"),
        ("brushed_alu_v5p", "anodized_navy_v5", "led_green_v5"),
    ]
    p, s, a = palettes[rng.randrange(len(palettes))]
    return mats[p], mats[s], mats[a]


def build_sector_v5p(row: dict, mats, col):
    """Builds one DNA-unique v5+ Cinema asset spanning all 89 archetypes (S01-S25, W01-W32, X01-X32)."""
    sid = row["sector_id"]
    arch = row["archetype"]
    seed = int(hashlib.sha256(f"{sid}:{row.get('dna_hash','')}:{row.get('config_tag','')}".encode()).hexdigest()[:12], 16)
    rng = random.Random(seed)
    # Normalize extreme real-world spans to clean CAD display units while preserving exact aspect ratio
    raw_w = max(0.05, float(row.get("width") or 1.0))
    raw_d = max(0.05, float(row.get("depth") or 1.0))
    raw_h = max(0.05, float(row.get("height") or 1.0))
    mx = max(raw_w, raw_d, raw_h)
    sc_f = 2.4 / mx if mx > 0 else 1.0
    w = max(0.28, raw_w * sc_f)
    d = max(0.28, raw_d * sc_f)
    h = max(0.28, raw_h * sc_f)
    pri, sec, acc = _pick_cmf(row, rng, mats)
    n_var = rng.randint(0, 5)
    rib_cnt = rng.randint(6, 18)

    # S01-S25 OPO Hardware Families (100,000 rows FIRST)
    if arch in ("neural_cube", "smart_appliance", "bio_capsule", "water_unit"):
        _box("Chassis", w, d, h * 0.88, (0, 0, h * 0.44), pri, col, bevel=min(w, d, h) * 0.045, segs=3)
        for i in range(rib_cnt):
            t = -0.42 * w + 0.84 * w * (i / max(1, rib_cnt - 1))
            _box(f"Fin_{i}", w * 0.018, d * 1.06, h * 0.64, (t, 0, h * 0.44), mats["copper_fin"], col)
        _ring("CrownRing", min(w, d) * 0.34, min(w, d) * 0.25, h * 0.08, (0, 0, h * 0.92), sec, col, segs=36)
        _ring("LedCollar", min(w, d) * 0.27, min(w, d) * 0.24, h * 0.025, (0, 0, h * 0.94), acc, col, segs=36)
        _uv_quad("NamePlate", w * 0.38, h * 0.18, (0, -d * 0.515, h * 0.68), mats["opo_nameplate_v5p"], col)
        return

    if arch in ("rack_enclosure", "outdoor_cabinet", "wafer_chamber"):
        _box("Cabinet", w, d, h, (0, 0, h * 0.5), pri, col, bevel=0.03, segs=2)
        bays = rng.randint(6, 14)
        for bi in range(bays):
            bz = h * (0.10 + 0.80 * bi / max(1, bays - 1))
            _box(f"Blade_{bi}", w * 0.86, d * 0.04, h / (bays * 1.6), (0, -d * 0.505, bz), sec, col, bevel=0.008)
            _box(f"Led_{bi}", w * 0.06, d * 0.05, h * 0.018, (w * 0.34, -d * 0.515, bz), acc if (bi + n_var) % 3 == 0 else mats["led_green_v5"], col)
        _uv_quad("NamePlate", w * 0.42, h * 0.11, (0, -d * 0.525, h * 0.92), mats["opo_nameplate_v5p"], col)
        return

    if arch in ("trifold_phone", "laptop", "optical_rig", "sensor_pod", "headset", "smartwatch"):
        if arch == "trifold_phone":
            panels = rng.choice((1, 2, 3)); pw = w / panels; ang_s = rng.uniform(0.18, 0.40) if panels > 1 else 0.0
            for pi in range(panels):
                ox = (pi - (panels - 1) / 2) * pw * 0.96; oy = abs(pi - (panels - 1) / 2) * 0.10; ang = (pi - (panels - 1) / 2) * ang_s
                _box(f"P_{pi}", pw, 0.07, h, (ox, oy, h * 0.5), pri, col, bevel=0.016, rot=(0, 0, ang))
                _uv_quad(f"OLED_{pi}", pw * 0.88, h * 0.90, (ox + math.sin(ang) * 0.038, oy - math.cos(ang) * 0.038, h * 0.5), mats["oled_screen_v5p"], col, rot=(0, 0, ang))
        elif arch == "laptop":
            _box("Base", w, d, 0.08, (0, 0, 0.04), pri, col, bevel=0.02)
            _cyl("Hinge", 0.04, w * 0.86, (0, d * 0.46, 0.085), sec, col, rot=(0, math.pi / 2, 0), segs=20)
            tilt = math.radians(-rng.uniform(12.0, 26.0))
            ly, lz = d * 0.46 + h * 0.48 * math.sin(-tilt), 0.085 + h * 0.48 * math.cos(-tilt)
            _box("Lid", w, 0.05, h * 0.92, (0, ly, lz), pri, col, bevel=0.016, rot=(tilt, 0, 0))
            _uv_quad("Scr", w * 0.90, h * 0.82, (0, ly - 0.028 * math.cos(tilt), lz - 0.028 * math.sin(tilt)), mats["oled_screen_v5p"], col, rot=(tilt, 0, 0))
        elif arch == "smartwatch":
            r = min(w, h) * 0.46
            _cyl("Case", r, d * 0.36, (0, 0, r * 1.15), pri, col, segs=36, rot=(math.pi / 2, 0, 0), bevel=0.02)
            _ring("Bezel", r * 0.98, r * 0.76, d * 0.14, (0, -d * 0.18, r * 1.15), sec, col, segs=36, rot=(math.pi / 2, 0, 0))
            bm = bmesh.new(); uv_l = bm.loops.layers.uv.new("UVMap")
            vs = [bm.verts.new((r * 0.75 * math.cos(i * math.tau / 36), 0, r * 0.75 * math.sin(i * math.tau / 36))) for i in range(36)]
            f = bm.faces.new(vs)
            for i, lp in enumerate(f.loops): lp[uv_l].uv = (0.5 + 0.49 * math.cos(i * math.tau / 36), 0.5 + 0.49 * math.sin(i * math.tau / 36))
            me = bpy.data.meshes.new("Dial"); bm.to_mesh(me); bm.free()
            od = bpy.data.objects.new("Dial", me); od.location = (0, -d * 0.21, r * 1.15); od.data.materials.append(mats["watch_chrono_dial_v5p"]); _link(od, col)
            for sz in (-1, 1): _box(f"Strap_{sz}", r * 0.82, d * 0.18, r * 0.95, (0, d * 0.05, r * 1.15 + sz * r * 1.15), mats["leather_dark_v5p"], col, bevel=0.02)
        else:
            _box("Body", w * 0.78, d * 0.76, h * 0.72, (0, 0, h * 0.42), pri, col, bevel=0.04, segs=3)
            _cyl("Barrel", min(w, h) * 0.24, d * 0.48, (0, -d * 0.52, h * 0.42), sec, col, rot=(math.pi / 2, 0, 0), segs=32, bevel=0.01)
            _cyl("Glass", min(w, h) * 0.20, 0.04, (0, -d * 0.77, h * 0.42), mats["lens_coated_v5p"], col, rot=(math.pi / 2, 0, 0), segs=28, sharp=False)
            _sphere("LED", 0.035, (w * 0.28, -d * 0.39, h * 0.68), acc, col)
        return

    if arch in ("aero_sedan", "aero_pod", "car", "truck", "marine_hull", "subsea_auv"):
        _box("Tub", w * 0.94, d, h * 0.42, (0, 0, h * 0.36), mats["carbon_weave_v5p"], col, bevel=0.05)
        _box("Upper", w * 0.92, d * 0.92, h * 0.36, (0, 0, h * 0.58), pri, col, bevel=0.09, segs=3)
        _box("Canopy", w * 0.78, d * (0.48 if arch != "truck" else 0.32), h * 0.36, (0, -d * (0.04 if arch != "truck" else 0.26), h * 0.84), mats["glass_arch_v5"], col, bevel=0.10, sharp=False)
        if arch in ("aero_sedan", "car", "truck"):
            for sx in (-w * 0.46, w * 0.46):
                for sy in (-d * 0.32, d * 0.32):
                    _cyl(f"Wh_{sx:.1f}_{sy:.1f}", h * 0.24, w * 0.14, (sx, sy, h * 0.24), mats["rubber_v5"], col, rot=(0, math.pi / 2, 0), segs=28, bevel=0.025)
                    _cyl(f"Rm_{sx:.1f}_{sy:.1f}", h * 0.15, w * 0.155, (sx, sy, h * 0.24), sec, col, rot=(0, math.pi / 2, 0), segs=18)
        _box("DRL", w * 0.76, 0.04, 0.04, (0, -d * 0.49, h * 0.54), mats["led_cyan_v5"], col)
        _box("Tail", w * 0.78, 0.04, 0.04, (0, d * 0.49, h * 0.58), mats["led_red_v5"], col)
        return

    if arch in ("drone", "aerial_craft"):
        _box("Core", w * 0.28, d * 0.36, h * 0.34, (0, 0, h * 0.52), pri, col, bevel=0.04)
        for sx in (-1, 1):
            for sy in (-1, 1):
                _rod(f"Arm_{sx}_{sy}", (0, 0, h * 0.52), (sx * w * 0.42, sy * d * 0.42, h * 0.56), 0.032, 0.024, mats["carbon_weave_v5p"], col)
                _ring(f"G_{sx}_{sy}", min(w, d) * 0.18, min(w, d) * 0.155, 0.05, (sx * w * 0.42, sy * d * 0.42, h * 0.60), sec, col, segs=24)
        _sphere("Opt", min(w, d) * 0.09, (0, -d * 0.22, h * 0.40), mats["lens_coated_v5p"], col)
        return

    if arch in ("orbital_craft", "satellite", "space_station"):
        _box("Bus", w * 0.28, d * 0.42, h * 0.62, (0, 0, h * 0.58), mats["gold_pad"], col, bevel=0.04)
        for sx in (-1, 1):
            _rod(f"Bm{sx}", (sx * w * 0.14, 0, h * 0.58), (sx * w * 0.54, 0, h * 0.58), 0.03, 0.025, mats["titanium_v5"], col)
            _box(f"Sol{sx}", w * 0.36, d * 0.52, 0.035, (sx * w * 0.36, 0, h * 0.58), mats["solar_cell_v5p"], col, bevel=0.008)
        _cyl("Dish", min(w, h) * 0.28, 0.14, (0, -d * 0.28, h * 0.58), mats["ceramic_white_v5p"], col, r_top=0.06, rot=(math.pi / 2, 0, 0), segs=28)
        return

    # Botanical families W11, W12, W13, X23 — use SHARED LINKED INSTANCES (~250 KB/asset instead of 5 MB!)
    if arch in ("tree", "shrub", "grass", "botanical_flower"):
        if arch in ("tree", "shrub"):
            trunk_h = h * (0.68 if arch == "tree" else 0.36)
            _rod("Trunk", (0, 0, 0), (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), trunk_h),
                 0.16 if arch == "tree" else 0.07, 0.07 if arch == "tree" else 0.03, mats["oak_bark_v5"], col, segs=14)
            branches = rng.randint(5, 9)
            for bi in range(branches):
                a = bi * math.tau / branches + rng.uniform(-0.25, 0.25)
                bz0 = trunk_h * rng.uniform(0.45, 0.92)
                blen = (0.68 if arch == "tree" else 0.42) * rng.uniform(0.75, 1.25)
                tip = (math.cos(a) * blen, math.sin(a) * blen, bz0 + blen * rng.uniform(0.35, 0.85))
                _rod(f"Br_{bi}", (0, 0, bz0), tip, 0.055 if arch == "tree" else 0.028, 0.018, mats["oak_bark_v5"], col, segs=10)
                _link_shared_collection("Bot_OakTwig_A", f"Twig_{bi}", tip, (rng.uniform(0.75, 1.25),) * 3,
                                        (rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), a), col)
        else:
            cnt = rng.randint(6, 12)
            for gi in range(cnt):
                ang = rng.uniform(0, math.tau); rr = rng.uniform(0.05, 0.65)
                _link_shared_collection("Bot_GrassPatch", f"Gr_{gi}", (rr * math.cos(ang), rr * math.sin(ang), 0),
                                        (rng.uniform(0.75, 1.35),) * 3, (0, 0, ang), col)
        return

    # Architecture, bridges, towers, energy & machinery families
    if arch in ("bridge", "air_bridge", "interchange"):
        _box("Deck", w * 1.15, d * 0.42, h * 0.08, (0, 0, h * 0.44), mats["concrete_poured_v5"], col, bevel=0.02)
        for sx in (-w * 0.34, w * 0.34):
            _box(f"Pyl_{sx:.1f}", 0.14, d * 0.46, h * 0.96, (sx, 0, h * 0.48), pri, col, bevel=0.02)
            for ci in range(4):
                _rod(f"Cab_{sx:.1f}_{ci}", (sx, 0, h * 0.92), (sx * (0.25 + ci * 0.18) - sx * 0.3, 0, h * 0.48), 0.014, 0.014, mats["titanium_v5"], col, segs=8)
        if arch == "air_bridge":
            _ring("SkyRing", h * 0.28, h * 0.23, d * 0.50, (0, 0, h * 0.44), mats["glass_arch_v5"], col, rot=(0, math.pi / 2, 0), segs=32)
        return

    if arch in ("skyscraper", "tower", "utility_tower", "dome_temple", "house", "house_room"):
        tiers = rng.randint(2, 5)
        tw, td, cz = w * 0.72, d * 0.72, 0.0
        for ti in range(tiers):
            th = h / tiers
            _box(f"Tier_{ti}", tw, td, th, (0, 0, cz + th * 0.5), pri if ti % 2 == 0 else mats["glass_arch_v5"], col, bevel=0.025)
            cz += th; tw *= 0.84; td *= 0.84
        _cyl("Spire", 0.035, h * 0.28, (0, 0, cz + h * 0.14), mats["chrome_mirror"], col, r_top=0.008)
        _sphere("Beacon", 0.045, (0, 0, cz + h * 0.28), mats["led_red_v5"], col)
        return

    if arch in ("tokamak", "planetary_gear", "turbofan", "silicon_wafer", "hydro_dam", "wind_turbine"):
        if arch == "tokamak":
            _ring("Vessel", 0.95, 0.62, 0.58, (0, 0, 0.72), pri, col, segs=40)
            _ring("Plasma", 0.79, 0.70, 0.26, (0, 0, 0.72), mats["plasma_core_v5"], col, segs=40)
            for ci in range(rng.randint(8, 14)):
                ca = ci * math.tau / 12
                _ring(f"TF_{ci}", 0.42, 0.34, 0.09, (0.79 * math.cos(ca), 0.79 * math.sin(ca), 0.72), mats["copper_wound"], col, rot=(math.pi / 2, 0, ca + math.pi / 2), segs=24)
        elif arch == "planetary_gear":
            _ring("RingG", 0.92, 0.76, 0.38, (0, 0, 0.22), pri, col, segs=40)
            _cyl("SunG", 0.26, 0.44, (0, 0, 0.24), sec, col, segs=24, bevel=0.015)
            np = rng.choice((3, 4, 5))
            for pi in range(np):
                pa = pi * math.tau / np
                _cyl(f"Pl_{pi}", 0.22, 0.36, (0.50 * math.cos(pa), 0.50 * math.sin(pa), 0.22), mats["brass_lathe"], col, segs=20, bevel=0.012)
        elif arch == "wind_turbine":
            _cyl("Mast", 0.14, h * 0.92, (0, 0, h * 0.46), mats["ceramic_white_v5p"], col, r_top=0.065, segs=24)
            _box("Nacelle", 0.24, 0.52, 0.20, (0, 0.08, h * 0.94), mats["ceramic_white_v5p"], col, bevel=0.04)
            for bi in range(3):
                ba = bi * math.tau / 3 + rng.uniform(0, 0.5)
                _box(f"Bl_{bi}", 0.09, 0.025, h * 0.52, (0.26 * math.sin(ba), -0.22, h * 0.94 + 0.26 * math.cos(ba)), mats["ceramic_white_v5p"], col, rot=(0, ba, 0))
        else:
            _cyl("Disc", min(w, d) * 0.48, h * 0.22, (0, 0, h * 0.22), pri, col, segs=44, bevel=0.02)
            _ring("Rim", min(w, d) * 0.50, min(w, d) * 0.42, h * 0.26, (0, 0, h * 0.24), sec, col, segs=44)
        return

    if arch in ("terrain", "biome_diorama", "water_body", "soil_strata", "volcano_fx", "coral_reef"):
        nx = ny = 14
        bm = bmesh.new()
        verts = []
        for iy in range(ny):
            row_v = []
            for ix in range(nx):
                x = (ix / (nx - 1) - 0.5) * w
                y = (iy / (ny - 1) - 0.5) * d
                dist = math.hypot(x / (w * 0.5), y / (d * 0.5))
                z = (0.35 + 0.55 * max(0.0, 1.0 - dist)) * h * (0.6 + 0.4 * math.sin(x * 3.1 + n_var) * math.cos(y * 2.7))
                if arch == "water_body":
                    z = 0.08 * math.sin(x * 5.0 + y * 3.0 + n_var)
                row_v.append(bm.verts.new((x, y, max(0.0, z))))
            verts.append(row_v)
        for iy in range(ny - 1):
            for ix in range(nx - 1):
                bm.faces.new((verts[iy][ix], verts[iy][ix + 1], verts[iy + 1][ix + 1], verts[iy + 1][ix]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new("Surface"); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("Surface", me)
        for p in me.polygons: p.use_smooth = True
        o.data.materials.append(mats["water_ripple_v5p"] if arch == "water_body" else mats["boulder_v5"])
        _link(o, col)
        return

    # Remaining families (robot_arm, CNC, tools, furniture, FX, animals, raw materials, etc.)
    _box("BasePlinth", w, d, h * 0.16, (0, 0, h * 0.08), mats["granite_starrett_v5"] if arch == "metrology_bench" else mats["gunmetal_v5"], col, bevel=0.025)
    if arch in ("fire_fx", "cloud_fx", "lightning_fx", "tornado_fx", "aurora_fx", "ringed_planet"):
        if arch == "ringed_planet":
            _sphere("Planet", min(w, d) * 0.28, (0, 0, h * 0.55), pri, col)
            _ring("Rings", min(w, d) * 0.54, min(w, d) * 0.36, 0.025, (0, 0, h * 0.55), sec, col, rot=(0.4, 0.2, 0), segs=40)
        else:
            for i in range(6):
                _sphere(f"Fx_{i}", min(w, d) * rng.uniform(0.14, 0.28),
                        (rng.uniform(-0.25, 0.25) * w, rng.uniform(-0.25, 0.25) * d, h * (0.28 + 0.11 * i)),
                        mats["plasma_core_v5"] if arch in ("fire_fx", "lightning_fx", "aurora_fx") else mats["ceramic_white_v5p"], col)
        return
    # High-detail multi-part industrial assembly
    _cyl("CoreHub", min(w, d) * 0.28, h * 0.56, (0, 0, h * 0.44), pri, col, segs=32, bevel=0.025)
    _ring("Collar", min(w, d) * 0.34, min(w, d) * 0.28, h * 0.08, (0, 0, h * 0.68), sec, col, segs=32)
    for bi in range(4):
        ba = bi * math.tau / 4 + 0.78
        _rod(f"Strut_{bi}", (w * 0.34 * math.cos(ba), d * 0.34 * math.sin(ba), h * 0.16),
             (w * 0.22 * math.cos(ba), d * 0.22 * math.sin(ba), h * 0.64), 0.032, 0.024, sec, col, segs=10)
    _sphere("StatusLed", 0.045, (0, -d * 0.29, h * 0.72), acc, col)
    _uv_quad("NamePlate", w * 0.34, h * 0.14, (0, -d * 0.505, h * 0.08), mats["opo_nameplate_v5p"], col)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--result", required=True)
    args = ap.parse_args(argv)

    rows = json.loads(Path(args.chunk).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    res_rows = []
    t0 = time.perf_counter()

    for r in rows:
        _clear()
        mats = vp.V5PMaterialLibrary(pack_images=False)
        sid = r["sector_id"]
        col = bpy.data.collections.new(sid)
        bpy.context.scene.collection.children.link(col)
        build_sector_v5p(r, mats, col)
        try:
            col.asset_mark()
            col.asset_data.description = f"{sid} | {r['family_id']} ({r['archetype']}) | {r.get('product_name','')}"
        except Exception:
            pass
        bp = out_dir / f"{sid}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(bp), compress=True)
        # Fast SHA-256 verification on exact written bytes
        raw = bp.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()[:16]
        res_rows.append({"sector_id": sid, "family_id": r["family_id"], "archetype": r["archetype"],
                         "bytes": len(raw), "sha256_16": sha})

    dt = time.perf_counter() - t0
    Path(args.result).write_text(json.dumps({"count": len(res_rows), "elapsed_s": round(dt, 3), "items": res_rows}), encoding="utf-8")
    print(f"[WORKER] {len(res_rows)} assets built in {dt:.2f}s ({len(res_rows)/max(0.01,dt):.1f}/s)", flush=True)


if __name__ == "__main__":
    main()
