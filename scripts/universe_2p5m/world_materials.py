#!/usr/bin/env python3
"""Procedural PBR material library for the OPO 2.5M Universe & Infrastructure engine.

Covers terrain, flora, water, roads, concrete, brick, glass, alloys, wood,
cardboard, paper, raw minerals/crystals, fauna, insects, fire, clouds, lightning,
and OPO hardware accents. Zero external textures or image_gen.
"""
from __future__ import annotations

import bpy


def _set(node, names, val):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = val
            return node.inputs[n]
    return None


def make_world_materials() -> dict:
    mats: dict = {}

    def pbr(name: str):
        m = bpy.data.materials.new(name=name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
        mats[name] = m
        return m, nt, b, out

    def solid(name, rgba, metallic=0.0, rough=0.5, coat=0.0, alpha=1.0, ior=1.45,
              trans=0.0, emit=None, emit_str=0.0, sss=0.0):
        _, _, b, _ = pbr(name)
        _set(b, ["Base Color"], rgba)
        _set(b, ["Metallic"], metallic)
        _set(b, ["Roughness"], rough)
        _set(b, ["Coat Weight", "Clearcoat"], coat)
        _set(b, ["IOR"], ior)
        _set(b, ["Transmission Weight", "Transmission"], trans)
        _set(b, ["Alpha"], alpha)
        if sss > 0:
            _set(b, ["Subsurface Weight", "Subsurface"], sss)
        if emit is not None:
            _set(b, ["Emission Color", "Emission"], emit)
            _set(b, ["Emission Strength"], emit_str)
        return mats[name]

    def noisy(name, c1, c2, scale=18.0, detail=6.0, rough_lo=0.45, rough_hi=0.85,
              metallic=0.0, bump_str=0.12, coat=0.0):
        _, nt, b, _ = pbr(name)
        _set(b, ["Metallic"], metallic)
        _set(b, ["Coat Weight", "Clearcoat"], coat)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = scale
        ns.inputs["Detail"].default_value = detail
        ns.inputs["Roughness"].default_value = 0.62
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].position = 0.25
        cr.color_ramp.elements[0].color = c1
        cr.color_ramp.elements[1].position = 0.78
        cr.color_ramp.elements[1].color = c2
        rr = nt.nodes.new("ShaderNodeMapRange")
        rr.inputs["To Min"].default_value = rough_lo
        rr.inputs["To Max"].default_value = rough_hi
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump_str
        bmp.inputs["Distance"].default_value = 0.02
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
        nt.links.new(ns.outputs["Fac"], cr.inputs["Fac"])
        nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(ns.outputs["Fac"], rr.inputs["Value"])
        nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
        nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
        return mats[name]

    # Terrain & Biomes
    noisy("terrain_rock", (0.14, 0.145, 0.155, 1), (0.34, 0.32, 0.29, 1), scale=12.0, bump_str=0.22, rough_lo=0.72, rough_hi=0.94)
    noisy("terrain_meadow", (0.075, 0.175, 0.055, 1), (0.16, 0.29, 0.085, 1), scale=14.0, bump_str=0.14, rough_lo=0.74, rough_hi=0.92)
    noisy("terrain_sand", (0.62, 0.49, 0.31, 1), (0.78, 0.65, 0.44, 1), scale=22.0, bump_str=0.10, rough_lo=0.78, rough_hi=0.95)
    noisy("snow_ice", (0.78, 0.85, 0.92, 1), (0.94, 0.97, 1.0, 1), scale=16.0, bump_str=0.06, rough_lo=0.28, rough_hi=0.52, coat=0.25)
    noisy("soil_clay", (0.17, 0.10, 0.06, 1), (0.31, 0.18, 0.11, 1), scale=20.0, bump_str=0.20, rough_lo=0.82, rough_hi=0.96)
    noisy("ore_granite", (0.18, 0.19, 0.22, 1), (0.48, 0.46, 0.43, 1), scale=30.0, bump_str=0.24, rough_lo=0.55, rough_hi=0.88)

    # Flora
    noisy("bark_oak", (0.11, 0.07, 0.042, 1), (0.22, 0.145, 0.09, 1), scale=28.0, detail=8.0, bump_str=0.26, rough_lo=0.82, rough_hi=0.96)
    noisy("leaf_emerald", (0.045, 0.165, 0.055, 1), (0.14, 0.34, 0.095, 1), scale=18.0, bump_str=0.08, rough_lo=0.45, rough_hi=0.72)
    noisy("leaf_pine", (0.025, 0.105, 0.048, 1), (0.065, 0.21, 0.085, 1), scale=24.0, bump_str=0.10, rough_lo=0.52, rough_hi=0.78)
    noisy("leaf_shrub", (0.055, 0.19, 0.065, 1), (0.18, 0.36, 0.10, 1), scale=20.0, bump_str=0.10, rough_lo=0.48, rough_hi=0.76)
    noisy("flower_accent", (0.68, 0.14, 0.26, 1), (0.88, 0.36, 0.48, 1), scale=18.0, bump_str=0.04, rough_lo=0.42, rough_hi=0.65)
    noisy("grass_blade", (0.065, 0.23, 0.048, 1), (0.22, 0.42, 0.085, 1), scale=12.0, bump_str=0.05, rough_lo=0.42, rough_hi=0.68)

    # Wood, Cardboard & Paper
    noisy("wood_timber", (0.28, 0.17, 0.09, 1), (0.48, 0.31, 0.17, 1), scale=16.0, detail=6.0, bump_str=0.09, rough_lo=0.55, rough_hi=0.78)
    noisy("wood_walnut", (0.11, 0.065, 0.038, 1), (0.21, 0.125, 0.072, 1), scale=18.0, detail=7.0, bump_str=0.07, rough_lo=0.32, rough_hi=0.50, coat=0.28)
    noisy("cardboard_kraft", (0.44, 0.30, 0.17, 1), (0.58, 0.42, 0.25, 1), scale=46.0, detail=8.0, bump_str=0.14, rough_lo=0.80, rough_hi=0.96)
    noisy("cardboard_flute", (0.36, 0.24, 0.13, 1), (0.50, 0.35, 0.20, 1), scale=60.0, detail=7.0, bump_str=0.16, rough_lo=0.84, rough_hi=0.97)
    noisy("paper_rag", (0.86, 0.84, 0.79, 1), (0.95, 0.94, 0.90, 1), scale=64.0, detail=6.0, bump_str=0.04, rough_lo=0.78, rough_hi=0.92)
    noisy("paper_ink", (0.72, 0.77, 0.84, 1), (0.84, 0.87, 0.91, 1), scale=38.0, bump_str=0.03, rough_lo=0.74, rough_hi=0.88)

    # Civil, Roads & Architecture
    noisy("asphalt", (0.045, 0.048, 0.052, 1), (0.105, 0.11, 0.118, 1), scale=58.0, detail=9.0, bump_str=0.22, rough_lo=0.74, rough_hi=0.94)
    noisy("concrete", (0.36, 0.37, 0.38, 1), (0.56, 0.56, 0.55, 1), scale=24.0, detail=7.0, bump_str=0.14, rough_lo=0.72, rough_hi=0.92)
    noisy("brick_terracotta", (0.34, 0.13, 0.085, 1), (0.52, 0.21, 0.135, 1), scale=36.0, bump_str=0.18, rough_lo=0.74, rough_hi=0.92)
    noisy("stucco_warm", (0.72, 0.69, 0.63, 1), (0.85, 0.82, 0.76, 1), scale=40.0, bump_str=0.09, rough_lo=0.70, rough_hi=0.88)
    noisy("slate_roof", (0.075, 0.088, 0.108, 1), (0.15, 0.17, 0.20, 1), scale=34.0, bump_str=0.12, rough_lo=0.50, rough_hi=0.72)
    noisy("marble_vein", (0.74, 0.75, 0.77, 1), (0.94, 0.94, 0.95, 1), scale=8.5, detail=8.0, bump_str=0.02, rough_lo=0.14, rough_hi=0.28, coat=0.45)
    solid("road_stripe", (0.92, 0.74, 0.14, 1), rough=0.62)
    solid("lane_white", (0.91, 0.92, 0.93, 1), rough=0.62)
    solid("safety_yellow", (0.88, 0.64, 0.06, 1), metallic=0.25, rough=0.34, coat=0.2)
    solid("ceramic_white", (0.90, 0.89, 0.86, 1), rough=0.18, coat=0.55)
    solid("fabric_slate", (0.16, 0.21, 0.28, 1), rough=0.92)
    solid("fabric_cream", (0.76, 0.72, 0.64, 1), rough=0.90)
    solid("polymer_teal", (0.06, 0.42, 0.50, 1), rough=0.32, coat=0.35)
    solid("rubber_tire", (0.024, 0.026, 0.028, 1), rough=0.78)
    solid("glass_arch", (0.16, 0.34, 0.48, 1), metallic=0.25, rough=0.05, coat=1.0, ior=1.52, trans=0.45)
    solid("glass_cullet", (0.18, 0.64, 0.72, 1), rough=0.06, ior=1.51, trans=0.82)

    # Water
    _, nt, b, _ = pbr("water_ocean")
    _set(b, ["Base Color"], (0.025, 0.24, 0.44, 1))
    _set(b, ["Roughness"], 0.05)
    _set(b, ["IOR"], 1.333)
    _set(b, ["Transmission Weight", "Transmission"], 0.68)
    _set(b, ["Coat Weight", "Clearcoat"], 0.9)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 18.0
    ns.inputs["Detail"].default_value = 6.0
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.08
    bmp.inputs["Distance"].default_value = 0.02
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    solid("foam_white", (0.86, 0.93, 0.98, 1), rough=0.42)

    # Metals & Aerospace
    solid("steel_struct", (0.34, 0.37, 0.41, 1), metallic=0.92, rough=0.30)
    solid("dark_steel", (0.06, 0.065, 0.075, 1), metallic=0.88, rough=0.36)
    solid("aluminum_brushed", (0.68, 0.71, 0.75, 1), metallic=0.96, rough=0.22)
    solid("copper_raw", (0.78, 0.37, 0.19, 1), metallic=0.98, rough=0.20)
    solid("brass_alloy", (0.76, 0.56, 0.19, 1), metallic=0.96, rough=0.22)
    solid("gold_mli", (0.92, 0.66, 0.14, 1), metallic=0.99, rough=0.26, coat=0.35)
    solid("solar_cell", (0.025, 0.06, 0.22, 1), metallic=0.82, rough=0.10, coat=0.95)
    solid("anodized_navy", (0.022, 0.075, 0.185, 1), metallic=0.86, rough=0.28, coat=0.3)
    solid("paint_crimson", (0.58, 0.045, 0.055, 1), metallic=0.52, rough=0.22, coat=0.9)
    solid("paint_cobalt", (0.05, 0.21, 0.58, 1), metallic=0.58, rough=0.20, coat=0.9)
    solid("paint_pearl", (0.82, 0.84, 0.87, 1), metallic=0.32, rough=0.18, coat=0.95)
    solid("paint_orange", (0.84, 0.28, 0.04, 1), metallic=0.35, rough=0.28, coat=0.75)

    # Fauna & Insects
    noisy("fur_fawn", (0.34, 0.21, 0.11, 1), (0.56, 0.37, 0.20, 1), scale=36.0, bump_str=0.12, rough_lo=0.76, rough_hi=0.94)
    noisy("fur_cream", (0.68, 0.60, 0.49, 1), (0.85, 0.78, 0.68, 1), scale=40.0, bump_str=0.09, rough_lo=0.78, rough_hi=0.95)
    solid("chitin_irid", (0.03, 0.24, 0.22, 1), metallic=0.86, rough=0.16, coat=0.95)
    solid("chitin_amber", (0.48, 0.22, 0.04, 1), metallic=0.55, rough=0.22, coat=0.8)
    solid("wing_membrane", (0.72, 0.88, 0.96, 1), rough=0.14, trans=0.72, alpha=0.52)

    # Raw Crystals & Minerals
    solid("ore_crystal", (0.28, 0.56, 0.94, 1), rough=0.08, ior=1.55, trans=0.75, coat=0.9)
    solid("ore_quartz", (0.84, 0.68, 0.96, 1), rough=0.09, ior=1.54, trans=0.70, coat=0.9)

    # Atmospheric FX: Fire, Smoke, Clouds, Lightning & Sky-Bridge Guides
    solid("fire_core", (1.0, 0.90, 0.36, 1), rough=0.3, emit=(1.0, 0.85, 0.25, 1), emit_str=6.5)
    solid("fire_outer", (1.0, 0.24, 0.02, 1), rough=0.4, emit=(1.0, 0.22, 0.02, 1), emit_str=3.0)
    noisy("smoke_plume", (0.14, 0.14, 0.16, 1), (0.34, 0.35, 0.38, 1), scale=8.0, bump_str=0.18, rough_lo=0.88, rough_hi=0.98)
    noisy("cloud_puff", (0.74, 0.80, 0.88, 1), (0.98, 0.98, 1.0, 1), scale=6.5, bump_str=0.14, rough_lo=0.82, rough_hi=0.97)
    noisy("cloud_storm", (0.16, 0.20, 0.27, 1), (0.46, 0.52, 0.62, 1), scale=5.5, bump_str=0.16, rough_lo=0.84, rough_hi=0.98)
    solid("lightning_core", (0.72, 0.92, 1.0, 1), rough=0.1, emit=(0.55, 0.84, 1.0, 1), emit_str=14.0)
    solid("cyan_skyguide", (0.06, 0.72, 0.98, 1), rough=0.18, emit=(0.05, 0.68, 1.0, 1), emit_str=2.6)
    solid("amber_beacon", (1.0, 0.56, 0.08, 1), rough=0.2, emit=(1.0, 0.55, 0.08, 1), emit_str=6.0)
    solid("shadow_floor", (0.85, 0.85, 0.85, 1), rough=0.85)

    # Pure black override material for crisp white Freestyle pass
    m_fs = bpy.data.materials.new("__fs_black__")
    m_fs.use_nodes = True
    nt = m_fs.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    em.inputs["Strength"].default_value = 0.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["__fs_black__"] = m_fs
    return mats
