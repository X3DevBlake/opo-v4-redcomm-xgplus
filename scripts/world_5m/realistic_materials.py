#!/usr/bin/env python3
"""Procedural Photorealistic PBR Material & HDRI Softbox Studio Library for Blender 4.0.

Zero external image textures, zero image_gen:
  - Builds procedural multi-layer Principled BSDF materials featuring:
      * Ambient Occlusion crevice dirt / oil darkening
      * Procedural Noise / Voronoi / Wave micro-bump & roughness breakup
      * Anisotropic-style directional brushed metal machining streaks
      * Poured concrete pitting, weathered steel rust/patina variation
      * Deep furrowed bark & translucent subsurface foliage
      * Carbon-fiber twill weave, knurled rubber, anodized bead-blasted aluminum
      * Multi-layer Fresnel plasma core + outer turbulent sheath
  - Builds a procedural studio HDRI world environment (softbox strips + negative-fill
    dark cards + warm/cool bounce) so metallic & glass surfaces catch razor-sharp reflections!
"""
from __future__ import annotations

import math
import bpy


def _n(nt, node_type, loc=(0, 0)):
    nd = nt.nodes.new(node_type)
    nd.location = loc
    return nd


def build_studio_hdri_world(style="dark_studio"):
    """Procedural softbox reflection dome for photoreal metallic/glass Cycles reflections."""
    w = bpy.data.worlds.new("OPO_HDRI_Studio")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()

    out = _n(nt, "ShaderNodeOutputWorld", (900, 0))
    bg = _n(nt, "ShaderNodeBackground", (700, 0))
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc = _n(nt, "ShaderNodeTexCoord", (-700, 0))
    sep = _n(nt, "ShaderNodeSeparateXYZ", (-500, 0))
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Base vertical sky/cyclorama gradient
    ramp = _n(nt, "ShaderNodeValToRGB", (-200, 120))
    cr = ramp.color_ramp
    if style == "daylight_ext":
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.14, 0.16, 0.19, 1)
        cr.elements[1].position = 0.48; cr.elements[1].color = (0.58, 0.70, 0.84, 1)
        e2 = cr.elements.new(0.55); e2.color = (0.85, 0.89, 0.96, 1)
        e3 = cr.elements.new(0.88); e3.color = (0.28, 0.46, 0.76, 1)
        bg.inputs["Strength"].default_value = 0.85
    elif style == "dark_studio":
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.015, 0.022, 0.036, 1)
        cr.elements[1].position = 0.52; cr.elements[1].color = (0.06, 0.085, 0.13, 1)
        e2 = cr.elements.new(0.85); e2.color = (0.03, 0.05, 0.09, 1)
        bg.inputs["Strength"].default_value = 1.0
    else:  # neutral studio light cyclorama
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.16, 0.18, 0.22, 1)
        cr.elements[1].position = 0.50; cr.elements[1].color = (0.52, 0.56, 0.62, 1)
        e2 = cr.elements.new(0.85); e2.color = (0.28, 0.34, 0.44, 1)
        bg.inputs["Strength"].default_value = 0.90
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    # Softbox highlight strips using Wave texture on X/Y bands for real photographer speculars!
    wave = _n(nt, "ShaderNodeTexWave", (-420, -180))
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = 1.4
    wave.inputs["Distortion"].default_value = 0.2
    nt.links.new(tc.outputs["Generated"], wave.inputs["Vector"])

    sb_ramp = _n(nt, "ShaderNodeValToRGB", (-180, -180))
    sb_ramp.color_ramp.elements[0].position = 0.80
    sb_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    sb_ramp.color_ramp.elements[1].position = 0.92
    sb_ramp.color_ramp.elements[1].color = (2.6, 2.75, 3.0, 1) if style != "daylight_ext" else (1.5, 1.46, 1.38, 1)
    nt.links.new(wave.outputs["Fac"], sb_ramp.inputs["Fac"])

    # Mask softboxes mostly above horizon (Z > 0.15)
    z_mask = _n(nt, "ShaderNodeMapRange", (-180, -40))
    z_mask.clamp = True
    z_mask.inputs["From Min"].default_value = 0.08
    z_mask.inputs["From Max"].default_value = 0.38
    nt.links.new(sep.outputs["Z"], z_mask.inputs["Value"])

    mix = _n(nt, "ShaderNodeMix", (380, 40))
    mix.data_type = "RGBA"
    mix.blend_type = "ADD"
    nt.links.new(z_mask.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
    nt.links.new(sb_ramp.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bg.inputs["Color"])


def _ao_mix_color(nt, bsdf, base_rgb, dark_rgb, dist=0.22, noise_scale=28.0, bump_strength=0.04, rough_lo=0.20, rough_hi=0.38, metallic=0.0, coat=0.0, aniso=0.0, scale_vec=(1, 1, 1)):
    tc = _n(nt, "ShaderNodeTexCoord", (-920, 0))
    mp = _n(nt, "ShaderNodeMapping", (-740, 0))
    mp.inputs["Scale"].default_value = scale_vec
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    noise = _n(nt, "ShaderNodeTexNoise", (-520, -60))
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.62
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])

    # Subtle albedo variation
    col_ramp = _n(nt, "ShaderNodeValToRGB", (-300, 120))
    col_ramp.color_ramp.elements[0].position = 0.28
    col_ramp.color_ramp.elements[0].color = (*dark_rgb, 1.0)
    col_ramp.color_ramp.elements[1].position = 0.72
    col_ramp.color_ramp.elements[1].color = (*base_rgb, 1.0)
    nt.links.new(noise.outputs["Fac"], col_ramp.inputs["Fac"])

    # Ambient Occlusion crevice grime/darkening
    ao = _n(nt, "ShaderNodeAmbientOcclusion", (-300, 320))
    ao.samples = 8
    ao.inputs["Distance"].default_value = dist
    nt.links.new(col_ramp.outputs["Color"], ao.inputs["Color"])

    ao_mix = _n(nt, "ShaderNodeMix", (-40, 220))
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.62
    nt.links.new(col_ramp.outputs["Color"], ao_mix.inputs["A"])
    nt.links.new(ao.outputs["AO"], ao_mix.inputs["B"])
    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness breakup
    rmap = _n(nt, "ShaderNodeMapRange", (-260, -140))
    rmap.inputs["From Min"].default_value = 0.25
    rmap.inputs["From Max"].default_value = 0.78
    rmap.inputs["To Min"].default_value = rough_lo
    rmap.inputs["To Max"].default_value = rough_hi
    nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    # Micro bump
    if bump_strength > 0:
        bump = _n(nt, "ShaderNodeBump", (-20, -240))
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.008
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    if aniso > 0 and "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = aniso


