#!/usr/bin/env python3
"""High-Detail Blender 4.0 procedural 3D builder & Cycles+Freestyle renderer
for all 32 Wave 2 Universe families (X01-X32) + X00_MEGA_CITY_SHOWCASE.

Zero image_gen: builds true multi-part CAD-grade 3D meshes (curved arch-gravity
dams, superconducting tokamak fusion coils with glowing plasma ring, solar
heliostat power tower, offshore jacket wind turbine, sleek bullet maglev train,
ISO container cargo ship, arched hangar/vertiport, rotating torus space station,
6-axis industrial robot arm, cutaway 24-blade turbofan jet engine, meshing
planetary gear train, 300mm wafer + chiplet CPU, classical colonnaded rotunda,
multi-level highway interchange & tunnel, geodesic vertical farm, waterfall
kitchen cutaway, brushless drill & caliper kit, open-lid grand piano, dual-boiler
espresso machine, binocular microscope, coral reef ecosystem, amanita fungi
cluster, layered lotus flower, gliding manta ray, double-helix DNA + nanotube,
interlaced warp/weft woven textile, borosilicate flask & porcelain vessels,
6-layer sedimentary fossil strata cube, twisted debris tornado, erupting volcano
with lava rivers, Saturn-like ringed planet & moon, glowing aurora mountain peak).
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
sys.path.insert(0, str(HERE.parent / "universe_2p5m"))
import blender_universe as bu
import hd_materials as hm

make_box = bu.make_box
make_cyl = bu.make_cyl
make_ring = bu.make_ring
make_sphere = bu.make_sphere
make_rod = bu.make_rod
make_heightfield = bu.make_heightfield
make_col = bu.make_col
link = bu.link
assign_mat = bu.assign_mat
add_edge_split = bu.add_edge_split


def make_torus(name, R, r, loc, mat, col, seg_u=40, seg_v=18, rot=(0, 0, 0)):
    bm = bmesh.new()
    rings = []
    for iu in range(seg_u):
        u = iu * math.tau / seg_u
        cu, su = math.cos(u), math.sin(u)
        ring = []
        for iv in range(seg_v):
            v = iv * math.tau / seg_v
            cv, sv = math.cos(v), math.sin(v)
            x = (R + r * cv) * cu
            y = (R + r * cv) * su
            z = r * sv
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for iu in range(seg_u):
        in_ = (iu + 1) % seg_u
        for iv in range(seg_v):
            ivn = (iv + 1) % seg_v
            bm.faces.new((rings[iu][iv], rings[in_][iv], rings[in_][ivn], rings[iu][ivn]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    for p in me.polygons:
        p.use_smooth = True
    assign_mat(obj, mat)
    link(obj, col)
    return obj


def make_gear(name, r_pitch, teeth, thickness, bore_r, loc, mat, col):
    make_ring(f"{name}_Rim", r_pitch * 0.90, bore_r, thickness, loc, mat, col, verts=max(24, teeth * 2))
    ox, oy, oz = loc
    for i in range(teeth):
        a = i * math.tau / teeth
        tx = ox + math.cos(a) * r_pitch * 0.96
        ty = oy + math.sin(a) * r_pitch * 0.96
        tw = (math.tau * r_pitch / teeth) * 0.44
        make_box(f"{name}_T{i}", r_pitch * 0.22, tw, thickness * 0.98, (tx, ty, oz), mat, col, rot=(0, 0, a))


def make_ribbon(name, pts_bot, pts_top, mat, col):
    bm = bmesh.new()
    vb = [bm.verts.new(p) for p in pts_bot]
    vt = [bm.verts.new(p) for p in pts_top]
    for i in range(len(vb) - 1):
        bm.faces.new((vb[i], vb[i + 1], vt[i + 1], vt[i]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    for p in me.polygons:
        p.use_smooth = True
    assign_mat(obj, mat)
    link(obj, col)
    return obj


def build_wave2_family(fid: str, mats: dict):
    col = make_col(f"HD_{fid}")
    anchors = {"crown": (0.0, 0.0, 1.5), "mid": (0.6, -0.4, 0.8), "base": (-0.8, -0.6, 0.1)}
    cam = ((4.6, -4.8, 2.55), (0.0, 0.0, 0.85), 42.0)
    bg = "light"

    if fid == "X01":  # Hydroelectric Arch-Gravity Dam
        make_box("Dm_Res", 3.6, 1.65, 1.38, (0, 0.95, 0.69), mats["water_ocean"], col)
        make_box("Dm_Tail", 3.6, 1.25, 0.18, (0, -1.05, 0.09), mats["water_ocean"], col)
        for i in range(15):
            t = (i / 14.0) - 0.5
            x = t * 3.55
            y = -0.35 + 0.65 * (1.0 - 4.0 * t * t) * 0.65
            ang = math.atan2(-1.6 * t, 1.0)
            make_box(f"Dm_Seg{i}", 0.34, 0.52, 1.72, (x, y, 0.86), mats["concrete"], col, rot=(0.14, 0, ang), bevel=0.015)
        for sx in (-1.55, 1.55):
            make_box(f"Dm_Cliff{sx}", 0.95, 3.0, 2.1, (sx, 0.0, 1.05), mats["terrain_rock"], col, bevel=0.04)
        for gx in (-0.48, 0.0, 0.48):
            make_box(f"Dm_Sp{gx}", 0.30, 0.18, 1.56, (gx, -0.25, 0.78), mats["foam_white"], col, rot=(0.34, 0, 0))
            make_cyl(f"Dm_Pen{gx}", 0.14, 0.45, (gx, -0.68, 0.25), mats["steel_struct"], col, rot=(math.pi * 0.5, 0, 0))
        make_box("Dm_Road", 3.4, 0.34, 0.10, (0, 0.05, 1.76), mats["asphalt"], col)
        cam = ((4.8, -5.2, 2.75), (0.0, 0.0, 0.82), 40.0)
        anchors = {"crown": (0.0, 0.05, 1.82), "mid": (0.48, -0.25, 0.92), "base": (-0.95, -1.25, 0.16)}

    elif fid == "X02":  # Fusion Tokamak Reactor (Cutaway w/ Glowing Plasma Ring)
        bg = "dark"
        make_cyl("Tk_Plinth", 1.85, 0.22, (0, 0, 0.11), mats["concrete"], col, verts=32)
        make_cyl("Tk_Sol", 0.34, 2.15, (0, 0, 1.32), mats["copper_raw"], col, verts=24)
        make_torus("Tk_Plasma", 0.96, 0.26, (0, 0, 1.28), mats["plasma_tokamak"], col, seg_u=44, seg_v=20)
        make_torus("Tk_Div", 0.96, 0.34, (0, 0, 0.78), mats["dark_steel"], col, seg_u=36, seg_v=14)
        for i in range(12):
            a = i * math.tau / 12
            if 0.2 < a < 1.35:
                continue  # cutaway viewing window into plasma!
            rx, ry = math.cos(a) * 0.96, math.sin(a) * 0.96
            make_torus(f"Tk_C{i}", 0.72, 0.08, (rx, ry, 1.28), mats["anodized_navy"], col, seg_u=28, seg_v=12, rot=(math.pi * 0.5, 0, a))
            make_box(f"Tk_Leg{i}", 0.14, 0.14, 0.58, (math.cos(a) * 1.48, math.sin(a) * 1.48, 0.45), mats["steel_struct"], col)
        make_ring("Tk_Cryo", 1.62, 1.46, 0.22, (0, 0, 0.35), mats["aluminum_brushed"], col, verts=36)
        cam = ((4.2, 4.3, 2.75), (0.0, 0.0, 1.18), 42.0)
        anchors = {"crown": (0.0, 0.0, 2.38), "mid": (0.68, 0.68, 1.28), "base": (-1.5, -0.5, 0.18)}

    elif fid == "X03":  # Solar CSP Heliostat Power Tower + Mirror Array
        make_box("Sf_Pad", 3.6, 3.6, 0.14, (0, 0, 0.07), mats["terrain_sand"], col)
        make_cyl("Sf_Tower", 0.24, 2.35, (0, 0, 1.32), mats["concrete"], col, verts=20, r_top=0.14)
        make_cyl("Sf_Recv", 0.19, 0.42, (0, 0, 2.66), mats["lava_hot"], col, verts=20)
        make_cyl("Sf_Cap", 0.23, 0.10, (0, 0, 2.92), mats["dark_steel"], col, verts=20)
        for ri, rad in enumerate((0.88, 1.42)):
            cnt = 8 if ri == 0 else 14
            for i in range(cnt):
                a = i * math.tau / cnt
                hx, hy = math.cos(a) * rad, math.sin(a) * rad
                make_cyl(f"Sf_P{ri}_{i}", 0.032, 0.32, (hx, hy, 0.28), mats["steel_struct"], col, verts=8)
                make_box(f"Sf_M{ri}_{i}", 0.38, 0.28, 0.025, (hx, hy, 0.46), mats["solar_cell"], col, rot=(0.48, 0, a + math.pi * 0.5), bevel=0.004)
        cam = ((4.8, -5.0, 3.05), (0.0, 0.0, 1.05), 40.0)
        anchors = {"crown": (0.0, 0.0, 2.92), "mid": (0.88, -0.88, 0.48), "base": (-1.55, -1.55, 0.12)}

    elif fid == "X04":  # Offshore Jacket Wind Turbine
        make_box("Wt_Sea", 2.8, 2.8, 0.24, (0, 0, 0.12), mats["water_ocean"], col)
        for sx in (-0.42, 0.42):
            for sy in (-0.42, 0.42):
                make_rod(f"Wt_J{sx}_{sy}", (sx, sy, 0.0), (sx * 0.55, sy * 0.55, 0.92), 0.055, mats["safety_yellow"], col, verts=10)
        make_cyl("Wt_Deck", 0.56, 0.12, (0, 0, 0.92), mats["safety_yellow"], col, verts=12)
        make_cyl("Wt_Mast", 0.16, 2.65, (0, 0, 2.28), mats["paint_pearl"], col, verts=24, r_top=0.095)
        make_box("Wt_Nac", 0.34, 0.72, 0.28, (0, 0.08, 3.68), mats["paint_pearl"], col, bevel=0.05)
        make_sphere("Wt_Hub", 0.14, (0, -0.34, 3.68), mats["paint_pearl"], col, subdiv=2, scale=(1.0, 1.45, 1.0))
        for bi in range(3):
            a = bi * math.tau / 3 + 0.25
            bx, bz = math.cos(a) * 0.92, math.sin(a) * 0.92
            make_box(f"Wt_Bl{bi}", 1.82, 0.045, 0.14, (bx, -0.36, 3.68 + bz), mats["paint_pearl"], col, rot=(0.18, -a, 0), bevel=0.01)
            make_box(f"Wt_Tip{bi}", 0.28, 0.042, 0.09, (math.cos(a) * 1.72, -0.36, 3.68 + math.sin(a) * 1.72), mats["paint_crimson"], col, rot=(0.18, -a, 0))
        cam = ((5.2, -5.6, 3.05), (0.0, 0.0, 2.45), 36.0)
        anchors = {"crown": (0.0, 0.08, 3.85), "mid": (0.0, -0.34, 3.68), "base": (-0.42, -0.42, 0.55)}

    elif fid == "X05":  # High-Speed Maglev Bullet Train & Station Arch
        make_box("Mg_Beam", 5.2, 0.56, 0.26, (0, 0, 0.42), mats["concrete"], col, bevel=0.02)
        make_box("Mg_Stator", 5.2, 0.62, 0.06, (0, 0, 0.56), mats["cyan_skyguide"], col)
        for px in (-1.8, 0.0, 1.8):
            make_box(f"Mg_Pier{px}", 0.28, 0.42, 0.42, (px, 0, 0.18), mats["concrete"], col)
        make_box("Mg_Car1", 2.05, 0.64, 0.56, (0.45, 0, 0.92), mats["paint_pearl"], col, bevel=0.08)
        make_box("Mg_Car2", 1.85, 0.64, 0.56, (-1.62, 0, 0.92), mats["paint_pearl"], col, bevel=0.08)
        make_sphere("Mg_Nose", 0.34, (1.58, 0, 0.85), mats["paint_pearl"], col, subdiv=2, scale=(2.35, 0.94, 0.78))
        make_box("Mg_Win", 3.85, 0.66, 0.14, (-0.52, 0, 0.98), mats["glass_arch"], col)
        make_box("Mg_Stripe", 3.92, 0.67, 0.06, (-0.52, 0, 0.82), mats["anodized_navy"], col)
        for ax in (-0.95, 0.95):
            make_ring(f"Mg_Arch{ax}", 0.95, 0.86, 0.08, (ax, 0, 0.78), mats["aluminum_brushed"], col, verts=28, rot=(0, math.pi * 0.5, 0))
        cam = ((5.2, -4.6, 2.35), (0.0, 0.0, 0.88), 38.0)
        anchors = {"crown": (0.95, 0.0, 1.72), "mid": (1.85, -0.25, 0.92), "base": (-1.8, -0.25, 0.22)}

    elif fid == "X06":  # Container Cargo Ship
        make_box("Cs_Sea", 5.2, 2.2, 0.14, (0, 0, 0.07), mats["water_ocean"], col)
        make_box("Cs_HullL", 4.15, 0.92, 0.26, (0, 0, 0.24), mats["hull_red"], col, bevel=0.05)
        make_box("Cs_HullU", 4.28, 0.98, 0.34, (0, 0, 0.52), mats["hull_navy"], col, bevel=0.05)
        make_sphere("Cs_Bow", 0.48, (2.12, 0, 0.46), mats["hull_navy"], col, subdiv=2, scale=(1.55, 0.96, 0.68))
        make_box("Cs_Bridge", 0.52, 0.88, 1.08, (-1.42, 0, 1.22), mats["paint_pearl"], col, bevel=0.02)
        make_box("Cs_BrWin", 0.14, 0.90, 0.12, (-1.20, 0, 1.62), mats["glass_arch"], col)
        make_cyl("Cs_Mast", 0.04, 0.65, (-1.42, 0, 2.04), mats["aluminum_brushed"], col)
        cmats = ["container_red", "container_teal", "container_ochre", "anodized_navy"]
        for ix, cx in enumerate((-0.78, -0.18, 0.42, 1.02, 1.56)):
            for iy, cy in enumerate((-0.26, 0.0, 0.26)):
                stacks = 3 if ix < 4 else 2
                for iz in range(stacks):
                    make_box(f"Cs_C{ix}_{iy}_{iz}", 0.54, 0.23, 0.21, (cx, cy, 0.80 + iz * 0.22), mats[cmats[(ix + iy + iz) % 4]], col, bevel=0.008)
        cam = ((5.2, -5.2, 2.65), (0.05, 0.0, 0.82), 38.0)
        anchors = {"crown": (-1.42, 0.0, 2.32), "mid": (0.42, -0.32, 1.15), "base": (2.12, -0.35, 0.24)}

    elif fid == "X07":  # Airport Hangar & Vertiport Hub
        make_box("Ap_Apron", 4.4, 3.4, 0.12, (0, 0, 0.06), mats["asphalt"], col)
        for ax in (-1.2, -0.6, 0.0, 0.6, 1.2):
            make_ring(f"Ap_Arch{ax}", 1.12, 1.02, 0.08, (ax, 0.35, 0.14), mats["steel_struct"], col, verts=28, rot=(0, math.pi * 0.5, 0))
        make_box("Ap_Roof", 2.65, 2.15, 0.06, (0, 0.35, 1.20), mats["aluminum_brushed"], col, bevel=0.02)
        make_box("Ap_Glass", 2.45, 0.08, 0.88, (0, -0.62, 0.56), mats["glass_arch"], col)
        make_cyl("Ap_Pad", 0.58, 0.07, (1.35, -1.05, 0.15), mats["dark_steel"], col, verts=28)
        make_ring("Ap_Ring", 0.62, 0.52, 0.035, (1.35, -1.05, 0.19), mats["cyan_skyguide"], col, verts=28)
        bu._build_evtol_mini("Ap_Air", (1.35, -1.05, 0.22), 0.36, mats, col, rot_z=0.45)
        make_cyl("Ap_Tw", 0.18, 1.75, (-1.65, -0.85, 0.98), mats["concrete"], col, r_top=0.12)
        make_cyl("Ap_Cab", 0.36, 0.28, (-1.65, -0.85, 1.98), mats["glass_arch"], col)
        cam = ((5.2, -5.6, 3.05), (0.0, 0.0, 0.85), 38.0)
        anchors = {"crown": (-1.65, -0.85, 2.12), "mid": (1.35, -1.05, 0.45), "base": (-2.05, -1.55, 0.12)}

    elif fid == "X08":  # Orbital Rotating Torus Space Station
        bg = "dark"
        make_torus("Ss_Ring", 1.55, 0.24, (0, 0, 1.48), mats["aluminum_brushed"], col, seg_u=44, seg_v=18)
        make_torus("Ss_Win", 1.55, 0.10, (0, -0.18, 1.48), mats["cyan_skyguide"], col, seg_u=44, seg_v=10)
        make_cyl("Ss_Hub", 0.34, 1.95, (0, 0, 1.48), mats["gold_mli"], col, verts=16)
        for i in range(4):
            a = i * math.tau / 4
            make_rod(f"Ss_Sp{i}", (0, 0, 1.48), (math.cos(a) * 1.48, math.sin(a) * 1.48, 1.48), 0.075, mats["aluminum_brushed"], col, verts=10)
        for sx in (-1, 1):
            make_box(f"Ss_PV{sx}", 0.56, 1.95, 0.035, (sx * 0.42, 0.0, 2.38), mats["solar_cell"], col)
            make_box(f"Ss_PVb{sx}", 0.56, 1.95, 0.035, (sx * 0.42, 0.0, 0.58), mats["solar_cell"], col)
        cam = ((5.2, -5.4, 3.05), (0.0, 0.0, 1.45), 38.0)
        anchors = {"crown": (0.42, 0.0, 2.48), "mid": (1.55, 0.0, 1.55), "base": (0.0, 0.0, 0.48)}

    elif fid == "X09":  # 6-Axis Articulated Industrial Robot Arm
        make_cyl("Rb_Base", 0.52, 0.28, (0, 0, 0.14), mats["dark_steel"], col, verts=28)
        make_cyl("Rb_Tur", 0.38, 0.42, (0, 0, 0.48), mats["paint_orange"], col, verts=24)
        make_rod("Rb_J1", (0, 0, 0.65), (-0.42, 0, 1.75), 0.16, mats["paint_orange"], col, verts=16, r2=0.13)
        make_sphere("Rb_Elb", 0.19, (-0.42, 0, 1.75), mats["dark_steel"], col, subdiv=2)
        make_rod("Rb_J2", (-0.42, 0, 1.75), (0.88, 0, 2.15), 0.13, mats["anodized_navy"], col, verts=16, r2=0.095)
        make_sphere("Rb_Wst", 0.12, (0.88, 0, 2.15), mats["aluminum_brushed"], col, subdiv=2)
        make_box("Rb_Grip", 0.22, 0.28, 0.12, (1.12, 0, 2.08), mats["dark_steel"], col, bevel=0.015)
        for sy in (-0.12, 0.12):
            make_box(f"Rb_Jaw{sy}", 0.24, 0.035, 0.06, (1.28, sy, 2.02), mats["aluminum_brushed"], col)
        cam = ((4.1, -4.4, 2.35), (0.22, 0.0, 1.25), 40.0)
        anchors = {"crown": (0.88, 0.0, 2.25), "mid": (-0.42, 0.0, 1.75), "base": (-0.48, -0.25, 0.18)}

    elif fid == "X10":  # High-Bypass Cutaway Turbofan Jet Engine
        make_ring("Tf_Nac", 1.15, 0.96, 1.55, (0, 0, 1.32), mats["aluminum_brushed"], col, verts=36, rot=(0, math.pi * 0.5, 0))
        make_cyl("Tf_Core", 0.52, 2.85, (-0.35, 0, 1.32), mats["dark_steel"], col, verts=28, rot=(0, math.pi * 0.5, 0), r_top=0.34)
        make_cyl("Tf_Comb", 0.56, 0.65, (-0.55, 0, 1.32), mats["copper_raw"], col, verts=28, rot=(0, math.pi * 0.5, 0))
        make_cyl("Tf_Spin", 0.28, 0.58, (0.72, 0, 1.32), mats["anodized_navy"], col, verts=24, rot=(0, math.pi * 0.5, 0), r_top=0.04)
        for i in range(20):
            a = i * math.tau / 20
            make_box(f"Tf_Bl{i}", 0.045, 0.72, 0.18, (0.55, math.cos(a) * 0.56, 1.32 + math.sin(a) * 0.56), mats["steel_struct"], col, rot=(a, 0.42, 0))
        make_ring("Tf_Noz", 0.46, 0.36, 0.48, (-1.85, 0, 1.32), mats["lava_molten"], col, verts=24, rot=(0, math.pi * 0.5, 0))
        cam = ((4.6, -4.4, 2.15), (-0.15, 0.0, 1.25), 40.0)
        anchors = {"crown": (0.0, 0.0, 2.46), "mid": (0.55, -0.58, 1.32), "base": (-1.85, -0.35, 1.05)}

    elif fid == "X11":  # Exposed Planetary Gearbox Train
        make_box("Pg_Pl", 2.8, 2.6, 0.14, (0, 0, 0.07), mats["dark_steel"], col, bevel=0.02)
        make_ring("Pg_Ring", 1.26, 1.08, 0.38, (0, 0, 0.34), mats["steel_struct"], col, verts=48)
        make_gear("Pg_Sun", 0.38, 14, 0.36, 0.14, (0, 0, 0.34), mats["brass_alloy"], col)
        make_cyl("Pg_Shaft", 0.12, 0.78, (0, 0, 0.52), mats["aluminum_brushed"], col, verts=20)
        for i in range(3):
            a = i * math.tau / 3
            px, py = math.cos(a) * 0.72, math.sin(a) * 0.72
            make_gear(f"Pg_P{i}", 0.32, 12, 0.34, 0.10, (px, py, 0.34), mats["aluminum_brushed"], col)
            make_cyl(f"Pg_Pin{i}", 0.09, 0.46, (px, py, 0.38), mats["anodized_navy"], col, verts=16)
        cam = ((3.4, -3.8, 3.35), (0.0, 0.0, 0.35), 44.0)
        anchors = {"crown": (0.0, 0.0, 0.90), "mid": (0.72, 0.0, 0.48), "base": (-1.22, -0.35, 0.22)}

    elif fid == "X12":  # 300mm Silicon Wafer + Delidded Chiplet GPU
        make_cyl("Sw_Disk", 1.18, 0.045, (-0.52, 0.12, 0.03), mats["wafer_irid"], col, verts=48)
        for ix in range(-3, 4):
            for iy in range(-3, 4):
                if ix * ix + iy * iy <= 11:
                    make_box(f"Sw_D{ix}_{iy}", 0.22, 0.22, 0.015, (-0.52 + ix * 0.26, 0.12 + iy * 0.26, 0.06), mats["anodized_navy"], col)
        make_box("Sw_Sub", 1.12, 1.12, 0.09, (1.12, -0.25, 0.09), mats["copper_raw"], col, bevel=0.015)
        make_box("Sw_Die1", 0.56, 0.62, 0.06, (1.12, -0.25, 0.16), mats["wafer_irid"], col, bevel=0.008)
        for sx in (-0.42, 0.42):
            for sy in (-0.22, 0.22):
                make_box(f"Sw_HBM{sx}_{sy}", 0.16, 0.28, 0.075, (1.12 + sx, -0.25 + sy, 0.16), mats["dark_steel"], col)
        cam = ((3.4, -4.1, 3.05), (0.25, -0.05, 0.12), 42.0)
        anchors = {"crown": (-0.52, 0.12, 0.08), "mid": (1.12, -0.25, 0.19), "base": (-1.62, -0.15, 0.04)}

    elif fid == "X13":  # Classical Rotunda Dome Temple
        make_cyl("Tm_Pod", 1.88, 0.24, (0, 0, 0.12), mats["travertine"], col, verts=36)
        make_cyl("Tm_Stp", 1.72, 0.18, (0, 0, 0.30), mats["travertine"], col, verts=36)
        for i in range(16):
            a = i * math.tau / 16
            make_cyl(f"Tm_Col{i}", 0.085, 1.25, (math.cos(a) * 1.48, math.sin(a) * 1.48, 1.02), mats["marble_vein"], col, verts=16)
        make_cyl("Tm_Core", 1.12, 1.25, (0, 0, 1.02), mats["travertine"], col, verts=28)
        make_ring("Tm_Ent", 1.62, 1.15, 0.24, (0, 0, 1.74), mats["travertine"], col, verts=36)
        make_sphere("Tm_Dome", 1.24, (0, 0, 1.86), mats["patina_copper"], col, subdiv=3, scale=(1.0, 1.0, 0.85))
        make_cyl("Tm_Lan", 0.22, 0.42, (0, 0, 3.02), mats["marble_vein"], col, verts=14)
        make_sphere("Tm_Fin", 0.10, (0, 0, 3.30), mats["gold_mli"], col, subdiv=2)
        cam = ((4.9, -5.2, 2.55), (0.0, 0.0, 1.45), 40.0)
        anchors = {"crown": (0.0, 0.0, 3.30), "mid": (1.48, -0.25, 1.08), "base": (-1.75, -0.65, 0.16)}

    elif fid == "X14":  # Multi-Level Interchange & Tunnel Portal
        make_box("Ic_Hill", 2.2, 1.4, 1.65, (-1.15, 0.95, 0.82), mats["terrain_rock"], col, bevel=0.04)
        make_box("Ic_Port", 1.15, 0.25, 0.95, (-1.15, 0.25, 0.48), mats["concrete"], col, bevel=0.02)
        make_box("Ic_Bore", 0.72, 0.30, 0.62, (-1.15, 0.22, 0.31), mats["coal_seam"], col)
        make_box("Ic_Rd1", 4.2, 0.72, 0.14, (0.2, -0.65, 0.14), mats["asphalt"], col)
        make_box("Ic_Rd2", 4.4, 0.68, 0.14, (0.15, -0.05, 0.98), mats["asphalt"], col, rot=(0, 0, 0.32))
        make_box("Ic_Rd3", 0.68, 3.6, 0.14, (0.85, 0.0, 1.68), mats["asphalt"], col, rot=(0, 0, -0.18))
        for px, py, h in ((-0.7, -0.2, 0.95), (0.95, -0.1, 1.62), (0.65, 1.15, 1.62)):
            make_cyl(f"Ic_P{px}_{py}", 0.14, h, (px, py, h * 0.5), mats["concrete"], col, verts=16)
        cam = ((5.2, -5.2, 3.25), (0.0, 0.15, 0.78), 38.0)
        anchors = {"crown": (0.85, 0.0, 1.78), "mid": (-1.15, 0.25, 0.82), "base": (-1.75, -0.95, 0.14)}

    elif fid == "X15":  # Geodesic Dome Vertical Farm
        make_cyl("Gf_Plinth", 1.78, 0.18, (0, 0, 0.09), mats["concrete"], col, verts=28)
        make_sphere("Gf_Shell", 1.62, (0, 0, 0.22), mats["glass_arch"], col, subdiv=2, smooth=False)
        make_sphere("Gf_Wire", 1.64, (0, 0, 0.22), mats["aluminum_brushed"], col, subdiv=1, smooth=False)
        for tx in (-0.55, 0.0, 0.55):
            for tz in (0.45, 0.85, 1.25):
                make_box(f"Gf_Tr{tx}_{tz}", 0.36, 0.88, 0.06, (tx, 0, tz), mats["leaf_emerald"], col)
                make_box(f"Gf_Led{tx}_{tz}", 0.32, 0.82, 0.025, (tx, 0, tz + 0.18), mats["led_grow"], col)
        cam = ((4.6, -4.8, 2.55), (0.0, 0.0, 0.88), 42.0)
        anchors = {"crown": (0.0, 0.0, 1.84), "mid": (0.55, 0.0, 0.88), "base": (-1.55, -0.75, 0.12)}

    elif fid == "X16":  # Waterfall Island Kitchen Cutaway
        make_box("Kt_Fl", 3.4, 2.8, 0.12, (0, 0, 0.06), mats["wood_timber"], col)
        make_box("Kt_W1", 3.4, 0.16, 2.05, (0, 1.32, 1.08), mats["stucco_warm"], col)
        make_box("Kt_Cab", 2.95, 0.62, 0.78, (0, 0.94, 0.52), mats["wood_walnut"], col, bevel=0.015)
        make_box("Kt_Top", 2.98, 0.66, 0.06, (0, 0.94, 0.94), mats["marble_vein"], col)
        make_box("Kt_Isl", 1.85, 0.88, 0.78, (0.0, -0.35, 0.52), mats["marble_vein"], col, bevel=0.02)
        make_box("Kt_Hood", 0.72, 0.52, 0.58, (0.0, 0.98, 1.72), mats["espresso_chrome"], col, bevel=0.02)
        for lx in (-0.52, 0.52):
            make_rod(f"Kt_PR{lx}", (lx, -0.35, 2.15), (lx, -0.35, 1.48), 0.018, mats["brass_alloy"], col, verts=8)
            make_sphere(f"Kt_PG{lx}", 0.13, (lx, -0.35, 1.40), mats["amber_beacon"], col, subdiv=2)
        cam = ((4.6, -4.6, 2.85), (0.0, 0.12, 0.85), 40.0)
        anchors = {"crown": (0.0, 0.98, 1.98), "mid": (0.0, -0.35, 0.92), "base": (-1.55, -1.25, 0.12)}

    elif fid == "X17":  # Precision Cordless Drill & Caliper Kit
        make_box("Pt_Mat", 3.0, 2.1, 0.10, (0, 0, 0.05), mats["anodized_navy"], col, bevel=0.02)
        make_cyl("Pt_Body", 0.24, 1.05, (-0.25, 0.25, 0.65), mats["safety_yellow"], col, verts=24, rot=(0, math.pi * 0.5, 0))
        make_cyl("Pt_Chk", 0.16, 0.36, (0.44, 0.25, 0.65), mats["dark_steel"], col, verts=22, rot=(0, math.pi * 0.5, 0), r_top=0.12)
        make_cyl("Pt_Bit", 0.028, 0.45, (0.82, 0.25, 0.65), mats["aluminum_brushed"], col, rot=(0, math.pi * 0.5, 0))
        make_box("Pt_Grip", 0.24, 0.20, 0.62, (-0.42, 0.25, 0.36), mats["dark_steel"], col, rot=(0, 0.18, 0), bevel=0.03)
        make_box("Pt_Batt", 0.46, 0.32, 0.22, (-0.48, 0.25, 0.14), mats["dark_steel"], col, bevel=0.02)
        make_box("Pt_Cal", 1.75, 0.12, 0.03, (0.05, -0.58, 0.12), mats["espresso_chrome"], col)
        for jx in (-0.72, -0.18):
            make_box(f"Pt_Jaw{jx}", 0.12, 0.38, 0.03, (jx, -0.74, 0.12), mats["espresso_chrome"], col)
        cam = ((3.6, -4.1, 2.75), (0.0, 0.0, 0.38), 42.0)
        anchors = {"crown": (-0.25, 0.25, 0.88), "mid": (0.44, 0.25, 0.68), "base": (-1.4, -0.95, 0.10)}

    elif fid == "X18":  # Concert Grand Piano (Open Lid + Gold Harp)
        make_box("Gp_Case", 1.55, 2.15, 0.26, (0, 0, 0.92), mats["piano_ebony"], col, bevel=0.03)
        make_sphere("Gp_Tail", 0.78, (0, 0.95, 0.92), mats["piano_ebony"], col, subdiv=2, scale=(1.0, 0.82, 0.18))
        make_box("Gp_Harp", 1.32, 1.85, 0.05, (0, 0.08, 1.07), mats["gold_mli"], col)
        make_box("Gp_Keys", 1.38, 0.36, 0.09, (0, -1.12, 0.84), mats["paper_rag"], col)
        for ki in range(18):
            if ki % 7 in (2, 6):
                continue
            make_box(f"Gp_Bk{ki}", 0.042, 0.20, 0.05, (-0.58 + ki * 0.068, -1.04, 0.90), mats["piano_ebony"], col)
        lid = make_box("Gp_Lid", 1.55, 2.12, 0.05, (-0.36, 0.06, 1.66), mats["piano_ebony"], col, rot=(0, -0.58, 0), bevel=0.015)
        make_rod("Gp_Prop", (0.58, -0.55, 1.04), (0.28, -0.55, 1.98), 0.022, mats["brass_alloy"], col)
        for lx, ly in ((-0.62, -0.82), (0.62, -0.82), (0.0, 1.25)):
            make_cyl(f"Gp_L{lx}_{ly}", 0.065, 0.84, (lx, ly, 0.42), mats["piano_ebony"], col, r_top=0.095)
        cam = ((4.6, -4.4, 2.55), (0.0, 0.0, 1.05), 40.0)
        anchors = {"crown": (-0.65, 0.06, 2.18), "mid": (0.0, -1.12, 0.90), "base": (0.62, -0.82, 0.12)}

    elif fid == "X19":  # Dual-Boiler Chrome Espresso Machine
        make_box("Es_Base", 1.55, 1.75, 0.18, (0, 0, 0.09), mats["espresso_chrome"], col, bevel=0.02)
        make_box("Es_Body", 1.52, 1.12, 1.38, (0, 0.28, 0.88), mats["espresso_chrome"], col, bevel=0.04)
        make_box("Es_SideL", 0.08, 1.08, 1.32, (-0.75, 0.28, 0.88), mats["wood_walnut"], col, bevel=0.01)
        make_box("Es_SideR", 0.08, 1.08, 1.32, (0.75, 0.28, 0.88), mats["wood_walnut"], col, bevel=0.01)
        make_cyl("Es_Grp", 0.22, 0.34, (0, -0.45, 0.98), mats["brass_alloy"], col, verts=28)
        make_rod("Es_PF", (0, -0.45, 0.84), (0, -1.12, 0.80), 0.055, mats["wood_walnut"], col, verts=16)
        make_cyl("Es_Cup", 0.13, 0.18, (0, -0.45, 0.28), mats["ceramic_white"], col, verts=24)
        for gx in (-0.42, 0.42):
            make_cyl(f"Es_Ga{gx}", 0.11, 0.06, (gx, -0.30, 1.24), mats["paper_rag"], col, rot=(math.pi * 0.5, 0, 0))
            make_ring(f"Es_Gr{gx}", 0.12, 0.10, 0.07, (gx, -0.30, 1.24), mats["brass_alloy"], col, rot=(math.pi * 0.5, 0, 0))
        cam = ((3.8, -4.1, 2.05), (0.0, -0.05, 0.85), 42.0)
        anchors = {"crown": (0.0, 0.28, 1.56), "mid": (0.0, -0.95, 0.82), "base": (-0.72, -0.82, 0.12)}

    elif fid == "X20":  # Precision Binocular Compound Microscope
        make_box("Mc_Base", 1.15, 1.68, 0.18, (0, 0, 0.09), mats["paper_rag"], col, bevel=0.04)
        make_box("Mc_Arm", 0.26, 0.42, 1.58, (0, 0.58, 0.92), mats["paper_rag"], col, rot=(-0.20, 0, 0), bevel=0.04)
        make_box("Mc_Stage", 0.92, 0.88, 0.08, (0, -0.08, 0.72), mats["dark_steel"], col, bevel=0.01)
        make_cyl("Mc_Cond", 0.16, 0.18, (0, -0.08, 0.28), mats["anodized_navy"], col, verts=20)
        make_cyl("Mc_Tur", 0.24, 0.12, (0, -0.08, 1.18), mats["dark_steel"], col, verts=24)
        for a in (0.0, 1.57, 3.14, 4.71):
            make_cyl(f"Mc_Obj{a}", 0.055, 0.26, (math.cos(a) * 0.14, -0.08 + math.sin(a) * 0.14, 1.02), mats["brass_alloy"], col, verts=16)
        make_box("Mc_Head", 0.46, 0.62, 0.34, (0, 0.12, 1.55), mats["paper_rag"], col, bevel=0.03)
        for ex in (-0.14, 0.14):
            make_cyl(f"Mc_Ey{ex}", 0.075, 0.44, (ex, -0.28, 1.82), mats["dark_steel"], col, rot=(0.68, 0, 0))
        cam = ((3.6, -3.9, 2.05), (0.0, 0.0, 0.98), 42.0)
        anchors = {"crown": (0.14, -0.35, 1.96), "mid": (0.14, -0.08, 1.05), "base": (-0.56, -0.82, 0.12)}

    elif fid == "X21":  # Coral Reef, Kelp & Seafloor Ecosystem
        bg = "dark"
        make_box("Cr_Sand", 3.2, 2.8, 0.22, (0, 0, 0.11), mats["terrain_sand"], col, bevel=0.04)
        make_sphere("Cr_Br", 0.56, (-0.75, 0.28, 0.38), mats["coral_cyan"], col, subdiv=2, scale=(1.15, 1.0, 0.68))
        make_sphere("Cr_Br2", 0.42, (0.78, -0.35, 0.32), mats["coral_orange"], col, subdiv=2, scale=(1.1, 1.0, 0.72))
        rng = random.Random(21)
        for bi in range(12):
            bx, by = rng.uniform(-0.45, 0.55), rng.uniform(-0.35, 0.45)
            p1 = (bx, by, 0.22)
            p2 = (bx + rng.uniform(-0.45, 0.45), by + rng.uniform(-0.45, 0.45), rng.uniform(0.85, 1.48))
            make_rod(f"Cr_St{bi}", p1, p2, 0.065, mats["coral_pink"], col, verts=8, r2=0.025)
        for ki in range(5):
            kx, ky = -1.15 + ki * 0.24, 0.85
            make_rod(f"Cr_K{ki}", (kx, ky, 0.20), (kx + 0.18 * math.sin(ki), ky - 0.12, 1.85), 0.045, mats["leaf_emerald"], col, verts=8, r2=0.015)
        cam = ((4.4, -4.6, 2.35), (0.0, 0.0, 0.78), 42.0)
        anchors = {"crown": (-0.65, 0.85, 1.82), "mid": (0.15, 0.0, 1.15), "base": (-1.45, -1.25, 0.14)}

    elif fid == "X22":  # Amanita Mushroom Cluster
        make_cyl("Ms_Moss", 1.35, 0.18, (0, 0, 0.09), mats["terrain_meadow"], col, verts=28)
        for idx, (mx, my, sc, tilt) in enumerate([(0.0, 0.0, 1.25, 0.06), (-0.62, -0.32, 0.82, -0.18), (0.58, 0.28, 0.68, 0.22)]):
            make_cyl(f"Ms_St{idx}", 0.14 * sc, 1.05 * sc, (mx, my, 0.18 + 0.52 * sc), mats["mushroom_cream"], col, verts=18, rot=(tilt, -tilt * 0.6, 0), r_top=0.09 * sc)
            make_sphere(f"Ms_Cap{idx}", 0.52 * sc, (mx, my, 0.18 + 1.05 * sc), mats["mushroom_red"], col, subdiv=2, scale=(1.15, 1.15, 0.56))
            for si in range(9):
                a = si * math.tau / 9 + idx
                make_sphere(f"Ms_Sp{idx}_{si}", 0.062 * sc, (mx + math.cos(a) * 0.34 * sc, my + math.sin(a) * 0.34 * sc, 0.18 + 1.22 * sc), mats["mushroom_cream"], col, subdiv=1)
        cam = ((3.8, -4.1, 1.95), (0.0, 0.0, 0.88), 44.0)
        anchors = {"crown": (0.0, 0.0, 1.82), "mid": (-0.62, -0.32, 1.08), "base": (-1.15, -0.55, 0.14)}

    elif fid == "X23":  # Layered Sacred Lotus Flower
        make_cyl("Fl_Pad", 1.25, 0.05, (0, 0, 0.06), mats["leaf_emerald"], col, verts=32)
        make_rod("Fl_Stem", (0, 0, 0.06), (0.08, 0.0, 0.92), 0.07, mats["leaf_pine"], col, verts=12)
        for ring_i, (cnt, r, z, ang_p, mat_k) in enumerate([(10, 0.56, 1.02, 0.72, "petal_lotus"), (8, 0.36, 1.16, 0.48, "petal_inner")]):
            for i in range(cnt):
                a = i * math.tau / cnt + ring_i * 0.3
                make_sphere(f"Fl_P{ring_i}_{i}", 0.34, (0.08 + math.cos(a) * r, math.sin(a) * r, z), mats[mat_k], col, subdiv=2, scale=(1.25, 0.46, 0.16), rot=(0, ang_p, a))
        make_cyl("Fl_Core", 0.22, 0.22, (0.08, 0.0, 1.22), mats["gold_mli"], col, verts=20, r_top=0.18)
        cam = ((3.4, -3.6, 2.35), (0.0, 0.0, 0.88), 44.0)
        anchors = {"crown": (0.08, 0.0, 1.34), "mid": (0.58, -0.25, 1.02), "base": (-1.1, -0.45, 0.08)}

    elif fid == "X24":  # Gliding Manta Ray Marine Fauna
        bg = "dark"
        make_sphere("Mr_Body", 0.72, (0, 0, 1.15), mats["whaleskin"], col, subdiv=2, scale=(1.65, 2.55, 0.28))
        make_sphere("Mr_Bel", 0.58, (0, 0, 1.04), mats["whale_belly"], col, subdiv=2, scale=(1.45, 2.05, 0.22))
        for sy in (-1, 1):
            make_sphere(f"Mr_W{sy}", 0.52, (-0.18, sy * 1.48, 1.22), mats["whaleskin"], col, subdiv=2, scale=(1.15, 1.45, 0.14), rot=(sy * 0.22, 0, sy * -0.42))
            make_rod(f"Mr_Cep{sy}", (0.98, sy * 0.28, 1.14), (1.58, sy * 0.34, 1.12), 0.11, mats["whaleskin"], col, verts=12, r2=0.04)
        make_rod("Mr_Tail", (-1.05, 0, 1.14), (-2.65, 0, 0.92), 0.085, mats["whaleskin"], col, verts=10, r2=0.014)
        cam = ((4.6, -4.9, 2.55), (-0.15, 0.0, 1.08), 40.0)
        anchors = {"crown": (-0.18, 1.48, 1.45), "mid": (1.42, -0.34, 1.14), "base": (-2.5, 0.0, 0.94)}

    elif fid == "X25":  # Double-Helix DNA + Carbon Nanotube Lattice
        bg = "dark"
        bcols = ["dna_red", "dna_blue", "dna_gold", "dna_teal"]
        for i in range(18):
            a = i * 0.52
            z = 0.25 + i * 0.14
            p1 = (-0.65 + math.cos(a) * 0.48, math.sin(a) * 0.48, z)
            p2 = (-0.65 - math.cos(a) * 0.48, -math.sin(a) * 0.48, z)
            make_sphere(f"Dn_A{i}", 0.085, p1, mats["aluminum_brushed"], col, subdiv=1)
            make_sphere(f"Dn_B{i}", 0.085, p2, mats["aluminum_brushed"], col, subdiv=1)
            make_rod(f"Dn_R{i}", p1, p2, 0.032, mats[bcols[i % 4]], col, verts=8)
        for j in range(6):
            z = 0.45 + j * 0.36
            for k in range(6):
                a = k * math.tau / 6 + (0.52 if j % 2 else 0.0)
                make_sphere(f"Nt_C{j}_{k}", 0.068, (1.05 + math.cos(a) * 0.42, math.sin(a) * 0.42, z), mats["cyan_skyguide"], col, subdiv=1)
                a2 = (k + 1) * math.tau / 6 + (0.52 if j % 2 else 0.0)
                make_rod(f"Nt_B{j}_{k}", (1.05 + math.cos(a) * 0.42, math.sin(a) * 0.42, z), (1.05 + math.cos(a2) * 0.42, math.sin(a2) * 0.42, z), 0.022, mats["steel_struct"], col, verts=6)
        cam = ((4.6, -4.9, 2.35), (0.12, 0.0, 1.45), 40.0)
        anchors = {"crown": (-0.65, 0.0, 2.68), "mid": (1.05, -0.42, 1.55), "base": (-1.1, -0.2, 0.26)}

    elif fid == "X26":  # Macro Interlaced Warp/Weft Woven Textile + Leather Swatch
        for iy in range(7):
            y = -0.9 + iy * 0.30
            pts = []
            for s in range(13):
                x = -1.2 + s * 0.16
                z = 0.24 + (0.065 if (s + iy) % 2 == 0 else -0.065)
                pts.append((x, y, z))
            for k in range(len(pts) - 1):
                make_rod(f"Tx_Wp{iy}_{k}", pts[k], pts[k + 1], 0.082, mats["warp_indigo"], col, verts=10)
        for ix in range(7):
            x = -0.96 + ix * 0.32
            pts = []
            for s in range(13):
                y = -1.1 + s * 0.18
                z = 0.24 + (-0.065 if (s + ix) % 2 == 0 else 0.065)
                pts.append((x, y, z))
            for k in range(len(pts) - 1):
                make_rod(f"Tx_Wf{ix}_{k}", pts[k], pts[k + 1], 0.078, mats["weft_cream"], col, verts=10)
        make_box("Tx_Lth", 1.15, 1.15, 0.09, (1.42, 0.0, 0.14), mats["leather_tan"], col, bevel=0.02)
        cam = ((3.6, -4.4, 2.95), (0.22, 0.0, 0.25), 40.0)
        anchors = {"crown": (-0.32, 0.0, 0.36), "mid": (1.42, -0.42, 0.18), "base": (-1.2, -0.95, 0.16)}

    elif fid == "X27":  # Glassware & Ceramic Vessels Trio
        make_box("Gl_Base", 2.9, 1.65, 0.10, (0, 0, 0.05), mats["wood_walnut"], col, bevel=0.02)
        make_cyl("Gl_Fl", 0.44, 0.92, (-0.78, 0, 0.56), mats["glass_cullet"], col, verts=32, r_top=0.14)
        make_cyl("Gl_Neck", 0.14, 0.48, (-0.78, 0, 1.24), mats["glass_cullet"], col, verts=28)
        make_cyl("Gl_Liq", 0.39, 0.38, (-0.78, 0, 0.32), mats["cyan_skyguide"], col, verts=28, r_top=0.28)
        make_sphere("Gl_Pot", 0.46, (0.22, 0, 0.54), mats["ceramic_white"], col, subdiv=3, scale=(1.0, 1.0, 0.85))
        make_rod("Gl_Spout", (0.58, 0, 0.52), (0.86, 0, 0.82), 0.065, mats["ceramic_white"], col, verts=12, r2=0.04)
        make_cyl("Gl_Amp", 0.28, 1.15, (1.05, 0.35, 0.68), mats["brick_terracotta"], col, verts=28, r_top=0.15)
        cam = ((4.1, -4.4, 2.05), (0.05, 0.0, 0.68), 42.0)
        anchors = {"crown": (-0.78, 0.0, 1.48), "mid": (0.22, -0.45, 0.58), "base": (-1.38, -0.78, 0.08)}

    elif fid == "X28":  # 6-Layer Sedimentary Soil Strata & Ammonite Fossil Cube
        layers = [
            (0.24, "terrain_meadow"),
            (0.30, "soil_clay"),
            (0.34, "travertine"),
            (0.22, "coal_seam"),
            (0.38, "terrain_sand"),
            (0.42, "terrain_rock"),
        ]
        z = 0.0
        for h, mk in reversed(layers):
            make_box(f"St_{mk}", 2.1, 2.1, h, (0, 0, z + h * 0.5), mats[mk], col, bevel=0.01)
            z += h
        # Spiral ammonite fossil relief on front face
        for fi in range(18):
            a = fi * 0.52
            rr = 0.05 + fi * 0.018
            make_sphere(f"St_Fos{fi}", 0.048, (math.cos(a) * rr, -1.06, 1.18 + math.sin(a) * rr), mats["fossil_shell"], col, subdiv=1)
        cam = ((4.2, -4.4, 2.45), (0.0, 0.0, 0.95), 42.0)
        anchors = {"crown": (0.0, 0.0, 1.92), "mid": (0.15, -1.06, 1.18), "base": (-1.05, -1.05, 0.14)}

    elif fid == "X29":  # EF5 Tornado & Vortex Debris Storm
        bg = "dark"
        make_box("Tn_Ground", 3.0, 2.8, 0.16, (0, 0, 0.08), mats["terrain_sand"], col)
        for i in range(18):
            t = i / 17.0
            r = 0.16 + 1.12 * (t ** 1.55)
            ox = 0.24 * math.sin(t * 5.2)
            oy = 0.16 * math.cos(t * 4.5)
            make_cyl(f"Tn_R{i}", r, 0.22, (ox, oy, 0.22 + t * 2.55), mats["tornado_dust"], col, verts=28, r_top=r * 1.14)
        for ci in range(8):
            a = ci * math.tau / 8
            make_sphere(f"Tn_Cl{ci}", 0.65, (math.cos(a) * 0.95, math.sin(a) * 0.85, 2.95), mats["cloud_storm"], col, subdiv=2, scale=(1.4, 1.1, 0.45))
        for di in range(14):
            a = di * 0.85
            make_box(f"Tn_Db{di}", 0.12, 0.06, 0.04, (math.cos(a) * (0.35 + di * 0.04), math.sin(a) * (0.35 + di * 0.04), 0.28 + di * 0.07), mats["wood_timber"], col, rot=(di * 0.4, di * 0.6, a))
        cam = ((5.2, -5.4, 2.55), (0.0, 0.0, 1.55), 36.0)
        anchors = {"crown": (0.0, 0.0, 3.18), "mid": (0.35, -0.35, 1.45), "base": (-1.35, -1.25, 0.16)}

    elif fid == "X30":  # Erupting Volcano with Glowing Lava Rivers & Ash Plume
        bg = "dark"
        def vz(u, v):
            d = math.hypot(u, v) * 2.0
            cone = 1.65 * max(0.0, 1.0 - d) ** 1.35
            crater = -0.32 * math.exp(-(d * 6.5) ** 2)
            return cone + crater + 0.06 * math.sin(u * 14) * math.cos(v * 14)
        make_heightfield("Vl_Cone", 3.4, 3.4, 32, 32, vz, mats["basalt_dark"], col, base_z=-0.04)
        make_cyl("Vl_Pool", 0.34, 0.12, (0, 0, 1.36), mats["lava_hot"], col, verts=22)
        for ri in range(4):
            a = ri * math.tau / 4 + 0.4
            for si in range(6):
                t = 0.2 + si * 0.16
                rx, ry = math.cos(a) * (t * 1.45), math.sin(a) * (t * 1.45)
                rz = max(0.08, 1.55 * max(0.0, 1.0 - t * 0.85) ** 1.35)
                make_sphere(f"Vl_Lv{ri}_{si}", 0.11, (rx, ry, rz), mats["lava_molten"], col, subdiv=1, scale=(1.5, 0.9, 0.45), rot=(0, 0, a))
        for pi in range(6):
            make_sphere(f"Vl_Ash{pi}", 0.28 + pi * 0.09, (0.12 * math.sin(pi), 0.10 * math.cos(pi), 1.85 + pi * 0.26), mats["smoke_plume"], col, subdiv=2)
        cam = ((5.4, -5.6, 2.75), (0.0, 0.0, 1.35), 36.0)
        anchors = {"crown": (0.0, 0.0, 3.15), "mid": (0.0, 0.0, 1.42), "base": (-1.55, -1.45, 0.10)}

    elif fid == "X31":  # Ringed Gas Giant Planet + Cratered Ice Moon
        bg = "dark"
        make_sphere("Pl_Orb", 0.98, (0, 0, 1.25), mats["gas_giant"], col, subdiv=3, rot=(0.24, 0.18, 0.0))
        make_ring("Pl_R1", 2.02, 1.54, 0.025, (0, 0, 1.25), mats["planet_ring"], col, verts=64, rot=(0.42, 0.18, 0.0))
        make_ring("Pl_R2", 1.46, 1.20, 0.025, (0, 0, 1.25), mats["planet_ring"], col, verts=64, rot=(0.42, 0.18, 0.0))
        make_sphere("Pl_Moon", 0.26, (2.05, -0.85, 1.78), mats["moon_ice"], col, subdiv=2)
        cam = ((5.2, -5.6, 2.65), (0.15, 0.0, 1.28), 38.0)
        anchors = {"crown": (2.05, -0.85, 2.02), "mid": (0.0, 0.0, 2.20), "base": (-1.85, -0.55, 0.72)}

    elif fid == "X32":  # Aurora Borealis Ribbons over Snowy Alpine Peaks
        bg = "dark"
        def az(u, v):
            return 0.95 * math.exp(-((u + 0.15) ** 2 + (v - 0.12) ** 2) * 8.0) + 0.58 * math.exp(-((u - 0.32) ** 2 + (v + 0.08) ** 2) * 10.0)
        make_heightfield("Au_Mtn", 3.6, 2.8, 28, 24, az, mats["snow_ice"], col, base_z=-0.04)
        for ri, (oy, mk, z_lo, z_hi) in enumerate([(0.35, "aurora_green", 1.45, 2.85), (0.75, "aurora_violet", 1.85, 3.25)]):
            pb, pt = [], []
            for s in range(22):
                x = -1.9 + s * 0.18
                y = oy + 0.42 * math.sin(s * 0.42 + ri * 1.1)
                pb.append((x, y, z_lo + 0.14 * math.cos(s * 0.5)))
                pt.append((x, y + 0.18, z_hi + 0.22 * math.sin(s * 0.38)))
            make_ribbon(f"Au_R{ri}", pb, pt, mats[mk], col)
        cam = ((4.9, -5.2, 2.45), (0.0, 0.15, 1.48), 36.0)
        anchors = {"crown": (0.0, 0.75, 3.15), "mid": (-0.25, 0.35, 1.98), "base": (-1.65, -1.25, 0.10)}

    elif fid == "X00":  # FLAGSHIP HIGH-DETAIL MEGA-CITY + PORT + RAIL + FUSION + VOLCANO + AURORA!
        bg = "dark"
        make_box("Mc_Base", 8.2, 6.2, 0.26, (0, 0, -0.05), mats["water_ocean"], col)
        make_box("Mc_Land", 6.2, 5.2, 0.36, (0.65, 0.15, 0.18), mats["terrain_meadow"], col, bevel=0.04)
        # Hydro / Volcano Peak left-back
        def vz(u, v):
            return 2.15 * max(0.0, 1.0 - math.hypot(u, v) * 2.0) ** 1.35
        make_heightfield("Mc_Volc", 2.8, 2.8, 28, 28, vz, mats["basalt_dark"], col, loc=(-1.75, 1.55, 0.24), base_z=-0.04)
        make_cyl("Mc_Lava", 0.28, 0.12, (-1.75, 1.55, 2.18), mats["lava_hot"], col)
        # Container Ship in foreground port channel
        make_box("Mc_ShipL", 2.35, 0.54, 0.18, (-2.15, -1.65, 0.18), mats["hull_red"], col, bevel=0.03)
        make_box("Mc_ShipU", 2.42, 0.58, 0.20, (-2.15, -1.65, 0.36), mats["hull_navy"], col, bevel=0.03)
        for ix in range(4):
            make_box(f"Mc_Cn{ix}", 0.44, 0.46, 0.22, (-2.85 + ix * 0.48, -1.65, 0.56), mats[["container_red", "container_teal", "container_ochre"][ix % 3]], col)
        # Tokamak Fusion Dome + Solar Tower
        make_torus("Mc_Tok", 0.55, 0.14, (0.65, 1.35, 0.65), mats["plasma_tokamak"], col, seg_u=28, seg_v=12)
        make_ring("Mc_TokR", 0.72, 0.62, 0.22, (0.65, 1.35, 0.48), mats["aluminum_brushed"], col)
        # Rotunda Dome + Skyscrapers + Maglev + Air Bridge!
        make_cyl("Mc_DomeB", 0.68, 0.55, (2.25, 1.25, 0.64), mats["travertine"], col)
        make_sphere("Mc_Dome", 0.62, (2.25, 1.25, 0.96), mats["patina_copper"], col, subdiv=2, scale=(1, 1, 0.8))
        for bx, by, bh in ((2.55, -0.35, 2.75), (1.75, -0.55, 1.95), (3.15, 0.35, 2.15)):
            make_box(f"Mc_Sk{bx}", 0.68, 0.66, bh, (bx, by, 0.36 + bh * 0.5), mats["glass_arch"], col, bevel=0.02)
            make_box(f"Mc_St{bx}", 0.72, 0.70, 0.05, (bx, by, 0.36 + bh), mats["anodized_navy"], col)
        # Maglev Elevated Track + Glowing Air Bridge!
        make_box("Mc_MagB", 6.2, 0.32, 0.12, (0.45, -1.45, 0.72), mats["concrete"], col)
        make_box("Mc_MagT", 1.85, 0.28, 0.24, (0.35, -1.45, 0.92), mats["paint_pearl"], col, bevel=0.05)
        make_box("Mc_AB", 2.95, 0.32, 0.08, (1.15, -0.45, 1.82), mats["cyan_skyguide"], col)
        bu._build_evtol_mini("Mc_Air", (0.55, -0.45, 2.18), 0.34, mats, col, rot_z=0.35)
        # Wind Turbine Offshore Right + Aurora Curtain Overhead!
        make_cyl("Mc_WtM", 0.07, 1.85, (-3.35, 0.45, 1.05), mats["paint_pearl"], col)
        for bi in range(3):
            a = bi * math.tau / 3
            make_box(f"Mc_Wb{bi}", 0.95, 0.03, 0.08, (-3.35 + math.cos(a) * 0.48, 0.36, 1.98 + math.sin(a) * 0.48), mats["paint_pearl"], col, rot=(0, -a, 0))
        pb, pt = [], []
        for s in range(24):
            x = -3.8 + s * 0.34
            y = 2.65 + 0.45 * math.sin(s * 0.35)
            pb.append((x, y, 2.95))
            pt.append((x, y + 0.25, 4.35 + 0.25 * math.cos(s * 0.4)))
        make_ribbon("Mc_Aur", pb, pt, mats["aurora_green"], col)
        cam = ((7.4, -7.8, 3.85), (0.05, 0.15, 1.25), 32.0)
        anchors = {"crown": (2.55, -0.35, 3.16), "mid": (0.55, -0.45, 2.24), "base": (-2.15, -1.65, 0.45)}

    return anchors, cam, bg


def render_hd(fid: str, out_dir: Path, rx: int, ry: int, samples: int, threads: int = 2):
    t0 = time.perf_counter()
    bu.clear_scene()
    mats = hm.make_hd_materials()
    anc3, cam_t, bg = build_wave2_family(fid, mats)
    cam = bu.setup_scene_lighting(cam_t, bg, mats)
    sc = bpy.context.scene
    sc.render.resolution_x = rx
    sc.render.resolution_y = ry
    sc.cycles.samples = samples
    sc.render.threads_mode = "FIXED"
    sc.render.threads = threads

    raw_p = out_dir / f"raw_{fid}.png"
    sc.render.use_freestyle = False
    sc.render.filepath = str(raw_p)
    bpy.ops.render.render(write_still=True)

    anc2 = {}
    for k, xyz in anc3.items():
        c = world_to_camera_view(sc, cam, Vector(xyz))
        anc2[k] = [round(c.x * rx, 1), round((1.0 - c.y) * ry, 1)]
    (out_dir / f"anchors_{fid}.json").write_text(json.dumps({"fid": fid, "res": [rx, ry], "bg": bg, "anchors": anc2}, indent=2))

    # Crisp white Freestyle CAD line pass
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
    ls = fs.linesets.new("HD_Edges")
    ls.select_silhouette = True
    ls.select_border = True
    ls.select_crease = True
    ls.select_contour = True
    ls.linestyle.color = (0.94, 0.98, 1.0)
    ls.linestyle.thickness = 1.25
    sc.render.filepath = str(line_p)
    bpy.ops.render.render(write_still=True)
    print(f"[WAVE2_HD] {fid} {rx}x{ry}@{samples}spp done in {time.perf_counter()-t0:.2f}s (bg={bg})", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--fids", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default="1024x640")
    ap.add_argument("--samples", type=int, default=18)
    ap.add_argument("--threads", type=int, default=2)
    args = ap.parse_args(argv)
    rx, ry = [int(v) for v in args.res.lower().split("x")]
    out_d = Path(args.out)
    out_d.mkdir(parents=True, exist_ok=True)
    for fid in [x.strip() for x in args.fids.split(",") if x.strip()]:
        render_hd(fid, out_d, rx, ry, args.samples, threads=args.threads)


if __name__ == "__main__":
    main()
