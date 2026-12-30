#!/usr/bin/env python3
"""Hyper-Photorealistic v4 Procedural PBR Material, Nishita Sky & Compositor Library.

Zero image_gen, zero external downloaded textures:
  - ShaderNodeBevel (samples=2) microscopic specular bevel catch-lights on CAD edges
  - Physical Blender Nishita Sky (atmospheric Rayleigh/Mie scattering) for exteriors
  - Real Mist-pass aerial perspective on exteriors (zero CPU noise overhead)
  - Heat-blued Inconel rainbow oxidation (silver -> straw -> bronze -> cobalt blue)
  - Subtle upward-normal micro-dust settling on horizontal ledges (metals, concrete, stone)
  - Wavy architectural double-glazed curtain-wall glass (kills flat CG reflection look)
  - Packed pure-Python PIL vector/metrology textures (gauge dial, serial plates, brass
    metric ruler, PCB silkscreen, hazard chevron tape, safety placard)
  - Pinnate vein normal bump + 4 chlorophyll SSS shaders for lobed white oak leaves
  - Blender 4.0 Compositor: Mist haze + Fog Glow glare + faint dispersion + subtle
    film vignette + cool-shadow / warm-highlight lift-gamma-gain color balance
"""
from __future__ import annotations

import math
from pathlib import Path

import bpy


def _n(nt, node_type, loc=(0, 0)):
    nd = nt.nodes.new(node_type)
    nd.location = loc
    return nd


def add_sharp_cad_normals(obj, angle_deg=32.0):
    if obj.type != "MESH" or not obj.data:
        return
    for p in obj.data.polygons:
        p.use_smooth = True
    mod = obj.modifiers.new("CAD_EdgeSplit", "EDGE_SPLIT")
    mod.split_angle = math.radians(angle_deg)
    mod.use_edge_angle = True
    mod.use_edge_sharp = True


def setup_v4_compositor(glare_threshold=1.9, glare_mix=-0.74, use_mist=False, mist_color=(0.76, 0.78, 0.84, 1.0)):
    sc = bpy.context.scene
    sc.use_nodes = True
    sc.view_layers[0].use_pass_mist = use_mist
    if use_mist and sc.world:
        sc.world.mist_settings.start = 10.0
        sc.world.mist_settings.depth = 95.0
        sc.world.mist_settings.falloff = "QUADRATIC"

    nt = sc.node_tree
    nt.nodes.clear()
    rl = _n(nt, "CompositorNodeRLayers", (-680, 0))
    cur = rl.outputs["Image"]

    if use_mist and "Mist" in rl.outputs:
        m_mul = _n(nt, "CompositorNodeMath", (-420, -240))
        m_mul.operation = "MULTIPLY"
        m_mul.inputs[1].default_value = 0.42
        nt.links.new(rl.outputs["Mist"], m_mul.inputs[0])

        m_mix = _n(nt, "CompositorNodeMixRGB", (-240, 0))
        m_mix.blend_type = "MIX"
        m_mix.inputs[2].default_value = mist_color
        nt.links.new(m_mul.outputs["Value"], m_mix.inputs["Fac"])
        nt.links.new(cur, m_mix.inputs[1])
        cur = m_mix.outputs["Image"]

    glare = _n(nt, "CompositorNodeGlare", (-40, 0))
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.mix = glare_mix
    glare.threshold = glare_threshold
    glare.size = 7
    nt.links.new(cur, glare.inputs["Image"])

    cb = _n(nt, "CompositorNodeColorBalance", (180, 0))
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.985, 0.992, 1.012)   # whisper-cool optical shadows
    cb.gamma = (1.00, 1.00, 0.995)
    cb.gain = (1.028, 1.008, 0.978)   # warm golden film highlights
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])

    ld = _n(nt, "CompositorNodeLensdist", (400, 0))
    for k, val in (("Distortion", -0.0035), ("Distort", -0.0035), ("Dispersion", 0.0022)):
        if k in ld.inputs:
            ld.inputs[k].default_value = val
    nt.links.new(cb.outputs["Image"], ld.inputs["Image"])

    # Gentle photographic vignette (edges ~14% darker)
    em = _n(nt, "CompositorNodeEllipseMask", (180, -300))
    em.width = 0.92; em.height = 0.92
    bl = _n(nt, "CompositorNodeBlur", (360, -300))
    bl.size_x = 180; bl.size_y = 180
    nt.links.new(em.outputs["Mask"], bl.inputs["Image"])
    vm = _n(nt, "CompositorNodeMapRange", (540, -300))
    vm.inputs["From Min"].default_value = 0.0; vm.inputs["From Max"].default_value = 1.0
    vm.inputs["To Min"].default_value = 0.84; vm.inputs["To Max"].default_value = 1.0
    nt.links.new(bl.outputs["Image"], vm.inputs["Value"])

    vig = _n(nt, "CompositorNodeMixRGB", (680, 0))
    vig.blend_type = "MULTIPLY"
    vig.inputs["Fac"].default_value = 1.0
    nt.links.new(ld.outputs["Image"], vig.inputs[1])
    nt.links.new(vm.outputs["Value"], vig.inputs[2])

    comp = _n(nt, "CompositorNodeComposite", (920, 0))
    nt.links.new(vig.outputs["Image"], comp.inputs["Image"])


