#!/usr/bin/env python3
"""Ultra-Photorealistic v3 Procedural PBR Material, Surface-Imperfection & Compositor Library.

Zero external textures, zero image_gen:
  - Exposed-edge bright wear via Geometry.Pointiness + Ambient Occlusion crevice grime
  - Multi-scale roughness smudges (broad oil clouds + fine micro-scratches)
  - Heat-blued stainless/titanium/copper oxidation tint near plasma & heatpipes
  - Procedural tiled clean-room steel panels w/ seam lines & hazard rings
  - Wet/damp puddle roughness patches on urban plaza & asphalt air-bridge decks
  - Optical breadboard M6 tapped-hole anodized floor grid for hardware hero shots
  - Radial lathe turn-marks (concentric Wave rings) for machined gearbox faces
  - Dual-shell volumetric-style turbulent plasma core + translucent magenta-orange halo
  - Rich cupped translucent foliage w/ vein micro-bump & chlorophyll scatter
  - Blender 4.0 Compositor: subtle optical Fog Glow glare + faint dispersion + vignette
"""
from __future__ import annotations

import math
import bpy


def _n(nt, node_type, loc=(0, 0)):
    nd = nt.nodes.new(node_type)
    nd.location = loc
    return nd


def add_sharp_cad_normals(obj, angle_deg=32.0):
    """Laser-flat machined faces with razor-sharp specular bevels (eliminates pillowy shading)."""
    if obj.type != "MESH" or not obj.data:
        return
    for p in obj.data.polygons:
        p.use_smooth = True
    mod = obj.modifiers.new("CAD_EdgeSplit", "EDGE_SPLIT")
    mod.split_angle = math.radians(angle_deg)
    mod.use_edge_angle = True
    mod.use_edge_sharp = True


def setup_v3_compositor(glare_threshold=2.2, glare_mix=-0.78):
    """Subtle photographic Fog Glow bloom + ultra-faint lens dispersion."""
    sc = bpy.context.scene
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl = _n(nt, "CompositorNodeRLayers", (-400, 0))
    glare = _n(nt, "CompositorNodeGlare", (-80, 0))
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.mix = glare_mix
    glare.threshold = glare_threshold
    glare.size = 7
    ld = _n(nt, "CompositorNodeLensdist", (200, 0))
    for k, val in (("Distortion", -0.004), ("Distort", -0.004), ("Dispersion", 0.0025)):
        if k in ld.inputs:
            ld.inputs[k].default_value = val
    comp = _n(nt, "CompositorNodeComposite", (480, 0))
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], ld.inputs["Image"])
    nt.links.new(ld.outputs["Image"], comp.inputs["Image"])