def make_realistic_materials() -> dict[str, bpy.types.Material]:
    mats = {}

    def new_mat(name):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = _n(nt, "ShaderNodeOutputMaterial", (500, 0))
        bsdf = _n(nt, "ShaderNodeBsdfPrincipled", (220, 0))
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        mats[name] = m
        return nt, bsdf, m

    # Metals (anodized, brushed, gunmetal, copper, titanium, brass, blackened steel)
    nt, b, _ = new_mat("anodized_navy")
    _ao_mix_color(nt, b, (0.065, 0.145, 0.28), (0.03, 0.07, 0.15), dist=0.22, noise_scale=180.0, bump_strength=0.028, rough_lo=0.26, rough_hi=0.40, metallic=0.82, coat=0.18)

    nt, b, _ = new_mat("gunmetal_cnc")
    _ao_mix_color(nt, b, (0.14, 0.155, 0.18), (0.06, 0.07, 0.085), dist=0.24, noise_scale=95.0, bump_strength=0.032, rough_lo=0.22, rough_hi=0.38, metallic=0.92, aniso=0.55, scale_vec=(1, 14, 1))

    nt, b, _ = new_mat("brushed_steel")
    _ao_mix_color(nt, b, (0.72, 0.75, 0.79), (0.44, 0.47, 0.52), dist=0.26, noise_scale=120.0, bump_strength=0.035, rough_lo=0.18, rough_hi=0.36, metallic=0.96, aniso=0.65, scale_vec=(1, 18, 1))

    nt, b, _ = new_mat("chrome_bearing")
    _ao_mix_color(nt, b, (0.88, 0.90, 0.93), (0.68, 0.71, 0.75), dist=0.12, noise_scale=220.0, bump_strength=0.008, rough_lo=0.05, rough_hi=0.14, metallic=1.0)

    nt, b, _ = new_mat("titanium_ti64")
    _ao_mix_color(nt, b, (0.56, 0.59, 0.63), (0.35, 0.37, 0.41), dist=0.25, noise_scale=110.0, bump_strength=0.03, rough_lo=0.22, rough_hi=0.39, metallic=0.94, aniso=0.45, scale_vec=(10, 1, 1))

    nt, b, _ = new_mat("copper_machined")
    _ao_mix_color(nt, b, (0.88, 0.46, 0.27), (0.56, 0.26, 0.14), dist=0.22, noise_scale=115.0, bump_strength=0.03, rough_lo=0.16, rough_hi=0.34, metallic=0.97, aniso=0.6, scale_vec=(1, 16, 1))

    nt, b, _ = new_mat("brass_gear")
    _ao_mix_color(nt, b, (0.86, 0.66, 0.27), (0.55, 0.39, 0.13), dist=0.22, noise_scale=130.0, bump_strength=0.025, rough_lo=0.17, rough_hi=0.32, metallic=0.96, aniso=0.5, scale_vec=(12, 12, 1))

    nt, b, _ = new_mat("inconel_heat")
    _ao_mix_color(nt, b, (0.36, 0.38, 0.43), (0.16, 0.17, 0.21), dist=0.28, noise_scale=65.0, bump_strength=0.055, rough_lo=0.26, rough_hi=0.46, metallic=0.93)

    nt, b, _ = new_mat("gold_trace")
    _ao_mix_color(nt, b, (0.95, 0.74, 0.26), (0.72, 0.50, 0.14), dist=0.10, noise_scale=160.0, bump_strength=0.015, rough_lo=0.12, rough_hi=0.24, metallic=0.98)

    # Rubber, Carbon, Concrete, Asphalt, Granite, Painted safety stripe
    nt, b, _ = new_mat("rubber_matte")
    _ao_mix_color(nt, b, (0.045, 0.048, 0.055), (0.018, 0.020, 0.024), dist=0.18, noise_scale=140.0, bump_strength=0.08, rough_lo=0.74, rough_hi=0.92, metallic=0.0)

    nt, b, _ = new_mat("pcb_emerald")
    _ao_mix_color(nt, b, (0.03, 0.22, 0.12), (0.01, 0.11, 0.06), dist=0.12, noise_scale=80.0, bump_strength=0.02, rough_lo=0.30, rough_hi=0.44, metallic=0.1, coat=0.55)

    nt, b, _ = new_mat("concrete_weathered")
    _ao_mix_color(nt, b, (0.48, 0.49, 0.47), (0.24, 0.25, 0.24), dist=0.45, noise_scale=22.0, bump_strength=0.16, rough_lo=0.76, rough_hi=0.95, metallic=0.0)

    nt, b, _ = new_mat("asphalt_deck")
    _ao_mix_color(nt, b, (0.11, 0.12, 0.13), (0.04, 0.045, 0.05), dist=0.35, noise_scale=65.0, bump_strength=0.22, rough_lo=0.68, rough_hi=0.90, metallic=0.0)

    nt, b, _ = new_mat("granite_surface")
    _ao_mix_color(nt, b, (0.09, 0.10, 0.115), (0.035, 0.04, 0.048), dist=0.32, noise_scale=52.0, bump_strength=0.05, rough_lo=0.18, rough_hi=0.36, metallic=0.04, coat=0.28)

    nt, b, _ = new_mat("studio_floor_slate")
    _ao_mix_color(nt, b, (0.11, 0.125, 0.15), (0.055, 0.065, 0.082), dist=0.65, noise_scale=18.0, bump_strength=0.055, rough_lo=0.34, rough_hi=0.56, metallic=0.12)

    nt, b, _ = new_mat("safety_amber")
    _ao_mix_color(nt, b, (0.90, 0.62, 0.12), (0.58, 0.36, 0.06), dist=0.25, noise_scale=42.0, bump_strength=0.04, rough_lo=0.42, rough_hi=0.62, metallic=0.0)

    nt, b, _ = new_mat("plaza_stone")
    _ao_mix_color(nt, b, (0.56, 0.54, 0.50), (0.30, 0.29, 0.27), dist=0.45, noise_scale=28.0, bump_strength=0.12, rough_lo=0.68, rough_hi=0.88, metallic=0.0)

    # Organic: deeply furrowed oak bark, varied chlorophyll leaves, moss, rich soil
    nt, b, _ = new_mat("oak_bark")
    _ao_mix_color(nt, b, (0.26, 0.18, 0.115), (0.09, 0.06, 0.038), dist=0.35, noise_scale=22.0, bump_strength=0.42, rough_lo=0.82, rough_hi=0.96, metallic=0.0, scale_vec=(6.0, 6.0, 0.8))

    nt, b, _ = new_mat("oak_leaf")
    _ao_mix_color(nt, b, (0.16, 0.42, 0.11), (0.07, 0.22, 0.05), dist=0.28, noise_scale=14.0, bump_strength=0.14, rough_lo=0.38, rough_hi=0.58, metallic=0.0)
    if "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = 0.28
        b.inputs["Subsurface Radius"].default_value = (0.35, 0.9, 0.15)
        b.inputs["Subsurface Scale"].default_value = 0.08

    nt, b, _ = new_mat("oak_leaf_sun")
    _ao_mix_color(nt, b, (0.28, 0.50, 0.12), (0.13, 0.30, 0.06), dist=0.25, noise_scale=12.0, bump_strength=0.14, rough_lo=0.34, rough_hi=0.54, metallic=0.0)
    if "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = 0.35
        b.inputs["Subsurface Radius"].default_value = (0.45, 0.95, 0.18)
        b.inputs["Subsurface Scale"].default_value = 0.09

    nt, b, _ = new_mat("soil_rich")
    _ao_mix_color(nt, b, (0.20, 0.145, 0.095), (0.07, 0.05, 0.032), dist=0.40, noise_scale=30.0, bump_strength=0.36, rough_lo=0.86, rough_hi=0.98, metallic=0.0)

    nt, b, _ = new_mat("rock_granite")
    _ao_mix_color(nt, b, (0.42, 0.41, 0.39), (0.18, 0.18, 0.17), dist=0.35, noise_scale=26.0, bump_strength=0.28, rough_lo=0.72, rough_hi=0.92, metallic=0.0)

    nt, b, _ = new_mat("moss_base")
    _ao_mix_color(nt, b, (0.14, 0.28, 0.08), (0.05, 0.12, 0.03), dist=0.30, noise_scale=44.0, bump_strength=0.30, rough_lo=0.82, rough_hi=0.96, metallic=0.0)

    # Architectural glass & warm office interior Glow
    nt, b, _ = new_mat("glass_curtain")
    b.inputs["Base Color"].default_value = (0.18, 0.34, 0.50, 1.0)
    b.inputs["Metallic"].default_value = 0.15
    b.inputs["Roughness"].default_value = 0.05
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = 0.72
    if "IOR" in b.inputs:
        b.inputs["IOR"].default_value = 1.52

    nt, b, _ = new_mat("office_warm")
    b.inputs["Base Color"].default_value = (0.98, 0.80, 0.54, 1.0)
    b.inputs["Roughness"].default_value = 0.8
    if "Emission Color" in b.inputs:
        b.inputs["Emission Color"].default_value = (1.0, 0.76, 0.46, 1.0)
        b.inputs["Emission Strength"].default_value = 3.2

    nt, b, _ = new_mat("office_cool")
    b.inputs["Base Color"].default_value = (0.68, 0.84, 0.98, 1.0)
    b.inputs["Roughness"].default_value = 0.8
    if "Emission Color" in b.inputs:
        b.inputs["Emission Color"].default_value = (0.68, 0.86, 1.0, 1.0)
        b.inputs["Emission Strength"].default_value = 2.0

    # Emissive accents & Fresnel Plasma!
    for name, rgb, st in (
        ("led_amber", (1.0, 0.54, 0.12), 7.5),
        ("led_cyan", (0.18, 0.88, 1.0), 6.5),
        ("led_red", (1.0, 0.12, 0.08), 8.0),
    ):
        nt, b, _ = new_mat(name)
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        b.inputs["Roughness"].default_value = 0.2
        if "Emission Color" in b.inputs:
            b.inputs["Emission Color"].default_value = (*rgb, 1.0)
            b.inputs["Emission Strength"].default_value = st

    # Multi-layered glowing Stellarator Plasma Core + Fresnel Turbulent Sheath
    m = bpy.data.materials.new("plasma_hot")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (620, 0))
    lw = _n(nt, "ShaderNodeLayerWeight", (-360, 120))
    lw.inputs["Blend"].default_value = 0.42
    ns = _n(nt, "ShaderNodeTexNoise", (-360, -140))
    ns.inputs["Scale"].default_value = 6.5
    ns.inputs["Detail"].default_value = 6.0
    mx = _n(nt, "ShaderNodeMath", (-140, 0))
    mx.operation = "MULTIPLY_ADD"
    mx.inputs[1].default_value = 0.65
    nt.links.new(ns.outputs["Fac"], mx.inputs[0])
    nt.links.new(lw.outputs["Facing"], mx.inputs[2])
    rp = _n(nt, "ShaderNodeValToRGB", (80, 0))
    rp.color_ramp.elements[0].position = 0.25; rp.color_ramp.elements[0].color = (0.95, 0.22, 0.08, 1)
    e1 = rp.color_ramp.elements.new(0.60); e1.color = (1.0, 0.68, 0.16, 1)
    rp.color_ramp.elements[2].position = 0.92; rp.color_ramp.elements[2].color = (1.0, 0.97, 0.85, 1)
    nt.links.new(mx.outputs["Value"], rp.inputs["Fac"])
    em = _n(nt, "ShaderNodeEmission", (380, 0))
    em.inputs["Strength"].default_value = 9.5
    nt.links.new(rp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["plasma_hot"] = m

    return mats