def build_v4_hdri_world(style="dark_studio"):
    w = bpy.data.worlds.new("OPO_HDRI_V4")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()

    out = _n(nt, "ShaderNodeOutputWorld", (1050, 0))
    bg = _n(nt, "ShaderNodeBackground", (820, 0))
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    if style == "golden_ext":
        # Real physical Blender Nishita Sky! (Rayleigh + Mie + ozone + crisp solar disk)
        sky = _n(nt, "ShaderNodeTexSky", (260, 0))
        sky.sky_type = "NISHITA"
        sky.sun_disc = True
        sky.sun_size = math.radians(0.85)
        sky.sun_intensity = 1.15
        sky.sun_elevation = math.radians(13.0)
        sky.sun_rotation = math.radians(132.0)
        sky.altitude = 120.0
        sky.air_density = 1.35
        sky.dust_density = 1.85
        sky.ozone_density = 1.5
        bg.inputs["Strength"].default_value = 0.13
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        return

    tc = _n(nt, "ShaderNodeTexCoord", (-860, 0))
    sep = _n(nt, "ShaderNodeSeparateXYZ", (-640, 0))
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    ramp = _n(nt, "ShaderNodeValToRGB", (-340, 180))
    cr = ramp.color_ramp
    if style == "dark_studio":
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.008, 0.013, 0.024, 1)
        cr.elements[1].position = 0.46; cr.elements[1].color = (0.040, 0.060, 0.098, 1)
        e2 = cr.elements.new(0.86); e2.color = (0.016, 0.028, 0.055, 1)
        bg.inputs["Strength"].default_value = 1.05
    else:  # crisp industrial studio
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.075, 0.092, 0.12, 1)
        cr.elements[1].position = 0.48; cr.elements[1].color = (0.36, 0.41, 0.49, 1)
        e2 = cr.elements.new(0.84); e2.color = (0.14, 0.20, 0.28, 1)
        bg.inputs["Strength"].default_value = 0.96
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    # Photographer's asymmetric softbox strips + rim kicker + negative fill
    wave = _n(nt, "ShaderNodeTexWave", (-580, -140))
    wave.wave_type = "BANDS"; wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = 2.05; wave.inputs["Distortion"].default_value = 0.10
    nt.links.new(tc.outputs["Generated"], wave.inputs["Vector"])
    sb = _n(nt, "ShaderNodeValToRGB", (-340, -140))
    sb.color_ramp.elements[0].position = 0.80; sb.color_ramp.elements[0].color = (0, 0, 0, 1)
    sb.color_ramp.elements[1].position = 0.92; sb.color_ramp.elements[1].color = (3.8, 3.95, 4.2, 1)
    nt.links.new(wave.outputs["Fac"], sb.inputs["Fac"])

    wave2 = _n(nt, "ShaderNodeTexWave", (-580, -340))
    wave2.wave_type = "BANDS"; wave2.bands_direction = "X"
    wave2.inputs["Scale"].default_value = 1.25
    nt.links.new(tc.outputs["Generated"], wave2.inputs["Vector"])
    sb2 = _n(nt, "ShaderNodeValToRGB", (-340, -340))
    sb2.color_ramp.elements[0].position = 0.88; sb2.color_ramp.elements[0].color = (0, 0, 0, 1)
    sb2.color_ramp.elements[1].position = 0.965; sb2.color_ramp.elements[1].color = (1.8, 1.38, 0.96, 1)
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