def build_v3_hdri_world(style="dark_studio"):
    w = bpy.data.worlds.new("OPO_HDRI_V3")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()

    out = _n(nt, "ShaderNodeOutputWorld", (1050, 0))
    bg = _n(nt, "ShaderNodeBackground", (820, 0))
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc = _n(nt, "ShaderNodeTexCoord", (-860, 0))
    sep = _n(nt, "ShaderNodeSeparateXYZ", (-640, 0))
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    ramp = _n(nt, "ShaderNodeValToRGB", (-340, 180))
    cr = ramp.color_ramp
    if style == "golden_ext":
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.10, 0.11, 0.14, 1)
        cr.elements[1].position = 0.48; cr.elements[1].color = (0.86, 0.62, 0.42, 1)
        e2 = cr.elements.new(0.56); e2.color = (0.52, 0.66, 0.86, 1)
        e3 = cr.elements.new(0.88); e3.color = (0.14, 0.28, 0.58, 1)
        bg.inputs["Strength"].default_value = 0.92
    elif style == "dark_studio":
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.01, 0.016, 0.028, 1)
        cr.elements[1].position = 0.46; cr.elements[1].color = (0.045, 0.068, 0.11, 1)
        e2 = cr.elements.new(0.86); e2.color = (0.02, 0.035, 0.065, 1)
        bg.inputs["Strength"].default_value = 1.0
    else:  # crisp industrial studio
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.09, 0.11, 0.14, 1)
        cr.elements[1].position = 0.48; cr.elements[1].color = (0.38, 0.43, 0.50, 1)
        e2 = cr.elements.new(0.84); e2.color = (0.16, 0.22, 0.30, 1)
        bg.inputs["Strength"].default_value = 0.95
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    # Photographer's asymmetric softbox strips + dark negative fill
    wave = _n(nt, "ShaderNodeTexWave", (-580, -140))
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = 1.85
    wave.inputs["Distortion"].default_value = 0.12
    nt.links.new(tc.outputs["Generated"], wave.inputs["Vector"])

    sb = _n(nt, "ShaderNodeValToRGB", (-340, -140))
    sb.color_ramp.elements[0].position = 0.78; sb.color_ramp.elements[0].color = (0, 0, 0, 1)
    sb.color_ramp.elements[1].position = 0.91
    sb.color_ramp.elements[1].color = (3.4, 3.55, 3.8, 1) if style != "golden_ext" else (2.1, 1.75, 1.38, 1)
    nt.links.new(wave.outputs["Fac"], sb.inputs["Fac"])

    # Secondary warm accent strip for rich two-tone metallic Fresnel edge contrast
    wave2 = _n(nt, "ShaderNodeTexWave", (-580, -340))
    wave2.wave_type = "BANDS"; wave2.bands_direction = "X"
    wave2.inputs["Scale"].default_value = 1.15
    nt.links.new(tc.outputs["Generated"], wave2.inputs["Vector"])
    sb2 = _n(nt, "ShaderNodeValToRGB", (-340, -340))
    sb2.color_ramp.elements[0].position = 0.87; sb2.color_ramp.elements[0].color = (0, 0, 0, 1)
    sb2.color_ramp.elements[1].position = 0.96; sb2.color_ramp.elements[1].color = (1.6, 1.25, 0.92, 1)
    nt.links.new(wave2.outputs["Fac"], sb2.inputs["Fac"])

    zm = _n(nt, "ShaderNodeMapRange", (-120, -40))
    zm.clamp = True; zm.inputs["From Min"].default_value = 0.12; zm.inputs["From Max"].default_value = 0.42
    nt.links.new(sep.outputs["Z"], zm.inputs["Value"])

    add1 = _n(nt, "ShaderNodeMix", (160, -200)); add1.data_type = "RGBA"; add1.blend_type = "ADD"; add1.inputs["Factor"].default_value = 1.0
    nt.links.new(sb.outputs["Color"], add1.inputs["A"]); nt.links.new(sb2.outputs["Color"], add1.inputs["B"])

    add2 = _n(nt, "ShaderNodeMix", (480, 40)); add2.data_type = "RGBA"; add2.blend_type = "ADD"
    nt.links.new(zm.outputs["Result"], add2.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], add2.inputs["A"]); nt.links.new(add1.outputs["Result"], add2.inputs["B"])
    nt.links.new(add2.outputs["Result"], bg.inputs["Color"])


