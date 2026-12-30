#!/usr/bin/env python3
"""Headless Blender 4.0 Cycles + Freestyle parametric renderer for OPO CAD Studio.

Zero image_gen: builds true 3D beveled geometry with auto-smooth sharp CAD normals,
authentic procedural PBR shaders (gunmetal bead-blasted Ti-6Al-4V, faceted 3K forged
CFRP flakes, anodized deep navy #0B2545, anodized crimson knurled DPST switch, brushed
C11000 copper, matte-black FR-4 PCB, silicon dies, FKM), renders studio RGBA beauty +
contact shadows, guaranteed anti-aliased white Freestyle CAD edge passes, and projects
3D feature anchors to 2D pixel space for the Prussian-navy SVG compositor.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

MM = 0.01  # 1 Blender unit = 100 mm


def _set_input(node, names, value):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return node.inputs[n]
    return None


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def apply_cad_normals(mesh, angle_deg=28.0):
    """Ensure large flat CAD faces remain mirror-flat while curved/bevelled edges stay smooth."""
    for p in mesh.polygons:
        p.use_smooth = True
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(angle_deg)


def add_edge_split_if_needed(obj, angle_deg=28.0):
    """Add EdgeSplit + WeightedNormal-like crispness after booleans so flat faces never streak."""
    mod = obj.modifiers.new(name="CAD_EdgeSplit", type="EDGE_SPLIT")
    mod.use_edge_angle = True
    mod.split_angle = math.radians(angle_deg)
    mod.use_edge_sharp = True


def make_materials():
    mats = {}

    def new_pbr(name):
        m = bpy.data.materials.new(name=name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        mats[name] = m
        return m, nt, bsdf, out

    # 1. Gunmetal Bead-Blasted Ti-6Al-4V (matches NeuralCube Ti concept!)
    _, nt, b, _ = new_pbr("ti_bead")
    _set_input(b, ["Base Color"], (0.145, 0.150, 0.158, 1.0))
    _set_input(b, ["Metallic"], 0.90)
    _set_input(b, ["Specular IOR Level", "Specular"], 0.50)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 520.0
    ns.inputs["Detail"].default_value = 6.0
    ns.inputs["Roughness"].default_value = 0.65
    rm = nt.nodes.new("ShaderNodeMapRange")
    rm.inputs["To Min"].default_value = 0.28
    rm.inputs["To Max"].default_value = 0.40
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.025
    bmp.inputs["Distance"].default_value = 0.0015
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], rm.inputs["Value"])
    nt.links.new(rm.outputs["Result"], b.inputs["Roughness"])
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])

    # 2. Bright machined titanium chamfer / bezel rim
    _, nt, b, _ = new_pbr("ti_bright")
    _set_input(b, ["Base Color"], (0.48, 0.49, 0.51, 1.0))
    _set_input(b, ["Metallic"], 0.97)
    _set_input(b, ["Roughness"], 0.18)

    # 3. 3K Chopped Forged Carbon Fiber (sharp flat Voronoi cell flakes + sheen contrast!)
    _, nt, b, _ = new_pbr("forged_cfrp")
    _set_input(b, ["Metallic"], 0.22)
    _set_input(b, ["Coat Weight", "Clearcoat"], 0.38)
    _set_input(b, ["Coat Roughness", "Clearcoat Roughness"], 0.22)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.8, 0.95, 1.4)
    mp.inputs["Rotation"].default_value = (0.15, 0.25, 0.55)
    v1 = nt.nodes.new("ShaderNodeTexVoronoi")
    v1.feature = "F1"
    v1.distance = "CHEBYCHEV"  # angular chopped-tow carbon flakes!
    v1.inputs["Scale"].default_value = 18.0
    v1.inputs["Randomness"].default_value = 0.98
    mp2 = nt.nodes.new("ShaderNodeMapping")
    mp2.inputs["Scale"].default_value = (0.85, 1.9, 1.2)
    mp2.inputs["Rotation"].default_value = (0.4, -0.3, 1.15)
    v2 = nt.nodes.new("ShaderNodeTexVoronoi")
    v2.feature = "F1"
    v2.distance = "MANHATTAN"
    v2.inputs["Scale"].default_value = 34.0
    v2.inputs["Randomness"].default_value = 0.98
    sep1 = nt.nodes.new("ShaderNodeSeparateColor")
    sep2 = nt.nodes.new("ShaderNodeSeparateColor")
    mix_f = nt.nodes.new("ShaderNodeMix")
    mix_f.data_type = "FLOAT"
    mix_f.inputs["Factor"].default_value = 0.45
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.08
    cr.color_ramp.elements[0].color = (0.012, 0.013, 0.015, 1.0)
    e1 = cr.color_ramp.elements.new(0.45)
    e1.color = (0.032, 0.035, 0.038, 1.0)
    e2 = cr.color_ramp.elements.new(0.75)
    e2.color = (0.072, 0.076, 0.082, 1.0)
    cr.color_ramp.elements[-1].position = 0.95
    cr.color_ramp.elements[-1].color = (0.145, 0.150, 0.160, 1.0)
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.16
    rr.inputs["To Max"].default_value = 0.56
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], v1.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"])
    nt.links.new(mp2.outputs["Vector"], v2.inputs["Vector"])
    nt.links.new(v1.outputs["Color"], sep1.inputs["Color"])
    nt.links.new(v2.outputs["Color"], sep2.inputs["Color"])
    nt.links.new(sep1.outputs["Red"], mix_f.inputs["A"])
    nt.links.new(sep2.outputs["Green"], mix_f.inputs["B"])
    nt.links.new(mix_f.outputs["Result"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(mix_f.outputs["Result"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])

    # 4. Anodized Deep Navy (#0B2545 collar)
    _, nt, b, _ = new_pbr("anodized_navy")
    _set_input(b, ["Base Color"], (0.018, 0.048, 0.115, 1.0))
    _set_input(b, ["Metallic"], 0.88)
    _set_input(b, ["Roughness"], 0.28)
    _set_input(b, ["Coat Weight", "Clearcoat"], 0.25)

    # 5. Anodized Crimson (DPST Kill-Switch)
    _, nt, b, _ = new_pbr("anodized_crimson")
    _set_input(b, ["Base Color"], (0.48, 0.032, 0.038, 1.0))
    _set_input(b, ["Metallic"], 0.82)
    _set_input(b, ["Roughness"], 0.28)
    _set_input(b, ["Coat Weight", "Clearcoat"], 0.20)

    # 6. Brushed C11000 Copper
    _, nt, b, _ = new_pbr("copper")
    _set_input(b, ["Base Color"], (0.76, 0.36, 0.19, 1.0))
    _set_input(b, ["Metallic"], 0.98)
    _set_input(b, ["Roughness"], 0.22)
    _set_input(b, ["Anisotropic"], 0.45)

    # 7. Dark blackened steel / fan shroud
    _, nt, b, _ = new_pbr("dark_metal")
    _set_input(b, ["Base Color"], (0.028, 0.030, 0.034, 1.0))
    _set_input(b, ["Metallic"], 0.84)
    _set_input(b, ["Roughness"], 0.36)

    # 8. Matte-black FR-4 PCB
    _, nt, b, _ = new_pbr("pcb_black")
    _set_input(b, ["Base Color"], (0.018, 0.022, 0.025, 1.0))
    _set_input(b, ["Metallic"], 0.12)
    _set_input(b, ["Roughness"], 0.44)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = 95.0
    wv.inputs["Distortion"].default_value = 0.0
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.035
    bmp.inputs["Distance"].default_value = 0.001
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    nt.links.new(wv.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])

    # 9. Gold ENIG pads / pins
    _, nt, b, _ = new_pbr("gold")
    _set_input(b, ["Base Color"], (0.86, 0.64, 0.20, 1.0))
    _set_input(b, ["Metallic"], 0.99)
    _set_input(b, ["Roughness"], 0.18)

    # 10. Iridescent Silicon Die
    _, nt, b, _ = new_pbr("silicon_die")
    _set_input(b, ["Base Color"], (0.06, 0.12, 0.20, 1.0))
    _set_input(b, ["Metallic"], 0.96)
    _set_input(b, ["Roughness"], 0.07)
    _set_input(b, ["Coat Weight", "Clearcoat"], 1.0)

    # 11. FKM Elastomer
    _, nt, b, _ = new_pbr("elastomer")
    _set_input(b, ["Base Color"], (0.025, 0.028, 0.032, 1.0))
    _set_input(b, ["Metallic"], 0.0)
    _set_input(b, ["Roughness"], 0.72)

    # 12. Optical Cyan Fiber / LED accent
    _, nt, b, _ = new_pbr("cyan_optic")
    _set_input(b, ["Base Color"], (0.12, 0.72, 0.95, 1.0))
    _set_input(b, ["Emission Color", "Emission"], (0.12, 0.76, 1.0, 1.0))
    _set_input(b, ["Emission Strength"], 3.5)
    _set_input(b, ["Roughness"], 0.2)

    # 13. Powder-coat cabinet slate
    _, nt, b, _ = new_pbr("powder_slate")
    _set_input(b, ["Base Color"], (0.14, 0.165, 0.195, 1.0))
    _set_input(b, ["Metallic"], 0.38)
    _set_input(b, ["Roughness"], 0.42)

    # 14. Shadow Catcher Floor
    _, nt, b, _ = new_pbr("shadow_floor")
    _set_input(b, ["Base Color"], (0.85, 0.85, 0.85, 1.0))
    _set_input(b, ["Roughness"], 0.85)

    # 15. Deep port cavity void
    _, nt, b, _ = new_pbr("dark_port_void")
    _set_input(b, ["Base Color"], (0.005, 0.006, 0.008, 1.0))
    _set_input(b, ["Roughness"], 0.8)

    # 16. Cabinet glass door
    _, nt, b, _ = new_pbr("tinted_glass")
    _set_input(b, ["Base Color"], (0.10, 0.22, 0.34, 1.0))
    _set_input(b, ["Metallic"], 0.05)
    _set_input(b, ["Roughness"], 0.06)
    _set_input(b, ["Transmission Weight", "Transmission"], 0.65)
    _set_input(b, ["Alpha"], 0.55)

    # 17. IC package gray epoxy
    _, nt, b, _ = new_pbr("ic_epoxy")
    _set_input(b, ["Base Color"], (0.045, 0.048, 0.054, 1.0))
    _set_input(b, ["Roughness"], 0.52)

    # 18. Pure black matte override for clean Freestyle CAD edge pass
    m_blk = bpy.data.materials.new(name="__fs_black__")
    m_blk.use_nodes = True
    nt = m_blk.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    em.inputs["Strength"].default_value = 0.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["__fs_black__"] = m_blk

    return mats


def link_obj(obj, col):
    if obj.name not in col.objects:
        col.objects.link(obj)
    for c in list(obj.users_collection):
        if c != col:
            c.objects.unlink(obj)
    return obj


def rounded_rect_pts(w, d, r, segs=12):
    hw, hd = w * 0.5, d * 0.5
    r = min(r, hw * 0.9, hd * 0.9)
    pts = []
    corners = [
        (hw - r, hd - r, 0.0),
        (-hw + r, hd - r, math.pi * 0.5),
        (-hw + r, -hd + r, math.pi),
        (hw - r, -hd + r, math.pi * 1.5),
    ]
    for cx, cy, a0 in corners:
        for i in range(segs + 1):
            a = a0 + (math.pi * 0.5) * (i / segs)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def make_rounded_prism(name, w, d, h, r, z0, mat, col, wall=0.0, bevel=0.004, segs=12):
    bm = bmesh.new()
    outer = rounded_rect_pts(w, d, r, segs=segs)
    if wall <= 0.0:
        bot = [bm.verts.new((x, y, z0)) for x, y in outer]
        top = [bm.verts.new((x, y, z0 + h)) for x, y in outer]
        n = len(outer)
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((bot[i], bot[ni], top[ni], top[i]))
        bm.faces.new(list(reversed(bot)))
        bm.faces.new(top)
    else:
        inner = rounded_rect_pts(w - 2 * wall, d - 2 * wall, max(r - wall, 0.01), segs=segs)
        ob = [bm.verts.new((x, y, z0)) for x, y in outer]
        ot = [bm.verts.new((x, y, z0 + h)) for x, y in outer]
        ib = [bm.verts.new((x, y, z0)) for x, y in inner]
        it = [bm.verts.new((x, y, z0 + h)) for x, y in inner]
        n = len(outer)
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((ob[i], ob[ni], ot[ni], ot[i]))
            bm.faces.new((it[i], it[ni], ib[ni], ib[i]))
            bm.faces.new((ot[i], ot[ni], it[ni], it[i]))
            bm.faces.new((ib[i], ib[ni], ob[ni], ob[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        sharp_edges = [e for e in bm.edges if e.calc_face_angle(0.0) > 0.7]
        if sharp_edges:
            bmesh.ops.bevel(bm, geom=sharp_edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    apply_cad_normals(mesh, 28.0)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    add_edge_split_if_needed(obj, 28.0)
    return link_obj(obj, col)


def make_box(name, sx, sy, sz, loc, mat, col, bevel=0.0, rot=(0.0, 0.0, 0.0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if bevel > 0.0:
        apply_cad_normals(mesh, 28.0)
    else:
        for p in mesh.polygons:
            p.use_smooth = False
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    if bevel > 0.0:
        add_edge_split_if_needed(obj, 28.0)
    return link_obj(obj, col)


def make_cyl(name, r, h, loc, mat, col, verts=32, rot=(0.0, 0.0, 0.0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=r, radius2=r, depth=h)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    apply_cad_normals(mesh, 35.0)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    add_edge_split_if_needed(obj, 35.0)
    return link_obj(obj, col)


def make_annulus(name, r_out, r_in, h, z0, mat, col, segs=96, bevel=0.002):
    bm = bmesh.new()
    ob, ot, ib, it = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        ob.append(bm.verts.new((r_out * ca, r_out * sa, z0)))
        ot.append(bm.verts.new((r_out * ca, r_out * sa, z0 + h)))
        ib.append(bm.verts.new((r_in * ca, r_in * sa, z0)))
        it.append(bm.verts.new((r_in * ca, r_in * sa, z0 + h)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((ob[i], ob[ni], ot[ni], ot[i]))
        bm.faces.new((it[i], it[ni], ib[ni], ib[i]))
        bm.faces.new((ot[i], ot[ni], it[ni], it[i]))
        bm.faces.new((ib[i], ib[ni], ob[ni], ob[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        sharp = [e for e in bm.edges if e.calc_face_angle(0.0) > 0.8]
        if sharp:
            bmesh.ops.bevel(bm, geom=sharp, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    apply_cad_normals(mesh, 30.0)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    add_edge_split_if_needed(obj, 30.0)
    return link_obj(obj, col)


def bool_cut(target, cutter):
    # Temporarily disable EdgeSplit so exact boolean operates on clean manifold shell
    es_mod = target.modifiers.get("CAD_EdgeSplit")
    if es_mod:
        target.modifiers.remove(es_mod)
    c_es = cutter.modifiers.get("CAD_EdgeSplit")
    if c_es:
        cutter.modifiers.remove(c_es)
    mod = target.modifiers.new(name=f"CUT_{cutter.name}", type="BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    add_edge_split_if_needed(target, 28.0)


def make_col(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def build_neuralcube(spec, mats, mode="hero_3q"):
    dims = spec["dimensions_mm"]
    W = dims["width"] * MM
    D = dims["depth"] * MM
    H = dims["height"] * MM
    WALL = dims["wall_thickness"] * MM
    CR = dims["corner_radius"] * MM
    CH = dims["base_collar_height"] * MM
    CI = dims["base_collar_inset"] * MM
    TH = dims["top_plate_thickness"] * MM
    R_OUT = dims["louver_outer_dia"] * 0.5 * MM
    R_IN = dims["louver_inner_dia"] * 0.5 * MM
    L_CNT = int(dims.get("louver_count", 120))
    FH = dims.get("foot_height", 2.5) * MM

    body_z0 = FH + CH
    body_h = H - CH - FH

    g_feet = make_col("Feet")
    g_collar = make_col("BaseCollar")
    g_drawer = make_col("NVMeDrawer")
    g_cage = make_col("InnerCage")
    g_pcb = make_col("LogicBoard")
    g_shell = make_col("TiShell")
    g_cu = make_col("CopperThermal")
    g_fans = make_col("BlowerFans")
    g_top = make_col("TopCrown")
    g_switch = make_col("KillSwitch")
    g_io = make_col("PortsIO")

    # 1. Corner Elastomer Feet
    fx, fy = W * 0.36, D * 0.36
    for sx in (-1, 1):
        for sy in (-1, 1):
            make_cyl(f"Foot_{sx}_{sy}", 0.13, FH, (sx * fx, sy * fy, FH * 0.5), mats["elastomer"], g_feet)

    # 2. Recessed Deep-Navy Base Intake Collar
    make_rounded_prism("BaseCollar_Outer", W - 2 * CI, D - 2 * CI, CH * 0.72, CR - CI * 0.5, FH, mats["anodized_navy"], g_collar, wall=0.075, bevel=0.008)
    make_rounded_prism("BaseCollar_Plenum", W - 0.16, D - 0.16, CH * 0.45, CR - 0.04, FH + CH * 0.65, mats["dark_metal"], g_collar, wall=0.04, bevel=0.004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            make_box(f"CollarPost_{sx}_{sy}", 0.036, 0.036, CH, (sx * (W * 0.5 - 0.07), sy * (D * 0.5 - 0.07), FH + CH * 0.5), mats["anodized_navy"], g_collar, bevel=0.005)

    # 3. Bottom Forged-Carbon NVMe Drawer + 4 copper-shielded M.2 2280 SSDs
    dw, dd, dh = W - 0.24, D - 0.24, 0.12
    dz = FH + 0.025
    make_rounded_prism("NVMe_Tray", dw, dd, dh, 0.07, dz, mats["forged_cfrp"], g_drawer, wall=0.04, bevel=0.004)
    make_box("NVMe_Floor", dw - 0.04, dd - 0.04, 0.018, (0, 0, dz + 0.01), mats["dark_metal"], g_drawer, bevel=0.002)
    for i in range(4):
        sx = -0.465 + i * 0.31
        make_box(f"NVMe_PCB_{i}", 0.22, 0.80, 0.012, (sx, 0.0, dz + 0.032), mats["pcb_black"], g_drawer, bevel=0.001)
        make_box(f"NVMe_CuShield_{i}", 0.22, 0.72, 0.045, (sx, 0.02, dz + 0.062), mats["copper"], g_drawer, bevel=0.005)
        make_cyl(f"NVMe_Screw_{i}", 0.014, 0.015, (sx, -0.37, dz + 0.046), mats["ti_bright"], g_drawer, verts=16)

    # 4. Internal Steel Mid-Frame Cage
    make_rounded_prism("InnerCage", W - 0.26, D - 0.26, 0.13, 0.06, body_z0 + 0.02, mats["ti_bead"], g_cage, wall=0.022, bevel=0.003)
    make_box("InnerCage_Bridge", 0.90, 0.04, 0.11, (0, 0.15, body_z0 + 0.085), mats["dark_metal"], g_cage, bevel=0.002)
    for k in range(14):
        make_box(f"CageVent_{k}", 0.018, 0.02, 0.065, (-0.32 + k * 0.05, -0.70, body_z0 + 0.085), mats["dark_port_void"], g_cage)

    # 5. Main 12-Layer Matte-Black Logic Board (PCB)
    pcb_z = body_z0 + 0.165
    pw, pd = W - 0.22, D - 0.22
    make_rounded_prism("LogicBoard_PCB", pw, pd, 0.018, 0.05, pcb_z, mats["pcb_black"], g_pcb, bevel=0.002)
    for sx in (-1, 1):
        for sy in (-1, 1):
            make_cyl(f"PCB_Mount_{sx}_{sy}", 0.042, 0.022, (sx * (pw * 0.44), sy * (pd * 0.44), pcb_z + 0.009), mats["gold"], g_pcb, verts=20)
            make_cyl(f"PCB_Screw_{sx}_{sy}", 0.020, 0.030, (sx * (pw * 0.44), sy * (pd * 0.44), pcb_z + 0.015), mats["ti_bright"], g_pcb, verts=12)
    for idx, dx in enumerate((-0.24, 0.22)):
        make_box(f"CPU_Sub_{idx}", 0.36, 0.36, 0.018, (dx, 0.02, pcb_z + 0.026), mats["ic_epoxy"], g_pcb, bevel=0.003)
        make_box(f"CPU_Ring_{idx}", 0.30, 0.30, 0.022, (dx, 0.02, pcb_z + 0.032), mats["ti_bright"], g_pcb, bevel=0.003)
        make_box(f"CPU_Die_{idx}", 0.22, 0.22, 0.026, (dx, 0.02, pcb_z + 0.036), mats["silicon_die"], g_pcb, bevel=0.002)
    for row_i in range(8):
        ix = -0.58 + row_i * 0.14
        make_box(f"VRM_Ind_{row_i}", 0.085, 0.085, 0.055, (ix, 0.42, pcb_z + 0.045), mats["dark_metal"], g_pcb, bevel=0.004)
        make_cyl(f"VRM_Cap_{row_i}", 0.030, 0.058, (ix, 0.56, pcb_z + 0.046), mats["ti_bright"], g_pcb, verts=18)
    for col_i in range(6):
        iy = -0.35 + col_i * 0.13
        make_box(f"RAM_Pkg_{col_i}", 0.09, 0.09, 0.016, (-0.60, iy, pcb_z + 0.026), mats["ic_epoxy"], g_pcb, bevel=0.002)
    make_box("TPM_Enclave", 0.14, 0.14, 0.024, (0.58, 0.12, pcb_z + 0.030), mats["anodized_navy"], g_pcb, bevel=0.003)
    make_box("Gold_Header", 0.42, 0.045, 0.035, (0.0, -0.55, pcb_z + 0.035), mats["gold"], g_pcb, bevel=0.002)

    # 6. Copper Vapor-Chamber Heatsink + 36 Skived Fins + 4 Heat Pipes
    cu_z = pcb_z + 0.08
    make_box("Cu_ColdPlate", 0.96, 0.96, 0.036, (0.0, 0.02, cu_z), mats["copper"], g_cu, bevel=0.005)
    for sx in (-1, 1):
        for sy in (-1, 1):
            make_box(f"Cu_Ear_{sx}_{sy}", 0.12, 0.12, 0.028, (sx * 0.52, sy * 0.48 + 0.02, cu_z - 0.004), mats["copper"], g_cu, bevel=0.004)
            make_cyl(f"Cu_Bolt_{sx}_{sy}", 0.022, 0.06, (sx * 0.52, sy * 0.48 + 0.02, cu_z + 0.01), mats["ti_bright"], g_cu, verts=12)
    fin_n = 36
    for fi in range(fin_n):
        fx_i = -0.44 + (0.88 * fi / (fin_n - 1))
        make_box(f"Cu_Fin_{fi}", 0.010, 0.88, 0.19, (fx_i, 0.02, cu_z + 0.11), mats["copper"], g_cu, bevel=0.001)
    for px in (-0.42, -0.18, 0.18, 0.42):
        make_cyl(f"Cu_Pipe_{px:.2f}", 0.026, 0.98, (px, 0.02, cu_z + 0.032), mats["copper"], g_cu, verts=16, rot=(math.pi * 0.5, 0, 0))

    # 7. Dual Counter-Rotating Blower Fan Stack
    fan_z = cu_z + 0.27
    for s_idx, dz_f in enumerate((0.0, 0.105)):
        make_annulus(f"Fan_Shroud_{s_idx}", 0.52, 0.44, 0.085, fan_z + dz_f, mats["dark_metal"], g_fans, segs=48, bevel=0.004)
        make_cyl(f"Fan_Hub_{s_idx}", 0.17, 0.082, (0, 0.02, fan_z + dz_f + 0.042), mats["dark_metal"], g_fans, verts=32)
        for bi in range(11):
            ang = 2.0 * math.pi * bi / 11.0 + s_idx * 0.2
            bx = 0.29 * math.cos(ang)
            by = 0.02 + 0.29 * math.sin(ang)
            make_box(
                f"Fan_Blade_{s_idx}_{bi}", 0.24, 0.022, 0.068,
                (bx, by, fan_z + dz_f + 0.042), mats["dark_metal"], g_fans, bevel=0.002,
                rot=(0.45 * (1 if s_idx == 0 else -1), 0.18, ang)
            )
        make_box(f"Fan_Wire_{s_idx}", 0.18, 0.028, 0.022, (0.58, -0.05, fan_z + dz_f + 0.035), mats["dark_metal"], g_fans, bevel=0.002)

    # 8. Hollow Ti-6Al-4V Unibody Outer Chassis
    shell = make_rounded_prism("Ti_Unibody_Shell", W, D, body_h, CR, body_z0, mats["ti_bead"], g_shell, wall=WALL, bevel=0.009, segs=14)
    make_rounded_prism("Ti_Top_Bezel", W - 0.006, D - 0.006, 0.012, CR - 0.002, body_z0 + body_h - 0.008, mats["ti_bright"], g_shell, wall=0.020, bevel=0.002, segs=14)

    fy_face = -D * 0.5
    port_z = body_z0 + 0.20
    for idx, px in enumerate((-0.60, -0.44)):
        cutter = make_box(f"Cutter_TB5_{idx}", 0.090, 0.10, 0.036, (px, fy_face, port_z), mats["dark_port_void"], g_io, bevel=0.010)
        bool_cut(shell, cutter)
        make_box(f"TB5_Shell_{idx}", 0.088, 0.045, 0.034, (px, fy_face + 0.024, port_z), mats["dark_port_void"], g_io, bevel=0.008)
        make_box(f"TB5_Tongue_{idx}", 0.062, 0.035, 0.009, (px, fy_face + 0.018, port_z), mats["ti_bright"], g_io, bevel=0.001)
    cutter = make_box("Cutter_SD", 0.245, 0.10, 0.024, (-0.18, fy_face, port_z), mats["dark_port_void"], g_io, bevel=0.004)
    bool_cut(shell, cutter)
    make_box("SD_Interior", 0.242, 0.045, 0.022, (-0.18, fy_face + 0.024, port_z), mats["dark_port_void"], g_io, bevel=0.002)

    sw_x = 0.50
    sw_z = body_z0 + 0.21
    cutter = make_box("Cutter_KillSwitch", 0.275, 0.13, 0.125, (sw_x, fy_face, sw_z), mats["dark_port_void"], g_io, bevel=0.022)
    bool_cut(shell, cutter)
    make_box("KillSwitch_Backing", 0.268, 0.02, 0.118, (sw_x, fy_face + 0.056, sw_z), mats["dark_metal"], g_switch, bevel=0.004)
    make_box("KillSwitch_Body", 0.145, 0.068, 0.088, (sw_x - 0.030, fy_face + 0.036, sw_z), mats["anodized_crimson"], g_switch, bevel=0.010)
    for ki in range(11):
        kx = (sw_x - 0.080) + ki * 0.010
        make_box(f"KillKnurl_{ki}", 0.0045, 0.020, 0.072, (kx, fy_face + 0.001, sw_z), mats["anodized_crimson"], g_switch, bevel=0.001, rot=(0.0, 0.18, 0.0))
        make_box(f"KillKnurlB_{ki}", 0.0045, 0.018, 0.072, (kx, fy_face + 0.001, sw_z), mats["anodized_crimson"], g_switch, bevel=0.001, rot=(0.0, -0.18, 0.0))

    ry_face = D * 0.5
    rear_cut = make_box("Cutter_RearIO", 1.38, 0.12, 0.22, (0.0, ry_face, body_z0 + 0.23), mats["dark_port_void"], g_io, bevel=0.010)
    bool_cut(shell, rear_cut)
    make_box("RearIO_Plate", 1.37, 0.025, 0.215, (0.0, ry_face - 0.028, body_z0 + 0.23), mats["dark_metal"], g_io, bevel=0.004)
    for qi, qx in enumerate((-0.52, -0.30)):
        make_box(f"QSFP_{qi}", 0.16, 0.06, 0.105, (qx, ry_face - 0.012, body_z0 + 0.23), mats["ti_bright"], g_io, bevel=0.006)
        make_box(f"QSFP_Void_{qi}", 0.12, 0.04, 0.07, (qx, ry_face + 0.002, body_z0 + 0.23), mats["dark_port_void"], g_io)
        make_box(f"QSFP_LED_{qi}", 0.022, 0.015, 0.012, (qx, ry_face + 0.012, body_z0 + 0.30), mats["cyan_optic"], g_io)
    for ei, ex in enumerate((-0.06, 0.12)):
        make_box(f"RJ45_{ei}", 0.145, 0.06, 0.125, (ex, ry_face - 0.012, body_z0 + 0.23), mats["ti_bright"], g_io, bevel=0.005)
        make_box(f"RJ45_Void_{ei}", 0.11, 0.04, 0.088, (ex, ry_face + 0.002, body_z0 + 0.23), mats["dark_port_void"], g_io)
        make_box(f"RJ45_Pins_{ei}", 0.08, 0.015, 0.012, (ex, ry_face - 0.006, body_z0 + 0.26), mats["gold"], g_io)
    for ui, ux in enumerate((0.30, 0.42)):
        make_box(f"Rear_USBC_{ui}", 0.08, 0.05, 0.036, (ux, ry_face - 0.008, body_z0 + 0.23), mats["ti_bright"], g_io, bevel=0.008)
        make_box(f"Rear_USBC_V_{ui}", 0.06, 0.03, 0.02, (ux, ry_face + 0.004, body_z0 + 0.23), mats["dark_port_void"], g_io)
    make_cyl("Rear_DC_Barrel", 0.062, 0.055, (0.57, ry_face - 0.01, body_z0 + 0.23), mats["ti_bright"], g_io, verts=24, rot=(math.pi * 0.5, 0, 0))
    make_cyl("Rear_DC_Pin", 0.028, 0.058, (0.57, ry_face - 0.006, body_z0 + 0.23), mats["gold"], g_io, verts=16, rot=(math.pi * 0.5, 0, 0))
    for gi in range(22):
        gx = -0.58 + gi * 0.055
        make_box(f"Rear_Vent_{gi}", 0.022, 0.04, 0.14, (gx, ry_face - 0.025, body_z0 + 0.52), mats["copper"], g_io)

    # 9. Forged-Carbon Top Crown Plate + Crisp Recessed 120-Fin Radial Louver Ring
    top_z = body_z0 + body_h - TH * 0.55
    bm_top = bmesh.new()
    base_pts = rounded_rect_pts(W - 0.045, D - 0.045, CR - 0.02, segs=12)
    # Subdivide long straight edges so the matched inner circle has zero chord clipping over the louvers!
    top_outer = []
    for i in range(len(base_pts)):
        x0, y0 = base_pts[i]
        x1, y1 = base_pts[(i + 1) % len(base_pts)]
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / 0.06))
        for s in range(steps):
            t = s / steps
            top_outer.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    n_out = len(top_outer)
    ob_v = [bm_top.verts.new((x, y, top_z)) for x, y in top_outer]
    ot_v = [bm_top.verts.new((x, y, top_z + TH)) for x, y in top_outer]
    ib_v, it_v = [], []
    for x, y in top_outer:
        ang = math.atan2(y, x)
        ib_v.append(bm_top.verts.new((R_OUT * math.cos(ang), R_OUT * math.sin(ang), top_z)))
        it_v.append(bm_top.verts.new((R_OUT * math.cos(ang), R_OUT * math.sin(ang), top_z + TH)))
    for i in range(n_out):
        ni = (i + 1) % n_out
        bm_top.faces.new((ob_v[i], ob_v[ni], ot_v[ni], ot_v[i]))
        bm_top.faces.new((it_v[i], it_v[ni], ib_v[ni], ib_v[i]))
        bm_top.faces.new((ot_v[i], ot_v[ni], it_v[ni], it_v[i]))
        bm_top.faces.new((ib_v[i], ib_v[ni], ob_v[ni], ob_v[i]))
    bmesh.ops.recalc_face_normals(bm_top, faces=bm_top.faces)
    sharp = [e for e in bm_top.edges if e.calc_face_angle(0.0) > 0.7]
    if sharp:
        bmesh.ops.bevel(bm_top, geom=sharp, offset=0.004, segments=2, affect="EDGES", clamp_overlap=True)
    m_top = bpy.data.meshes.new("TopCrown_CFRP")
    bm_top.to_mesh(m_top)
    bm_top.free()
    apply_cad_normals(m_top, 26.0)
    obj_top = bpy.data.objects.new("TopCrown_CFRP", m_top)
    obj_top.data.materials.append(mats["forged_cfrp"])
    add_edge_split_if_needed(obj_top, 26.0)
    link_obj(obj_top, g_top)

    # Dark louver well underneath
    make_annulus("Louver_Well", R_OUT + 0.008, R_IN - 0.008, TH * 0.45, top_z - TH * 0.25, mats["dark_port_void"], g_top, segs=96, bevel=0.0)
    # Crisp flat central forged-carbon disc
    make_cyl("TopCrown_CenterDisc", R_IN - 0.010, TH, (0, 0, top_z + TH * 0.5), mats["forged_cfrp"], g_top, verts=96)
    # Flush chamfered dark-Ti rings framing louvers cleanly
    make_annulus("Louver_Ring_Out", R_OUT + 0.004, R_OUT - 0.010, TH + 0.002, top_z, mats["dark_metal"], g_top, segs=96, bevel=0.002)
    make_annulus("Louver_Ring_In", R_IN + 0.010, R_IN - 0.010, TH + 0.002, top_z, mats["dark_metal"], g_top, segs=96, bevel=0.002)
    # 120 crisp radial micro-louver blades slightly proud of dark well
    louver_r = 0.5 * (R_OUT + R_IN)
    louver_len = (R_OUT - R_IN) - 0.016
    for li in range(L_CNT):
        ang = 2.0 * math.pi * li / L_CNT
        lx = louver_r * math.cos(ang)
        ly = louver_r * math.sin(ang)
        make_box(f"Louver_{li}", louver_len, 0.007, TH * 0.85, (lx, ly, top_z + TH * 0.42), mats["ti_bead"], g_top, bevel=0.0005, rot=(0.40, 0.0, ang))

    # --- MODE-SPECIFIC TRANSFORMS & COMPOSITIONS ---
    if mode == "nvme_drawer":
        for o in g_drawer.objects:
            o.location.y -= 0.95
            o.location.z -= 0.08
    elif mode == "open_pcb":
        for grp in (g_top, g_fans, g_cu):
            grp.hide_render = True
            grp.hide_viewport = True
    elif mode == "cutaway":
        for target_obj in [shell, obj_top]:
            cbox = make_box(f"CutQ_{target_obj.name}", 1.15, 1.15, 1.25, (-0.575, -0.575, body_z0 + 0.42), mats["dark_port_void"], g_io)
            bool_cut(target_obj, cbox)
        for o in list(g_top.objects):
            if o.name.startswith("Louver_") and o.location.x < 0.0 and o.location.y < 0.0:
                o.hide_render = True
        for o in list(g_fans.objects):
            if o.name.startswith("Fan_Shroud"):
                cb = make_box(f"CutF_{o.name}", 1.1, 1.1, 0.5, (-0.55, -0.55, fan_z + 0.1), mats["dark_port_void"], g_io)
                bool_cut(o, cb)
    elif mode == "exploded":
        offsets = {
            g_top: 1.55,
            g_fans: 1.05,
            g_cu: 0.58,
            g_shell: 0.08,
            g_switch: 0.08,
            g_io: 0.08,
            g_pcb: -0.45,
            g_cage: -0.92,
            g_collar: -1.32,
            g_drawer: -1.68,
            g_feet: -1.85,
        }
        for grp, dz_off in offsets.items():
            for o in grp.objects:
                o.location.z += dz_off
    elif mode == "dual_cluster":
        all_objs = [o for o in bpy.data.objects if o.type == "MESH"]
        shift = 1.12
        for o in all_objs:
            o.location.x -= shift
            dup = o.copy()
            dup.data = o.data
            dup.location.x += 2.0 * shift
            link_obj(dup, g_shell)
        make_cyl("Optical_Link_L", 0.022, 0.55, (-0.52, ry_face + 0.25, body_z0 + 0.23), mats["cyan_optic"], g_io, rot=(math.pi * 0.5, 0, 0))
        make_cyl("Optical_Link_R", 0.022, 0.55, (0.52, ry_face + 0.25, body_z0 + 0.23), mats["cyan_optic"], g_io, rot=(math.pi * 0.5, 0, 0))
        make_cyl("Optical_Link_Bus", 0.022, 1.08, (0.0, ry_face + 0.50, body_z0 + 0.23), mats["cyan_optic"], g_io, rot=(0, math.pi * 0.5, 0))
    elif mode == "flatlay":
        for o in bpy.data.objects:
            if o.type == "MESH":
                o.location.x -= 0.72
                o.location.y += 0.15
        g_kit = make_col("StudioKit")
        make_rounded_prism("Kit_DockPlate", 1.25, 0.85, 0.035, 0.08, 0.0, mats["anodized_navy"], g_kit, bevel=0.004)
        for o in g_kit.objects:
            o.location.x = 1.05
            o.location.y = 0.22
        make_cyl("Kit_PowerPuck", 0.22, 0.09, (0.78, -0.58, 0.045), mats["forged_cfrp"], g_kit, verts=36)
        make_cyl("Kit_PuckRing", 0.225, 0.02, (0.78, -0.58, 0.08), mats["ti_bright"], g_kit, verts=36)
        make_cyl("Kit_TorxHandle", 0.045, 0.52, (1.35, -0.52, 0.045), mats["anodized_crimson"], g_kit, verts=16, rot=(0, math.pi * 0.5, 0.25))
        make_cyl("Kit_TorxShaft", 0.014, 0.42, (1.02, -0.60, 0.045), mats["ti_bright"], g_kit, verts=12, rot=(0, math.pi * 0.5, 0.25))
        make_cyl("Kit_FiberCoil", 0.28, 0.028, (1.15, 0.28, 0.055), mats["cyan_optic"], g_kit, verts=36)
        make_cyl("Kit_FiberCore", 0.22, 0.032, (1.15, 0.28, 0.057), mats["anodized_navy"], g_kit, verts=36)
    elif mode == "cmf":
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        g_cmf = make_col("CMFTiles")
        swatches = [
            ("Swatch_Ti", mats["ti_bead"], (-1.15, 0.48)),
            ("Swatch_CFRP", mats["forged_cfrp"], (0.0, 0.48)),
            ("Swatch_Navy", mats["anodized_navy"], (1.15, 0.48)),
            ("Swatch_Crimson", mats["anodized_crimson"], (-1.15, -0.48)),
            ("Swatch_Copper", mats["copper"], (0.0, -0.48)),
            ("Swatch_FKM", mats["elastomer"], (1.15, -0.48)),
        ]
        for nm, mt, (sx, sy) in swatches:
            make_rounded_prism(nm, 0.96, 0.72, 0.14, 0.07, 0.0, mt, g_cmf, bevel=0.015)
            bpy.data.objects[nm].location = (sx, sy, 0.0)
            make_cyl(f"{nm}_Boss", 0.12, 0.04, (sx + 0.26, sy - 0.18, 0.14), mats["ti_bright"], g_cmf, verts=28)

    anchors = {
        "bbox_w_l": (-W * 0.5, -D * 0.5, FH),
        "bbox_w_r": (W * 0.5, -D * 0.5, FH),
        "bbox_h_b": (-W * 0.5, -D * 0.5, FH),
        "bbox_h_t": (-W * 0.5, -D * 0.5, H),
        "bbox_d_f": (W * 0.5, -D * 0.5, FH + 0.05),
        "bbox_d_b": (W * 0.5, D * 0.5, FH + 0.05),
        "top_cfrp": (0.58, -0.58, H),
        "louver_ring": (R_OUT * 0.72, R_OUT * 0.60, H),
        "tb5_ports": (-0.52, -D * 0.5, port_z),
        "sd_slot": (-0.18, -D * 0.5, port_z),
        "kill_switch": (sw_x - 0.03, -D * 0.5, sw_z),
        # Visible front-right corner of deep-navy intake collar!
        "base_collar": (W * 0.5 - 0.04, -D * 0.5 + 0.28, FH + CH * 0.35),
        "rear_qsfp": (-0.41, D * 0.5, body_z0 + 0.23),
        "rear_rj45": (0.03, D * 0.5, body_z0 + 0.23),
        "rear_dc": (0.57, D * 0.5, body_z0 + 0.23),
        "cu_stack": (0.0, 0.02, cu_z + 0.14),
        "cpu_die": (-0.24, 0.02, pcb_z + 0.05),
        "nvme_bay": (0.0, -0.95 if mode == "nvme_drawer" else 0.0, dz + 0.06),
        "center": (0.0, 0.0, H * 0.5),
    }
    return anchors


def build_archetype(spec, mats, mode="hero_3q"):
    arch = spec.get("archetype", "outdoor_cabinet")
    dims = spec["dimensions_mm"]
    g = make_col("Archetype")

    raw_max = max(dims["width"], dims["depth"], dims["height"], 100.0)
    sc = 2.1 / raw_max
    W = dims["width"] * sc
    D = dims["depth"] * sc
    H = dims["height"] * sc

    if arch == "outdoor_cabinet":
        make_box("Pad_Base", W * 1.14, D * 1.14, 0.09, (0, 0, 0.045), mats["dark_metal"], g, bevel=0.01)
        cab = make_rounded_prism("Cab_Body", W, D, H * 0.90, 0.04, 0.09, mats["powder_slate"], g, wall=0.03, bevel=0.01)
        make_rounded_prism("Cab_Hood", W + 0.06, D + 0.08, 0.08, 0.04, 0.09 + H * 0.90, mats["anodized_navy"], g, bevel=0.008)
        make_box("Door_Seam", W * 0.88, 0.02, H * 0.78, (0, -D * 0.5 - 0.005, 0.09 + H * 0.45), mats["ti_bead"], g, bevel=0.006)
        make_box("HMI_Screen", W * 0.34, 0.025, H * 0.14, (-W * 0.16, -D * 0.5 - 0.016, 0.09 + H * 0.62), mats["tinted_glass"], g, bevel=0.004)
        make_box("HMI_Glow", W * 0.28, 0.01, H * 0.09, (-W * 0.16, -D * 0.5 - 0.012, 0.09 + H * 0.62), mats["cyan_optic"], g)
        make_cyl("EStop_Collar", 0.055, 0.03, (W * 0.22, -D * 0.5 - 0.015, 0.09 + H * 0.62), mats["gold"], g, verts=24, rot=(math.pi * 0.5, 0, 0))
        make_cyl("EStop_Button", 0.040, 0.045, (W * 0.22, -D * 0.5 - 0.030, 0.09 + H * 0.62), mats["anodized_crimson"], g, verts=24, rot=(math.pi * 0.5, 0, 0))
        for i in range(10):
            make_box(f"Cab_Louver_{i}", W * 0.68, 0.025, 0.024, (0, -D * 0.5 - 0.016, 0.24 + i * 0.055), mats["dark_metal"], g, bevel=0.002, rot=(0.45, 0, 0))
        for m_i in range(3):
            mz = 0.38 + m_i * 0.42
            make_box(f"PowerMod_{m_i}", W * 0.72, D * 0.62, 0.26, (0, 0.02, mz), mats["forged_cfrp"], g, bevel=0.006)
            make_box(f"BusBar_{m_i}", W * 0.60, 0.04, 0.06, (0, -D * 0.28, mz), mats["copper"], g, bevel=0.003)
        if mode == "cutaway":
            cb = make_box("CutCab", W * 0.65, D * 0.85, H * 0.85, (-W * 0.28, -D * 0.35, 0.09 + H * 0.5), mats["dark_port_void"], g)
            bool_cut(cab, cb)
            for o in list(g.objects):
                if o.name in ("Door_Seam", "HMI_Screen", "HMI_Glow") or o.name.startswith("Cab_Louver_"):
                    o.hide_render = True
        elif mode == "exploded":
            for o in g.objects:
                if o.name in ("Door_Seam", "HMI_Screen", "HMI_Glow", "EStop_Collar", "EStop_Button") or o.name.startswith("Cab_Louver_"):
                    o.location.y -= 0.72
                elif o.name == "Cab_Hood":
                    o.location.z += 0.42
                elif o.name.startswith(("PowerMod_", "BusBar_")):
                    o.location.y += 0.38
    elif arch == "rack_enclosure":
        make_rounded_prism("Rack_Shell", W, D, H, 0.02, 0.05, mats["ti_bead"], g, wall=0.02, bevel=0.005)
        make_box("Ear_L", 0.09, 0.03, H, (-W * 0.5 - 0.04, -D * 0.48, 0.05 + H * 0.5), mats["anodized_navy"], g, bevel=0.003)
        make_box("Ear_R", 0.09, 0.03, H, (W * 0.5 + 0.04, -D * 0.48, 0.05 + H * 0.5), mats["anodized_navy"], g, bevel=0.003)
        for q in range(4):
            qx = -W * 0.32 + q * 0.18
            make_box(f"QSFP_Port_{q}", 0.11, 0.04, H * 0.45, (qx, -D * 0.5 - 0.01, 0.05 + H * 0.5), mats["ti_bright"], g, bevel=0.003)
            make_box(f"QSFP_LED_{q}", 0.02, 0.02, 0.02, (qx, -D * 0.5 - 0.025, 0.05 + H * 0.8), mats["cyan_optic"], g)
        make_box("Rack_Kill", 0.09, 0.05, H * 0.42, (W * 0.35, -D * 0.5 - 0.015, 0.05 + H * 0.5), mats["anodized_crimson"], g, bevel=0.005)
    else:
        make_cyl("Pod_Base", W * 0.48, 0.16, (0, 0, 0.08), mats["anodized_navy"], g, verts=48)
        make_cyl("Pod_Body", W * 0.46, H * 0.72, (0, 0, 0.16 + H * 0.36), mats["ti_bead"], g, verts=48)
        make_cyl("Pod_Dome", W * 0.44, 0.18, (0, 0, 0.16 + H * 0.72 + 0.06), mats["forged_cfrp"], g, verts=48)
        make_annulus("Pod_Ring", W * 0.48, W * 0.41, 0.05, 0.16 + H * 0.68, mats["cyan_optic"], g, segs=48, bevel=0.0)

    return {
        "bbox_w_l": (-W * 0.5, -D * 0.5, 0.05),
        "bbox_w_r": (W * 0.5, -D * 0.5, 0.05),
        "bbox_h_b": (-W * 0.5, -D * 0.5, 0.05),
        "bbox_h_t": (-W * 0.5, -D * 0.5, H + 0.09),
        "bbox_d_f": (W * 0.5, -D * 0.5, 0.09),
        "bbox_d_b": (W * 0.5, D * 0.5, 0.09),
        "top_cfrp": (0.0, -D * 0.3, H + 0.09),
        "kill_switch": (W * 0.22, -D * 0.5, H * 0.62),
        "base_collar": (-W * 0.5, -D * 0.2, 0.08),
        "center": (0.0, 0.0, H * 0.5),
    }


def setup_studio(mode, bg_style, mats, archetype="neural_cube"):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transparent_max_bounces = 2
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sc.view_settings.exposure = 0.10 if bg_style == "light" else 0.0

    world = bpy.data.worlds.new("StudioWorld")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        if bg_style == "light":
            bg.inputs["Color"].default_value = (0.72, 0.74, 0.78, 1.0)
            bg.inputs["Strength"].default_value = 0.42
        else:
            bg.inputs["Color"].default_value = (0.12, 0.14, 0.18, 1.0)
            bg.inputs["Strength"].default_value = 0.28

    if mode not in ("exploded", "nvme_drawer"):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=10.0)
        m_fl = bpy.data.meshes.new("ShadowFloor")
        bm.to_mesh(m_fl)
        bm.free()
        floor = bpy.data.objects.new("ShadowFloor", m_fl)
        floor.location = (0, 0, -0.001)
        floor.is_shadow_catcher = True
        floor.data.materials.append(mats["shadow_floor"])
        sc.collection.objects.link(floor)

    def add_area(name, loc, target, power, size, size_y=None, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = power
        ld.color = color
        ld.shape = "RECTANGLE" if size_y else "SQUARE"
        ld.size = size
        if size_y:
            ld.size_y = size_y
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        direction = Vector(target) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    add_area("KeySoftbox", (-4.2, -3.2, 4.2), (0, 0, 0.45), 115.0, 3.2, 2.2, (1.0, 0.99, 0.97))
    add_area("FillSoftbox", (4.2, -2.8, 2.2), (0, 0, 0.45), 55.0, 4.0, 2.6, (0.90, 0.95, 1.0))
    add_area("RimStrip", (1.2, 4.2, 3.6), (0, 0, 0.55), 110.0, 4.8, 1.0, (0.96, 0.98, 1.0))
    add_area("TopOverhead", (0.0, -0.2, 5.4), (0, 0, 0.5), 35.0, 3.0, 3.0, (1.0, 1.0, 1.0))

    cam_presets = {
        "hero_3q":      ((-3.65, -3.65, 2.38), (0.0, 0.0, 0.42), 54.0),
        "front":        ((0.0, -4.65, 0.52), (0.0, 0.0, 0.44), 60.0),
        "rear":         ((3.40, 3.60, 2.05), (0.0, 0.0, 0.44), 52.0),
        "top":          ((0.0, -0.35, 4.65), (0.0, 0.0, 0.44), 55.0),
        "nvme_drawer":  ((-2.65, -4.15, 1.25), (0.0, -0.35, 0.25), 50.0),
        "macro_switch": ((0.18, -2.02, 0.48), (0.45, -0.92, 0.34), 85.0),
        "macro_rear":   ((1.05, 2.35, 0.85), (0.05, 0.90, 0.42), 70.0),
        "cutaway":      ((-3.55, -3.55, 2.38), (0.0, 0.0, 0.44), 52.0),
        "open_pcb":     ((-2.75, -2.65, 3.15), (0.0, 0.0, 0.35), 52.0),
        "dual_cluster": ((-4.0, -5.4, 2.55), (0.0, 0.0, 0.42), 48.0),
        "flatlay":      ((0.0, -0.85, 5.45), (0.12, 0.0, 0.25), 48.0),
        "cmf":          ((0.0, -2.55, 3.75), (0.0, 0.0, 0.05), 50.0),
        "exploded":     ((-5.8, -6.2, 2.75), (0.0, 0.0, 0.15), 34.0),
    }
    if archetype == "outdoor_cabinet":
        cam_presets["hero_3q"] = ((-3.55, -3.95, 1.95), (0.0, 0.0, 1.05), 48.0)
        cam_presets["front"] = ((0.0, -4.9, 1.08), (0.0, 0.0, 1.05), 52.0)
        cam_presets["cutaway"] = ((-3.55, -3.95, 1.95), (0.0, 0.0, 1.05), 48.0)
        cam_presets["exploded"] = ((-4.8, -5.2, 2.25), (0.0, 0.0, 1.05), 36.0)
    elif archetype == "rack_enclosure":
        cam_presets["hero_3q"] = ((-2.95, -3.15, 1.35), (0.0, 0.0, 0.25), 52.0)
    elif archetype == "sensor_pod":
        cam_presets["hero_3q"] = ((-3.1, -3.2, 2.05), (0.0, 0.0, 0.95), 52.0)

    loc, tgt, lens = cam_presets.get(mode, cam_presets["hero_3q"])
    cd = bpy.data.cameras.new("MainCam")
    cd.lens = lens
    cd.clip_start = 0.05
    cd.clip_end = 100.0
    co = bpy.data.objects.new("MainCam", cd)
    co.location = loc
    direction = Vector(tgt) - Vector(loc)
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co
    return co


def render_shot(spec, shot, out_dir: Path, res_x: int, res_y: int, samples: int, render_lines: bool = True):
    t0 = time.perf_counter()
    clear_scene()
    mats = make_materials()
    mode = shot["mode"]
    bg_style = shot.get("bg", "light")
    arch = spec.get("archetype", "neural_cube")

    cam_override = None
    if arch == "neural_cube":
        anchors_3d = build_neuralcube(spec, mats, mode=mode)
    elif arch in ("outdoor_cabinet", "rack_enclosure", "sensor_pod"):
        anchors_3d = build_archetype(spec, mats, mode=mode)
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import blender_archetypes_ext
        helpers = {
            "make_box": make_box,
            "make_cyl": make_cyl,
            "make_annulus": make_annulus,
            "make_rounded_prism": make_rounded_prism,
            "make_col": make_col,
        }
        anchors_3d, cam_override = blender_archetypes_ext.build_extended_archetype(arch, spec, mats, mode, helpers)
        if anchors_3d is None:
            anchors_3d = build_archetype(spec, mats, mode=mode)

    cam = setup_studio(mode, bg_style, mats, archetype=arch)
    if cam_override is not None:
        loc, tgt, lens = cam_override
        cam.location = loc
        cam.data.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc = bpy.context.scene
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.cycles.samples = samples
    sc.render.threads_mode = "AUTO"

    # 1. Beauty RGBA pass
    beauty_path = out_dir / f"raw_{shot['code']}_{shot['slug']}.png"
    sc.render.use_freestyle = False
    sc.render.filepath = str(beauty_path)
    bpy.ops.render.render(write_still=True)

    # 2. Exact 3D -> 2D anchor projection
    anchors_2d = {}
    for k, xyz in anchors_3d.items():
        co_2d = world_to_camera_view(sc, cam, Vector(xyz))
        anchors_2d[k] = [round(co_2d.x * res_x, 1), round((1.0 - co_2d.y) * res_y, 1)]
    anchor_path = out_dir / f"anchors_{shot['code']}.json"
    anchor_path.write_text(json.dumps({"shot": shot["code"], "res": [res_x, res_y], "anchors": anchors_2d}, indent=2))

    # 3. Foolproof anti-aliased white Freestyle CAD line pass on pure black background
    line_path = None
    if render_lines:
        line_path = out_dir / f"lines_{shot['code']}_{shot['slug']}.png"
        for obj in list(sc.objects):
            if obj.name == "ShadowFloor":
                obj.hide_render = True
        sc.render.film_transparent = False
        sc.render.image_settings.color_mode = "RGB"
        if sc.world and sc.world.use_nodes:
            bg_n = sc.world.node_tree.nodes.get("Background")
            if bg_n:
                bg_n.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
                bg_n.inputs["Strength"].default_value = 0.0
        vl = bpy.context.view_layer
        vl.material_override = mats["__fs_black__"]
        sc.cycles.samples = 1
        sc.cycles.use_adaptive_sampling = False
        sc.render.use_freestyle = True
        sc.render.line_thickness = 1.65
        vl.use_freestyle = True
        fs = vl.freestyle_settings
        fs.crease_angle = math.radians(32.0)
        for ls in list(fs.linesets):
            fs.linesets.remove(ls)
        ls = fs.linesets.new("CAD_Edges")
        ls.select_silhouette = True
        ls.select_border = True
        ls.select_crease = True
        ls.select_contour = True
        ls.select_external_contour = True
        linestyle = ls.linestyle
        linestyle.color = (0.94, 0.98, 1.0)
        linestyle.alpha = 1.0
        linestyle.thickness = 1.45
        sc.render.filepath = str(line_path)
        bpy.ops.render.render(write_still=True)

    dt = time.perf_counter() - t0
    return {
        "code": shot["code"],
        "slug": shot["slug"],
        "beauty": str(beauty_path),
        "lines": str(line_path) if line_path else None,
        "anchors": str(anchor_path),
        "seconds": round(dt, 2),
        "beauty_bytes": beauty_path.stat().st_size if beauty_path.exists() else 0,
    }


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--spec", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--res", default="1120x700")
    p.add_argument("--samples", type=int, default=20)
    p.add_argument("--shots", default="all")
    args = p.parse_args(argv)

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rx, ry = [int(v) for v in args.res.lower().split("x")]

    todo = []
    wanted = None if args.shots == "all" else {s.strip() for s in args.shots.split(",")}
    for s in spec.get("shots", []):
        if wanted is None or s["code"] in wanted:
            todo.append((s, True))
    if spec.get("exploded_shot"):
        es = spec["exploded_shot"]
        if wanted is None or es["code"] in wanted:
            todo.append((es, False))

    results = []
    for shot, do_lines in todo:
        print(f"[CAD_STUDIO] Rendering {spec['device_id']} {shot['code']} ({shot['slug']}) {rx}x{ry} @ {args.samples} spp...", flush=True)
        r = render_shot(spec, shot, out_dir, rx, ry, args.samples, render_lines=do_lines)
        results.append(r)
        print(f"[CAD_STUDIO] Done {shot['code']} in {r['seconds']}s ({r['beauty_bytes']//1024} KB)", flush=True)

    meta_path = out_dir / "render_metrics.json"
    meta_path.write_text(json.dumps({"spec": spec["device_id"], "res": args.res, "samples": args.samples, "renders": results}, indent=2))
    print(f"[CAD_STUDIO] Metrics saved -> {meta_path}", flush=True)


if __name__ == "__main__":
    main()