def _wear_ao_metal(
    nt, bsdf, base_rgb, dark_rgb, edge_rgb,
    dist=0.22, n_scale=95.0, smudge_scale=8.5, bump_str=0.032,
    rough_lo=0.14, rough_hi=0.38, metallic=0.92, coat=0.0, aniso=0.0,
    scale_vec=(1, 1, 1), radial=False, bevel_r=0.0, dust_amt=0.0, heat_tint=False,
):
    tc = _n(nt, "ShaderNodeTexCoord", (-1280, 0))
    mp = _n(nt, "ShaderNodeMapping", (-1080, 0))
    mp.inputs["Scale"].default_value = scale_vec
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    if radial:
        grain = _n(nt, "ShaderNodeTexWave", (-820, -140))
        grain.wave_type = "RINGS"; grain.rings_direction = "Z"
        grain.inputs["Scale"].default_value = 34.0; grain.inputs["Distortion"].default_value = 0.22
        nt.links.new(tc.outputs["Object"], grain.inputs["Vector"])
        grain_out = grain.outputs["Fac"]
    else:
        grain = _n(nt, "ShaderNodeTexNoise", (-820, -140))
        grain.inputs["Scale"].default_value = n_scale
        grain.inputs["Detail"].default_value = 11.0
        grain.inputs["Roughness"].default_value = 0.66
        nt.links.new(mp.outputs["Vector"], grain.inputs["Vector"])
        grain_out = grain.outputs["Fac"]

    smudge = _n(nt, "ShaderNodeTexNoise", (-820, -350))
    smudge.inputs["Scale"].default_value = smudge_scale
    smudge.inputs["Detail"].default_value = 5.5
    smudge.inputs["Roughness"].default_value = 0.58
    nt.links.new(tc.outputs["Object"], smudge.inputs["Vector"])

    cr = _n(nt, "ShaderNodeValToRGB", (-520, 120))
    if heat_tint:
        # Authentic stainless/titanium/inconel heat-oxidation spectrum!
        c = cr.color_ramp
        c.elements[0].position = 0.20; c.elements[0].color = (0.20, 0.24, 0.36, 1.0)  # cobalt-blued
        e1 = c.elements.new(0.42); e1.color = (0.34, 0.26, 0.34, 1.0)                 # violet temper
        e2 = c.elements.new(0.62); e2.color = (0.58, 0.44, 0.28, 1.0)                 # straw gold/bronze
        c.elements[3].position = 0.84; c.elements[3].color = (*base_rgb, 1.0)
    else:
        cr.color_ramp.elements[0].position = 0.24; cr.color_ramp.elements[0].color = (*dark_rgb, 1.0)
        cr.color_ramp.elements[1].position = 0.78; cr.color_ramp.elements[1].color = (*base_rgb, 1.0)
    nt.links.new(smudge.outputs["Fac"], cr.inputs["Fac"])

    geo = _n(nt, "ShaderNodeNewGeometry", (-820, 340))
    pw = _n(nt, "ShaderNodeValToRGB", (-520, 340))
    pw.color_ramp.elements[0].position = 0.512; pw.color_ramp.elements[0].color = (0, 0, 0, 1)
    pw.color_ramp.elements[1].position = 0.60; pw.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1)
    nt.links.new(geo.outputs["Pointiness"], pw.inputs["Fac"])

    ew_mix = _n(nt, "ShaderNodeMix", (-260, 220))
    ew_mix.data_type = "RGBA"; ew_mix.blend_type = "MIX"
    nt.links.new(pw.outputs["Color"], ew_mix.inputs["Factor"])
    nt.links.new(cr.outputs["Color"], ew_mix.inputs["A"])
    ew_mix.inputs["B"].default_value = (*edge_rgb, 1.0)
    col_cur = ew_mix.outputs["Result"]

    # Upward-facing subtle micro-dust settling on horizontal shelves
    if dust_amt > 0:
        sn = _n(nt, "ShaderNodeSeparateXYZ", (-540, 620))
        nt.links.new(geo.outputs["Normal"], sn.inputs["Vector"])
        dr = _n(nt, "ShaderNodeMapRange", (-340, 620))
        dr.clamp = True; dr.inputs["From Min"].default_value = 0.68; dr.inputs["From Max"].default_value = 0.96
        dr.inputs["To Min"].default_value = 0.0; dr.inputs["To Max"].default_value = dust_amt
        nt.links.new(sn.outputs["Z"], dr.inputs["Value"])
        dmask = _n(nt, "ShaderNodeMath", (-160, 620)); dmask.operation = "MULTIPLY"
        nt.links.new(dr.outputs["Result"], dmask.inputs[0]); nt.links.new(smudge.outputs["Fac"], dmask.inputs[1])
        dmix = _n(nt, "ShaderNodeMix", (-20, 320)); dmix.data_type = "RGBA"
        nt.links.new(dmask.outputs["Value"], dmix.inputs["Factor"])
        nt.links.new(col_cur, dmix.inputs["A"])
        dmix.inputs["B"].default_value = (0.36, 0.35, 0.33, 1.0)
        col_cur = dmix.outputs["Result"]

    ao = _n(nt, "ShaderNodeAmbientOcclusion", (-500, 480))
    ao.samples = 6; ao.inputs["Distance"].default_value = dist
    ao_mix = _n(nt, "ShaderNodeMix", (100, 220))
    ao_mix.data_type = "RGBA"; ao_mix.blend_type = "MULTIPLY"; ao_mix.inputs["Factor"].default_value = 0.74
    nt.links.new(col_cur, ao_mix.inputs["A"])
    nt.links.new(ao.outputs["AO"], ao_mix.inputs["B"])
    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])

    rmix = _n(nt, "ShaderNodeMath", (-500, -240)); rmix.operation = "MULTIPLY_ADD"; rmix.inputs[1].default_value = 0.38
    nt.links.new(grain_out, rmix.inputs[0]); nt.links.new(smudge.outputs["Fac"], rmix.inputs[2])
    rmap = _n(nt, "ShaderNodeMapRange", (-220, -220))
    rmap.clamp = True; rmap.inputs["From Min"].default_value = 0.36; rmap.inputs["From Max"].default_value = 1.06
    rmap.inputs["To Min"].default_value = rough_lo; rmap.inputs["To Max"].default_value = rough_hi
    nt.links.new(rmix.outputs["Value"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    nrm_out = None
    if bevel_r > 0:
        bvl = _n(nt, "ShaderNodeBevel", (-220, -400))
        bvl.samples = 2; bvl.inputs["Radius"].default_value = bevel_r
        nrm_out = bvl.outputs["Normal"]
    if bump_str > 0:
        bmp = _n(nt, "ShaderNodeBump", (40, -240))
        bmp.inputs["Strength"].default_value = bump_str; bmp.inputs["Distance"].default_value = 0.005
        nt.links.new(grain_out, bmp.inputs["Height"])
        if nrm_out is not None:
            nt.links.new(nrm_out, bmp.inputs["Normal"])
        nrm_out = bmp.outputs["Normal"]
    if nrm_out is not None:
        nt.links.new(nrm_out, bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat; bsdf.inputs["Coat Roughness"].default_value = 0.065
    if aniso > 0 and "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = aniso


def _make_packed_img_mat(name: str, png_path: Path, roughness=0.28, metallic=0.12, coat=0.35, emission=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (560, 0))
    bsdf = _n(nt, "ShaderNodeBsdfPrincipled", (260, 0))
    tex = _n(nt, "ShaderNodeTexImage", (-180, 0))
    img = bpy.data.images.load(str(png_path), check_existing=True)
    img.pack()
    tex.image = img
    tex.extension = "CLIP"
    tc = _n(nt, "ShaderNodeTexCoord", (-420, 0))
    nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat; bsdf.inputs["Coat Roughness"].default_value = 0.08
    if emission > 0 and "Emission Color" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def make_hyper_materials(tex_paths: dict[str, Path]) -> dict[str, bpy.types.Material]:
    mats = {}

    def nm(name):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear()
        out = _n(nt, "ShaderNodeOutputMaterial", (620, 0))
        bsdf = _n(nt, "ShaderNodeBsdfPrincipled", (300, 0))
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        mats[name] = m
        return nt, bsdf, m

    # Precision CAD metals with ShaderNodeBevel edge highlights + micro-dust!
    nt, b, _ = nm("anodized_navy_v4")
    _wear_ao_metal(nt, b, (0.055, 0.13, 0.255), (0.022, 0.055, 0.12), (0.38, 0.46, 0.58), n_scale=240, bump_str=0.024, rough_lo=0.20, rough_hi=0.38, metallic=0.86, coat=0.24, radial=True, bevel_r=0.008, dust_amt=0.14)

    nt, b, _ = nm("gunmetal_v4")
    _wear_ao_metal(nt, b, (0.135, 0.15, 0.175), (0.048, 0.058, 0.072), (0.62, 0.66, 0.72), n_scale=150, bump_str=0.032, rough_lo=0.17, rough_hi=0.36, metallic=0.95, aniso=0.60, scale_vec=(1, 20, 1), bevel_r=0.007, dust_amt=0.12)

    nt, b, _ = nm("titanium_v4")
    _wear_ao_metal(nt, b, (0.58, 0.60, 0.64), (0.28, 0.30, 0.34), (0.88, 0.90, 0.94), n_scale=175, bump_str=0.028, rough_lo=0.15, rough_hi=0.34, metallic=0.96, aniso=0.55, scale_vec=(16, 1, 1), bevel_r=0.007, dust_amt=0.10)

    nt, b, _ = nm("brushed_steel_v4")
    _wear_ao_metal(nt, b, (0.76, 0.79, 0.82), (0.42, 0.45, 0.50), (0.95, 0.97, 0.99), n_scale=195, bump_str=0.028, rough_lo=0.12, rough_hi=0.31, metallic=0.98, aniso=0.72, scale_vec=(1, 24, 1), bevel_r=0.005)

    nt, b, _ = nm("chrome_mirror")
    _wear_ao_metal(nt, b, (0.94, 0.95, 0.97), (0.80, 0.82, 0.85), (1.0, 1.0, 1.0), n_scale=280, bump_str=0.004, rough_lo=0.025, rough_hi=0.075, metallic=1.0, bevel_r=0.003)

    nt, b, _ = nm("copper_wound")
    tc = _n(nt, "ShaderNodeTexCoord", (-960, 0))
    wv = _n(nt, "ShaderNodeTexWave", (-700, -140)); wv.wave_type = "BANDS"; wv.inputs["Scale"].default_value = 42.0
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    _wear_ao_metal(nt, b, (0.92, 0.48, 0.27), (0.44, 0.18, 0.08), (1.0, 0.72, 0.48), n_scale=175, bump_str=0.03, rough_lo=0.12, rough_hi=0.30, metallic=0.98, aniso=0.64, scale_vec=(1, 22, 1), bevel_r=0.004)
    bmp2 = _n(nt, "ShaderNodeBump", (150, -300)); bmp2.inputs["Strength"].default_value = 0.28; bmp2.inputs["Distance"].default_value = 0.012
    nt.links.new(wv.outputs["Fac"], bmp2.inputs["Height"])
    if b.inputs["Normal"].is_linked:
        nt.links.new(b.inputs["Normal"].links[0].from_socket, bmp2.inputs["Normal"])
    nt.links.new(bmp2.outputs["Normal"], b.inputs["Normal"])

    nt, b, _ = nm("copper_fin")
    _wear_ao_metal(nt, b, (0.88, 0.45, 0.24), (0.42, 0.18, 0.08), (1.0, 0.70, 0.44), n_scale=165, bump_str=0.025, rough_lo=0.13, rough_hi=0.31, metallic=0.98, aniso=0.62, bevel_r=0.002)

    nt, b, _ = nm("brass_lathe")
    _wear_ao_metal(nt, b, (0.90, 0.70, 0.28), (0.50, 0.34, 0.10), (1.0, 0.88, 0.52), n_scale=160, bump_str=0.026, rough_lo=0.12, rough_hi=0.28, metallic=0.98, radial=True, bevel_r=0.004)

    nt, b, _ = nm("inconel_heat_v4")
    _wear_ao_metal(nt, b, (0.44, 0.46, 0.52), (0.16, 0.18, 0.24), (0.72, 0.68, 0.62), n_scale=85, smudge_scale=2.8, bump_str=0.055, rough_lo=0.18, rough_hi=0.40, metallic=0.95, bevel_r=0.007, heat_tint=True)

    nt, b, _ = nm("porcelain_insul")
    _wear_ao_metal(nt, b, (0.68, 0.64, 0.58), (0.38, 0.34, 0.30), (0.82, 0.80, 0.76), n_scale=110, bump_str=0.02, rough_lo=0.09, rough_hi=0.20, metallic=0.0, coat=0.85, bevel_r=0.006)

    nt, b, _ = nm("gold_pad")
    _wear_ao_metal(nt, b, (0.99, 0.78, 0.26), (0.76, 0.52, 0.12), (1.0, 0.92, 0.55), n_scale=190, bump_str=0.01, rough_lo=0.08, rough_hi=0.18, metallic=1.0)

    # Packed crisp PIL textures!
    mats["gauge_dial_mat"] = _make_packed_img_mat("gauge_dial_mat", tex_paths["gauge_dial"], roughness=0.45, metallic=0.0, coat=0.0, emission=0.08)
    mats["plate_npu_mat"] = _make_packed_img_mat("plate_npu_mat", tex_paths["plate_npu"], roughness=0.26, metallic=0.68, coat=0.35)
    mats["plate_gbx_mat"] = _make_packed_img_mat("plate_gbx_mat", tex_paths["plate_gbx"], roughness=0.26, metallic=0.68, coat=0.35)
    mats["brass_ruler_mat"] = _make_packed_img_mat("brass_ruler_mat", tex_paths["brass_ruler"], roughness=0.24, metallic=0.88, coat=0.20)
    mats["pcb_silk_mat"] = _make_packed_img_mat("pcb_silk_mat", tex_paths["pcb_silk"], roughness=0.25, metallic=0.18, coat=0.72)
    mats["placard_mag_mat"] = _make_packed_img_mat("placard_mag_mat", tex_paths["placard_mag"], roughness=0.36, metallic=0.05, coat=0.18)

    # Seamless hazard chevron tape with object-space tiling
    m_hz = bpy.data.materials.new("hazard_chevron_mat"); m_hz.use_nodes = True
    nt = m_hz.node_tree; nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (560, 0)); b = _n(nt, "ShaderNodeBsdfPrincipled", (260, 0))
    tc = _n(nt, "ShaderNodeTexCoord", (-580, 0)); mp = _n(nt, "ShaderNodeMapping", (-380, 0))
    mp.inputs["Scale"].default_value = (1.6, 1.6, 1.6)
    tex = _n(nt, "ShaderNodeTexImage", (-140, 0))
    img = bpy.data.images.load(str(tex_paths["hazard_stripe"]), check_existing=True); img.pack()
    tex.image = img; tex.extension = "REPEAT"
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.42
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    mats["hazard_chevron_mat"] = m_hz

    # Optical breadboard M6 tapped-hole stage
    nt, b, _ = nm("breadboard_stage")
    tc = _n(nt, "ShaderNodeTexCoord", (-980, 0))
    vr = _n(nt, "ShaderNodeTexVoronoi", (-700, 0)); vr.feature = "F1"; vr.inputs["Scale"].default_value = 9.0; vr.inputs["Randomness"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], vr.inputs["Vector"])
    rp = _n(nt, "ShaderNodeValToRGB", (-440, 120))
    rp.color_ramp.elements[0].position = 0.11; rp.color_ramp.elements[0].color = (0.008, 0.010, 0.014, 1)
    rp.color_ramp.elements[1].position = 0.15; rp.color_ramp.elements[1].color = (0.070, 0.082, 0.105, 1)
    nt.links.new(vr.outputs["Distance"], rp.inputs["Fac"])
    bmp = _n(nt, "ShaderNodeBump", (-120, -180)); bmp.inputs["Strength"].default_value = 0.50; bmp.inputs["Distance"].default_value = 0.02
    nt.links.new(rp.outputs["Color"], bmp.inputs["Height"])
    nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.68; b.inputs["Roughness"].default_value = 0.32

    nt, b, _ = nm("cleanroom_floor_tile")
    tc = _n(nt, "ShaderNodeTexCoord", (-980, 0))
    br = _n(nt, "ShaderNodeTexBrick", (-700, 60))
    br.inputs["Scale"].default_value = 2.6; br.inputs["Mortar Size"].default_value = 0.020; br.inputs["Mortar Smooth"].default_value = 0.2
    br.inputs["Row Height"].default_value = 0.5; br.inputs["Brick Width"].default_value = 0.5
    br.inputs["Color1"].default_value = (0.082, 0.098, 0.122, 1); br.inputs["Color2"].default_value = (0.065, 0.078, 0.100, 1)
    br.inputs["Mortar"].default_value = (0.012, 0.016, 0.022, 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    ns = _n(nt, "ShaderNodeTexNoise", (-700, -180)); ns.inputs["Scale"].default_value = 8.5; ns.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    rmp = _n(nt, "ShaderNodeMapRange", (-360, -180)); rmp.inputs["To Min"].default_value = 0.12; rmp.inputs["To Max"].default_value = 0.36
    nt.links.new(ns.outputs["Fac"], rmp.inputs["Value"])
    bmp = _n(nt, "ShaderNodeBump", (-80, -240)); bmp.inputs["Strength"].default_value = 0.28; bmp.inputs["Distance"].default_value = 0.01
    nt.links.new(br.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"]); nt.links.new(rmp.outputs["Result"], b.inputs["Roughness"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"]); b.inputs["Metallic"].default_value = 0.44

    nt, b, _ = nm("concrete_poured_v4")
    _wear_ao_metal(nt, b, (0.30, 0.305, 0.295), (0.11, 0.115, 0.112), (0.42, 0.415, 0.40), dist=0.65, n_scale=32, smudge_scale=2.8, bump_str=0.38, rough_lo=0.68, rough_hi=0.96, metallic=0.0, dust_amt=0.14)

    nt, b, _ = nm("plaza_wet_stone")
    tc = _n(nt, "ShaderNodeTexCoord", (-980, 0))
    br = _n(nt, "ShaderNodeTexBrick", (-700, 60))
    br.inputs["Scale"].default_value = 1.85; br.inputs["Mortar Size"].default_value = 0.018
    br.inputs["Row Height"].default_value = 0.5; br.inputs["Brick Width"].default_value = 0.5
    br.inputs["Color1"].default_value = (0.34, 0.33, 0.31, 1); br.inputs["Color2"].default_value = (0.25, 0.24, 0.23, 1)
    br.inputs["Mortar"].default_value = (0.10, 0.10, 0.095, 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    pud = _n(nt, "ShaderNodeTexNoise", (-700, -180)); pud.inputs["Scale"].default_value = 0.42; pud.inputs["Detail"].default_value = 5.5
    nt.links.new(tc.outputs["Object"], pud.inputs["Vector"])
    prmp = _n(nt, "ShaderNodeValToRGB", (-360, -180))
    prmp.color_ramp.elements[0].position = 0.44; prmp.color_ramp.elements[0].color = (0.03, 0.03, 0.03, 1)  # mirror rain puddle
    prmp.color_ramp.elements[1].position = 0.56; prmp.color_ramp.elements[1].color = (0.76, 0.76, 0.76, 1)
    nt.links.new(pud.outputs["Fac"], prmp.inputs["Fac"])
    bmp = _n(nt, "ShaderNodeBump", (-80, -240)); bmp.inputs["Strength"].default_value = 0.26; bmp.inputs["Distance"].default_value = 0.015
    nt.links.new(br.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"]); nt.links.new(prmp.outputs["Color"], b.inputs["Roughness"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])

    nt, b, _ = nm("asphalt_wet")
    _wear_ao_metal(nt, b, (0.085, 0.09, 0.10), (0.024, 0.026, 0.032), (0.13, 0.135, 0.145), dist=0.45, n_scale=115, smudge_scale=1.1, bump_str=0.34, rough_lo=0.14, rough_hi=0.86, metallic=0.02)

    nt, b, _ = nm("granite_metrology")
    _wear_ao_metal(nt, b, (0.068, 0.075, 0.088), (0.020, 0.024, 0.030), (0.15, 0.165, 0.185), dist=0.35, n_scale=92, smudge_scale=2.6, bump_str=0.035, rough_lo=0.08, rough_hi=0.25, metallic=0.06, coat=0.52, bevel_r=0.008)

    nt, b, _ = nm("rubber_v4")
    _wear_ao_metal(nt, b, (0.038, 0.040, 0.045), (0.014, 0.015, 0.018), (0.085, 0.09, 0.10), dist=0.20, n_scale=175, bump_str=0.12, rough_lo=0.66, rough_hi=0.92, metallic=0.0)

    nt, b, _ = nm("safety_yellow")
    _wear_ao_metal(nt, b, (0.94, 0.66, 0.08), (0.55, 0.34, 0.04), (0.99, 0.82, 0.34), dist=0.30, n_scale=48, smudge_scale=3.0, bump_str=0.05, rough_lo=0.32, rough_hi=0.58, metallic=0.0, bevel_r=0.004)

    nt, b, _ = nm("red_anodized")
    _wear_ao_metal(nt, b, (0.76, 0.08, 0.08), (0.36, 0.022, 0.022), (0.95, 0.38, 0.32), n_scale=195, bump_str=0.02, rough_lo=0.18, rough_hi=0.34, metallic=0.88, coat=0.30, bevel_r=0.005)

    nt, b, _ = nm("distant_city")
    b.inputs["Base Color"].default_value = (0.11, 0.145, 0.21, 1.0); b.inputs["Roughness"].default_value = 0.62; b.inputs["Metallic"].default_value = 0.25

    # Organic bark (rich dark oak), 4 deep chlorophyll SSS leaves w/ pinnate vein bump!
    nt, b, _ = nm("oak_bark_v4")
    _wear_ao_metal(nt, b, (0.115, 0.078, 0.048), (0.026, 0.017, 0.010), (0.18, 0.135, 0.095), dist=0.52, n_scale=34, smudge_scale=4.2, bump_str=0.92, rough_lo=0.88, rough_hi=0.99, metallic=0.0, scale_vec=(9.5, 9.5, 0.65), dust_amt=0.04)

    nt, b, _ = nm("fungus_shelf")
    _wear_ao_metal(nt, b, (0.36, 0.26, 0.16), (0.14, 0.09, 0.045), (0.48, 0.38, 0.26), dist=0.22, n_scale=38, bump_str=0.32, rough_lo=0.72, rough_hi=0.90, metallic=0.0)

    for nm_l, col_hi, col_lo, sss in (
        ("leaf_deep", (0.065, 0.195, 0.042), (0.022, 0.082, 0.014), 0.30),
        ("leaf_mid", (0.115, 0.275, 0.056), (0.046, 0.140, 0.022), 0.34),
        ("leaf_sun", (0.215, 0.375, 0.072), (0.095, 0.205, 0.032), 0.42),
        ("leaf_olive", (0.165, 0.245, 0.058), (0.065, 0.115, 0.022), 0.32),
        ("leaf_dry", (0.32, 0.18, 0.065), (0.12, 0.065, 0.022), 0.10),
        ("grass_blade", (0.12, 0.26, 0.052), (0.042, 0.115, 0.018), 0.32),
        ("fern_frond", (0.095, 0.24, 0.048), (0.032, 0.11, 0.018), 0.36),
    ):
        nt, b, _ = nm(nm_l)
        _wear_ao_metal(nt, b, col_hi, col_lo, col_hi, dist=0.22, n_scale=26, smudge_scale=4.0, bump_str=0.14, rough_lo=0.26, rough_hi=0.50, metallic=0.0)
        # Diagonal pinnate vein bump!
        tc_v = _n(nt, "ShaderNodeTexCoord", (-920, -520))
        wv_v = _n(nt, "ShaderNodeTexWave", (-680, -520)); wv_v.wave_type = "BANDS"; wv_v.bands_direction = "DIAGONAL"; wv_v.inputs["Scale"].default_value = 38.0
        nt.links.new(tc_v.outputs["Object"], wv_v.inputs["Vector"])
        bv = _n(nt, "ShaderNodeBump", (150, -340)); bv.inputs["Strength"].default_value = 0.20; bv.inputs["Distance"].default_value = 0.008
        nt.links.new(wv_v.outputs["Fac"], bv.inputs["Height"])
        if b.inputs["Normal"].is_linked:
            nt.links.new(b.inputs["Normal"].links[0].from_socket, bv.inputs["Normal"])
        nt.links.new(bv.outputs["Normal"], b.inputs["Normal"])
        if "Subsurface Weight" in b.inputs:
            b.inputs["Subsurface Weight"].default_value = sss
            b.inputs["Subsurface Radius"].default_value = (0.45, 0.95, 0.16)
            b.inputs["Subsurface Scale"].default_value = 0.08

    nt, b, _ = nm("forest_soil")
    _wear_ao_metal(nt, b, (0.17, 0.118, 0.075), (0.048, 0.032, 0.020), (0.26, 0.18, 0.11), dist=0.55, n_scale=44, smudge_scale=3.0, bump_str=0.58, rough_lo=0.82, rough_hi=0.98, metallic=0.0)

    nt, b, _ = nm("moss_v4")
    _wear_ao_metal(nt, b, (0.15, 0.33, 0.072), (0.045, 0.11, 0.024), (0.25, 0.44, 0.12), dist=0.35, n_scale=62, bump_str=0.52, rough_lo=0.82, rough_hi=0.98, metallic=0.0)

    nt, b, _ = nm("boulder_v4")
    _wear_ao_metal(nt, b, (0.40, 0.39, 0.36), (0.13, 0.13, 0.12), (0.58, 0.56, 0.52), dist=0.45, n_scale=28, smudge_scale=2.2, bump_str=0.48, rough_lo=0.68, rough_hi=0.94, metallic=0.0, dust_amt=0.14)

    # Architectural wavy double-glazed glass + clear quartz + oil sight glass
    nt, b, _ = nm("glass_arch_v4")
    tc = _n(nt, "ShaderNodeTexCoord", (-680, -200))
    ns = _n(nt, "ShaderNodeTexNoise", (-440, -200)); ns.inputs["Scale"].default_value = 2.1; ns.inputs["Detail"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    bmp = _n(nt, "ShaderNodeBump", (-120, -200)); bmp.inputs["Strength"].default_value = 0.025; bmp.inputs["Distance"].default_value = 0.02
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Base Color"].default_value = (0.15, 0.28, 0.42, 1.0); b.inputs["Metallic"].default_value = 0.22; b.inputs["Roughness"].default_value = 0.025
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.78
    if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.52

    nt, b, _ = nm("glass_clear_v4")
    b.inputs["Base Color"].default_value = (0.82, 0.92, 0.98, 1.0); b.inputs["Roughness"].default_value = 0.02
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.92
    if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.50

    nt, b, _ = nm("oil_amber")
    b.inputs["Base Color"].default_value = (0.85, 0.44, 0.06, 1.0); b.inputs["Roughness"].default_value = 0.04
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.82
    if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.47

    for nm_e, rgb, st in (
        ("office_warm_v4", (1.0, 0.76, 0.44), 3.8),
        ("office_amber_dim", (0.95, 0.60, 0.26), 1.4),
        ("office_cool_v4", (0.68, 0.86, 1.0), 2.4),
        ("led_amber_v4", (1.0, 0.54, 0.10), 9.0),
        ("led_cyan_v4", (0.18, 0.92, 1.0), 8.0),
        ("led_green_v4", (0.14, 0.96, 0.36), 8.5),
        ("led_red_v4", (1.0, 0.09, 0.05), 11.5),
    ):
        nt, b, _ = nm(nm_e)
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        if "Emission Color" in b.inputs:
            b.inputs["Emission Color"].default_value = (*rgb, 1.0)
            b.inputs["Emission Strength"].default_value = st

    # Triple-layer Stellarator plasma (filamented white-gold core + magnetic ribbon + outer halo)
    m = bpy.data.materials.new("plasma_core_v4"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (680, 0))
    lw = _n(nt, "ShaderNodeLayerWeight", (-360, 140)); lw.inputs["Blend"].default_value = 0.52
    ns = _n(nt, "ShaderNodeTexNoise", (-360, -140)); ns.inputs["Scale"].default_value = 11.0; ns.inputs["Detail"].default_value = 9.0
    mx = _n(nt, "ShaderNodeMath", (-120, 0)); mx.operation = "MULTIPLY_ADD"; mx.inputs[1].default_value = 0.60
    nt.links.new(ns.outputs["Fac"], mx.inputs[0]); nt.links.new(lw.outputs["Facing"], mx.inputs[2])
    rp = _n(nt, "ShaderNodeValToRGB", (100, 0))
    rp.color_ramp.elements[0].position = 0.22; rp.color_ramp.elements[0].color = (0.98, 0.22, 0.05, 1)
    e1 = rp.color_ramp.elements.new(0.54); e1.color = (1.0, 0.66, 0.14, 1)
    rp.color_ramp.elements[2].position = 0.86; rp.color_ramp.elements[2].color = (1.0, 0.97, 0.88, 1)
    nt.links.new(mx.outputs["Value"], rp.inputs["Fac"])
    em = _n(nt, "ShaderNodeEmission", (400, 0)); em.inputs["Strength"].default_value = 13.0
    nt.links.new(rp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["plasma_core_v4"] = m

    m2 = bpy.data.materials.new("plasma_halo_v4"); m2.use_nodes = True; nt = m2.node_tree; nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (680, 0))
    tr = _n(nt, "ShaderNodeBsdfTransparent", (180, 120))
    em = _n(nt, "ShaderNodeEmission", (180, -80)); em.inputs["Color"].default_value = (1.0, 0.26, 0.14, 1); em.inputs["Strength"].default_value = 4.6
    lw = _n(nt, "ShaderNodeLayerWeight", (-260, 0)); lw.inputs["Blend"].default_value = 0.34
    ns = _n(nt, "ShaderNodeTexNoise", (-260, -180)); ns.inputs["Scale"].default_value = 8.5; ns.inputs["Detail"].default_value = 7.0
    ml = _n(nt, "ShaderNodeMath", (-20, -40)); ml.operation = "MULTIPLY"
    nt.links.new(lw.outputs["Fresnel"], ml.inputs[0]); nt.links.new(ns.outputs["Fac"], ml.inputs[1])
    mx = _n(nt, "ShaderNodeMixShader", (420, 0))
    nt.links.new(ml.outputs["Value"], mx.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(em.outputs["Emission"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    mats["plasma_halo_v4"] = m2

    return mats