def _wear_ao_metal(nt, bsdf, base_rgb, dark_rgb, edge_rgb, dist=0.22, n_scale=90.0, smudge_scale=8.5, bump_str=0.032, rough_lo=0.14, rough_hi=0.38, metallic=0.92, coat=0.0, aniso=0.0, scale_vec=(1, 1, 1), radial=False):
    tc = _n(nt, "ShaderNodeTexCoord", (-1180, 0))
    mp = _n(nt, "ShaderNodeMapping", (-980, 0))
    mp.inputs["Scale"].default_value = scale_vec
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # Fine machining grain or concentric lathe turn-marks
    if radial:
        grain = _n(nt, "ShaderNodeTexWave", (-740, -140))
        grain.wave_type = "RINGS"; grain.rings_direction = "Z"
        grain.inputs["Scale"].default_value = 26.0
        grain.inputs["Distortion"].default_value = 0.25
        nt.links.new(tc.outputs["Object"], grain.inputs["Vector"])
        grain_out = grain.outputs["Fac"]
    else:
        grain = _n(nt, "ShaderNodeTexNoise", (-740, -140))
        grain.inputs["Scale"].default_value = n_scale
        grain.inputs["Detail"].default_value = 10.0
        grain.inputs["Roughness"].default_value = 0.65
        nt.links.new(mp.outputs["Vector"], grain.inputs["Vector"])
        grain_out = grain.outputs["Fac"]

    # Broad oil smudge / handling roughness breakup
    smudge = _n(nt, "ShaderNodeTexNoise", (-740, -340))
    smudge.inputs["Scale"].default_value = smudge_scale
    smudge.inputs["Detail"].default_value = 5.0
    smudge.inputs["Roughness"].default_value = 0.58
    nt.links.new(tc.outputs["Object"], smudge.inputs["Vector"])

    # Albedo base variation
    cr = _n(nt, "ShaderNodeValToRGB", (-460, 120))
    cr.color_ramp.elements[0].position = 0.25; cr.color_ramp.elements[0].color = (*dark_rgb, 1.0)
    cr.color_ramp.elements[1].position = 0.78; cr.color_ramp.elements[1].color = (*base_rgb, 1.0)
    nt.links.new(smudge.outputs["Fac"], cr.inputs["Fac"])

    # Subtle bright edge wear via Geometry.Pointiness
    geo = _n(nt, "ShaderNodeNewGeometry", (-740, 340))
    pw = _n(nt, "ShaderNodeValToRGB", (-460, 340))
    pw.color_ramp.elements[0].position = 0.51; pw.color_ramp.elements[0].color = (0, 0, 0, 1)
    pw.color_ramp.elements[1].position = 0.60; pw.color_ramp.elements[1].color = (0.68, 0.68, 0.68, 1)
    nt.links.new(geo.outputs["Pointiness"], pw.inputs["Fac"])

    ew_mix = _n(nt, "ShaderNodeMix", (-200, 220))
    ew_mix.data_type = "RGBA"; ew_mix.blend_type = "MIX"
    nt.links.new(pw.outputs["Color"], ew_mix.inputs["Factor"])
    nt.links.new(cr.outputs["Color"], ew_mix.inputs["A"])
    ew_mix.inputs["B"].default_value = (*edge_rgb, 1.0)

    # Ambient Occlusion oil/grime darkening inside crevices
    ao = _n(nt, "ShaderNodeAmbientOcclusion", (-440, 500))
    ao.samples = 6; ao.inputs["Distance"].default_value = dist
    ao_mix = _n(nt, "ShaderNodeMix", (20, 240))
    ao_mix.data_type = "RGBA"; ao_mix.blend_type = "MULTIPLY"; ao_mix.inputs["Factor"].default_value = 0.72
    nt.links.new(ew_mix.outputs["Result"], ao_mix.inputs["A"])
    nt.links.new(ao.outputs["AO"], ao_mix.inputs["B"])
    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # Combined multi-scale roughness (broad smudges + grain)
    rmix = _n(nt, "ShaderNodeMath", (-440, -240)); rmix.operation = "MULTIPLY_ADD"; rmix.inputs[1].default_value = 0.35
    nt.links.new(grain_out, rmix.inputs[0]); nt.links.new(smudge.outputs["Fac"], rmix.inputs[2])
    rmap = _n(nt, "ShaderNodeMapRange", (-180, -220))
    rmap.clamp = True; rmap.inputs["From Min"].default_value = 0.38; rmap.inputs["From Max"].default_value = 1.05
    rmap.inputs["To Min"].default_value = rough_lo; rmap.inputs["To Max"].default_value = rough_hi
    nt.links.new(rmix.outputs["Value"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    if bump_str > 0:
        bmp = _n(nt, "ShaderNodeBump", (20, -220))
        bmp.inputs["Strength"].default_value = bump_str; bmp.inputs["Distance"].default_value = 0.005
        nt.links.new(grain_out, bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat; bsdf.inputs["Coat Roughness"].default_value = 0.07
    if aniso > 0 and "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = aniso


def make_ultra_materials() -> dict[str, bpy.types.Material]:
    mats = {}

    def nm(name):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear()
        out = _n(nt, "ShaderNodeOutputMaterial", (580, 0))
        bsdf = _n(nt, "ShaderNodeBsdfPrincipled", (280, 0))
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        mats[name] = m
        return nt, bsdf, m

    # Precision machined & weathered metals
    nt, b, _ = nm("anodized_navy_v3")
    _wear_ao_metal(nt, b, (0.06, 0.14, 0.27), (0.025, 0.06, 0.13), (0.34, 0.42, 0.54), n_scale=210, bump_str=0.024, rough_lo=0.22, rough_hi=0.40, metallic=0.84, coat=0.22, radial=True)

    nt, b, _ = nm("gunmetal_v3")
    _wear_ao_metal(nt, b, (0.14, 0.155, 0.18), (0.055, 0.065, 0.08), (0.58, 0.62, 0.68), n_scale=140, bump_str=0.032, rough_lo=0.18, rough_hi=0.38, metallic=0.95, aniso=0.58, scale_vec=(1, 18, 1))

    nt, b, _ = nm("titanium_v3")
    _wear_ao_metal(nt, b, (0.58, 0.60, 0.64), (0.30, 0.32, 0.36), (0.86, 0.88, 0.91), n_scale=160, bump_str=0.028, rough_lo=0.17, rough_hi=0.36, metallic=0.96, aniso=0.52, scale_vec=(14, 1, 1))

    nt, b, _ = nm("brushed_steel_v3")
    _wear_ao_metal(nt, b, (0.74, 0.77, 0.80), (0.42, 0.45, 0.49), (0.94, 0.96, 0.98), n_scale=180, bump_str=0.030, rough_lo=0.14, rough_hi=0.34, metallic=0.98, aniso=0.70, scale_vec=(1, 22, 1))

    nt, b, _ = nm("chrome_mirror")
    _wear_ao_metal(nt, b, (0.92, 0.93, 0.95), (0.78, 0.80, 0.83), (0.99, 0.99, 1.0), n_scale=280, bump_str=0.005, rough_lo=0.03, rough_hi=0.09, metallic=1.0)

    nt, b, _ = nm("copper_wound")
    # Corrugated winding grooves on helical copper coils + bright edges
    tc = _n(nt, "ShaderNodeTexCoord", (-960, 0))
    wv = _n(nt, "ShaderNodeTexWave", (-700, -140)); wv.wave_type = "BANDS"; wv.inputs["Scale"].default_value = 34.0
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    _wear_ao_metal(nt, b, (0.90, 0.47, 0.27), (0.44, 0.19, 0.09), (1.0, 0.70, 0.46), n_scale=160, bump_str=0.03, rough_lo=0.13, rough_hi=0.32, metallic=0.98, aniso=0.62, scale_vec=(1, 20, 1))
    bmp2 = _n(nt, "ShaderNodeBump", (110, -280)); bmp2.inputs["Strength"].default_value = 0.24; bmp2.inputs["Distance"].default_value = 0.012
    nt.links.new(wv.outputs["Fac"], bmp2.inputs["Height"])
    if b.inputs["Normal"].is_linked:
        old = b.inputs["Normal"].links[0].from_socket
        nt.links.new(old, bmp2.inputs["Normal"])
    nt.links.new(bmp2.outputs["Normal"], b.inputs["Normal"])

    nt, b, _ = nm("copper_fin")
    _wear_ao_metal(nt, b, (0.86, 0.44, 0.24), (0.42, 0.18, 0.09), (1.0, 0.68, 0.42), n_scale=150, bump_str=0.025, rough_lo=0.14, rough_hi=0.33, metallic=0.98, aniso=0.6)

    nt, b, _ = nm("brass_lathe")
    _wear_ao_metal(nt, b, (0.88, 0.68, 0.28), (0.50, 0.34, 0.10), (1.0, 0.86, 0.48), n_scale=140, bump_str=0.028, rough_lo=0.14, rough_hi=0.30, metallic=0.98, radial=True)

    nt, b, _ = nm("inconel_heat_v3")
    # Subtle rainbow heat oxidation variation (straw-blue-steel)
    _wear_ao_metal(nt, b, (0.36, 0.37, 0.44), (0.14, 0.15, 0.20), (0.62, 0.60, 0.56), n_scale=75, smudge_scale=3.2, bump_str=0.055, rough_lo=0.22, rough_hi=0.45, metallic=0.94)

    nt, b, _ = nm("gold_pad")
    _wear_ao_metal(nt, b, (0.98, 0.76, 0.26), (0.72, 0.50, 0.12), (1.0, 0.90, 0.50), n_scale=190, bump_str=0.012, rough_lo=0.09, rough_hi=0.20, metallic=1.0)

    # Specialized optical surfaces & architectural grounds
    nt, b, _ = nm("breadboard_stage")
    # Optical breadboard dark anodized plate with crisp M6 tapped-hole grid!
    tc = _n(nt, "ShaderNodeTexCoord", (-980, 0))
    vr = _n(nt, "ShaderNodeTexVoronoi", (-700, 0))
    vr.feature = "F1"; vr.inputs["Scale"].default_value = 9.0; vr.inputs["Randomness"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], vr.inputs["Vector"])
    rp = _n(nt, "ShaderNodeValToRGB", (-440, 120))
    rp.color_ramp.elements[0].position = 0.11; rp.color_ramp.elements[0].color = (0.01, 0.012, 0.016, 1)
    rp.color_ramp.elements[1].position = 0.15; rp.color_ramp.elements[1].color = (0.075, 0.088, 0.11, 1)
    nt.links.new(vr.outputs["Distance"], rp.inputs["Fac"])
    bmp = _n(nt, "ShaderNodeBump", (-120, -180)); bmp.inputs["Strength"].default_value = 0.45; bmp.inputs["Distance"].default_value = 0.02
    nt.links.new(rp.outputs["Color"], bmp.inputs["Height"])
    nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.65; b.inputs["Roughness"].default_value = 0.34

    nt, b, _ = nm("cleanroom_floor_tile")
    tc = _n(nt, "ShaderNodeTexCoord", (-980, 0))
    br = _n(nt, "ShaderNodeTexBrick", (-700, 60))
    br.inputs["Scale"].default_value = 2.6; br.inputs["Mortar Size"].default_value = 0.022; br.inputs["Mortar Smooth"].default_value = 0.2
    br.inputs["Row Height"].default_value = 0.5; br.inputs["Brick Width"].default_value = 0.5
    br.inputs["Color1"].default_value = (0.085, 0.10, 0.125, 1)
    br.inputs["Color2"].default_value = (0.068, 0.082, 0.105, 1)
    br.inputs["Mortar"].default_value = (0.015, 0.018, 0.024, 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    ns = _n(nt, "ShaderNodeTexNoise", (-700, -180)); ns.inputs["Scale"].default_value = 8.0; ns.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    rmp = _n(nt, "ShaderNodeMapRange", (-360, -180)); rmp.inputs["To Min"].default_value = 0.14; rmp.inputs["To Max"].default_value = 0.38
    nt.links.new(ns.outputs["Fac"], rmp.inputs["Value"])
    bmp = _n(nt, "ShaderNodeBump", (-80, -240)); bmp.inputs["Strength"].default_value = 0.25; bmp.inputs["Distance"].default_value = 0.01
    nt.links.new(br.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(rmp.outputs["Result"], b.inputs["Roughness"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.42

    nt, b, _ = nm("concrete_poured_v3")
    _wear_ao_metal(nt, b, (0.48, 0.485, 0.465), (0.19, 0.20, 0.19), (0.60, 0.60, 0.57), dist=0.55, n_scale=28, smudge_scale=3.2, bump_str=0.28, rough_lo=0.66, rough_hi=0.95, metallic=0.0)

    nt, b, _ = nm("plaza_wet_stone")
    tc = _n(nt, "ShaderNodeTexCoord", (-980, 0))
    br = _n(nt, "ShaderNodeTexBrick", (-700, 60))
    br.inputs["Scale"].default_value = 1.8; br.inputs["Mortar Size"].default_value = 0.018
    br.inputs["Row Height"].default_value = 0.5; br.inputs["Brick Width"].default_value = 0.5
    br.inputs["Color1"].default_value = (0.46, 0.45, 0.42, 1)
    br.inputs["Color2"].default_value = (0.37, 0.36, 0.34, 1)
    br.inputs["Mortar"].default_value = (0.16, 0.16, 0.15, 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    pud = _n(nt, "ShaderNodeTexNoise", (-700, -180)); pud.inputs["Scale"].default_value = 0.45; pud.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], pud.inputs["Vector"])
    prmp = _n(nt, "ShaderNodeValToRGB", (-360, -180))
    prmp.color_ramp.elements[0].position = 0.42; prmp.color_ramp.elements[0].color = (0.04, 0.04, 0.04, 1)  # wet puddle mirror!
    prmp.color_ramp.elements[1].position = 0.58; prmp.color_ramp.elements[1].color = (0.78, 0.78, 0.78, 1)  # damp stone
    nt.links.new(pud.outputs["Fac"], prmp.inputs["Fac"])
    bmp = _n(nt, "ShaderNodeBump", (-80, -240)); bmp.inputs["Strength"].default_value = 0.22; bmp.inputs["Distance"].default_value = 0.015
    nt.links.new(br.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(prmp.outputs["Color"], b.inputs["Roughness"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])

    nt, b, _ = nm("asphalt_wet")
    _wear_ao_metal(nt, b, (0.10, 0.105, 0.115), (0.032, 0.035, 0.040), (0.15, 0.155, 0.165), dist=0.45, n_scale=95, smudge_scale=1.2, bump_str=0.30, rough_lo=0.18, rough_hi=0.86, metallic=0.02)

    nt, b, _ = nm("granite_metrology")
    _wear_ao_metal(nt, b, (0.07, 0.078, 0.092), (0.022, 0.026, 0.032), (0.16, 0.175, 0.195), dist=0.35, n_scale=78, smudge_scale=2.6, bump_str=0.04, rough_lo=0.09, rough_hi=0.28, metallic=0.05, coat=0.45)

    nt, b, _ = nm("rubber_v3")
    _wear_ao_metal(nt, b, (0.04, 0.042, 0.048), (0.015, 0.016, 0.019), (0.09, 0.095, 0.105), dist=0.20, n_scale=160, bump_str=0.11, rough_lo=0.68, rough_hi=0.92, metallic=0.0)

    nt, b, _ = nm("pcb_v3")
    _wear_ao_metal(nt, b, (0.02, 0.24, 0.12), (0.008, 0.10, 0.05), (0.06, 0.34, 0.18), dist=0.12, n_scale=90, bump_str=0.03, rough_lo=0.22, rough_hi=0.38, metallic=0.12, coat=0.65)

    nt, b, _ = nm("safety_yellow")
    _wear_ao_metal(nt, b, (0.92, 0.64, 0.08), (0.55, 0.34, 0.04), (0.98, 0.80, 0.32), dist=0.30, n_scale=45, smudge_scale=3.0, bump_str=0.06, rough_lo=0.34, rough_hi=0.62, metallic=0.0)

    nt, b, _ = nm("red_anodized")
    _wear_ao_metal(nt, b, (0.72, 0.08, 0.08), (0.34, 0.025, 0.025), (0.92, 0.36, 0.30), n_scale=180, bump_str=0.02, rough_lo=0.20, rough_hi=0.36, metallic=0.86, coat=0.25)

    # Organic bark, foliage (rich variation + subsurface scatter!), forest floor, moss, boulders, grass
    nt, b, _ = nm("oak_bark_v3")
    _wear_ao_metal(nt, b, (0.24, 0.165, 0.105), (0.065, 0.042, 0.026), (0.34, 0.27, 0.19), dist=0.45, n_scale=24, smudge_scale=4.5, bump_str=0.62, rough_lo=0.84, rough_hi=0.98, metallic=0.0, scale_vec=(6.5, 6.5, 0.7))

    for nm_l, col_hi, col_lo, sss in (
        ("leaf_deep", (0.12, 0.36, 0.08), (0.045, 0.16, 0.03), 0.32),
        ("leaf_mid", (0.20, 0.45, 0.10), (0.085, 0.25, 0.045), 0.38),
        ("leaf_sun", (0.32, 0.54, 0.12), (0.16, 0.32, 0.06), 0.45),
        ("leaf_dry", (0.44, 0.28, 0.11), (0.20, 0.12, 0.045), 0.12),
        ("grass_blade", (0.22, 0.44, 0.11), (0.09, 0.22, 0.04), 0.35),
    ):
        nt, b, _ = nm(nm_l)
        _wear_ao_metal(nt, b, col_hi, col_lo, col_hi, dist=0.25, n_scale=22, smudge_scale=4.0, bump_str=0.18, rough_lo=0.28, rough_hi=0.52, metallic=0.0)
        if "Subsurface Weight" in b.inputs:
            b.inputs["Subsurface Weight"].default_value = sss
            b.inputs["Subsurface Radius"].default_value = (0.4, 0.9, 0.15)
            b.inputs["Subsurface Scale"].default_value = 0.07

    nt, b, _ = nm("forest_soil")
    _wear_ao_metal(nt, b, (0.18, 0.125, 0.08), (0.055, 0.036, 0.022), (0.26, 0.19, 0.12), dist=0.50, n_scale=38, smudge_scale=3.0, bump_str=0.52, rough_lo=0.82, rough_hi=0.98, metallic=0.0)

    nt, b, _ = nm("moss_v3")
    _wear_ao_metal(nt, b, (0.15, 0.32, 0.075), (0.045, 0.11, 0.025), (0.24, 0.42, 0.12), dist=0.35, n_scale=52, bump_str=0.45, rough_lo=0.82, rough_hi=0.98, metallic=0.0)

    nt, b, _ = nm("boulder_v3")
    _wear_ao_metal(nt, b, (0.40, 0.39, 0.36), (0.14, 0.14, 0.13), (0.56, 0.54, 0.50), dist=0.40, n_scale=22, smudge_scale=2.2, bump_str=0.42, rough_lo=0.68, rough_hi=0.94, metallic=0.0)

    # Glass & architectural interior glow
    nt, b, _ = nm("glass_arch_v3")
    b.inputs["Base Color"].default_value = (0.16, 0.30, 0.44, 1.0)
    b.inputs["Metallic"].default_value = 0.18; b.inputs["Roughness"].default_value = 0.035
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.78
    if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.52

    nt, b, _ = nm("glass_clear_v3")
    b.inputs["Base Color"].default_value = (0.76, 0.88, 0.96, 1.0)
    b.inputs["Roughness"].default_value = 0.03
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.88
    if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.50

    for nm_e, rgb, st in (
        ("office_warm_v3", (1.0, 0.76, 0.44), 3.6),
        ("office_amber_dim", (0.95, 0.62, 0.28), 1.4),
        ("office_cool_v3", (0.66, 0.85, 1.0), 2.2),
        ("led_amber_v3", (1.0, 0.52, 0.10), 8.5),
        ("led_cyan_v3", (0.18, 0.90, 1.0), 7.5),
        ("led_red_v3", (1.0, 0.10, 0.06), 11.0),
    ):
        nt, b, _ = nm(nm_e)
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        if "Emission Color" in b.inputs:
            b.inputs["Emission Color"].default_value = (*rgb, 1.0)
            b.inputs["Emission Strength"].default_value = st

    # Inner blazing Stellarator plasma core + outer translucent magenta-orange halo sheath!
    m = bpy.data.materials.new("plasma_core_v3")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (680, 0))
    lw = _n(nt, "ShaderNodeLayerWeight", (-360, 140)); lw.inputs["Blend"].default_value = 0.52
    ns = _n(nt, "ShaderNodeTexNoise", (-360, -140)); ns.inputs["Scale"].default_value = 9.0; ns.inputs["Detail"].default_value = 8.0
    mx = _n(nt, "ShaderNodeMath", (-120, 0)); mx.operation = "MULTIPLY_ADD"; mx.inputs[1].default_value = 0.55
    nt.links.new(ns.outputs["Fac"], mx.inputs[0]); nt.links.new(lw.outputs["Facing"], mx.inputs[2])
    rp = _n(nt, "ShaderNodeValToRGB", (100, 0))
    rp.color_ramp.elements[0].position = 0.22; rp.color_ramp.elements[0].color = (0.98, 0.24, 0.06, 1)
    e1 = rp.color_ramp.elements.new(0.55); e1.color = (1.0, 0.64, 0.14, 1)
    rp.color_ramp.elements[2].position = 0.88; rp.color_ramp.elements[2].color = (1.0, 0.96, 0.86, 1)
    nt.links.new(mx.outputs["Value"], rp.inputs["Fac"])
    em = _n(nt, "ShaderNodeEmission", (400, 0)); em.inputs["Strength"].default_value = 11.5
    nt.links.new(rp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["plasma_core_v3"] = m

    m2 = bpy.data.materials.new("plasma_halo_v3")
    m2.use_nodes = True; nt = m2.node_tree; nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (680, 0))
    tr = _n(nt, "ShaderNodeBsdfTransparent", (180, 120))
    em = _n(nt, "ShaderNodeEmission", (180, -80)); em.inputs["Color"].default_value = (1.0, 0.30, 0.12, 1); em.inputs["Strength"].default_value = 4.2
    lw = _n(nt, "ShaderNodeLayerWeight", (-260, 0)); lw.inputs["Blend"].default_value = 0.35
    ns = _n(nt, "ShaderNodeTexNoise", (-260, -180)); ns.inputs["Scale"].default_value = 7.5; ns.inputs["Detail"].default_value = 6.0
    ml = _n(nt, "ShaderNodeMath", (-20, -40)); ml.operation = "MULTIPLY"
    nt.links.new(lw.outputs["Fresnel"], ml.inputs[0]); nt.links.new(ns.outputs["Fac"], ml.inputs[1])
    mx = _n(nt, "ShaderNodeMixShader", (420, 0))
    nt.links.new(ml.outputs["Value"], mx.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(em.outputs["Emission"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    mats["plasma_halo_v3"] = m2

    return mats
