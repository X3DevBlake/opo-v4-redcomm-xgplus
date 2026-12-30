#!/usr/bin/env python3
"""OPO v5 Cinema PBR Material, Cloud-Nishita Sky & Feature-Film Compositor Library.

Zero image_gen, zero external downloads:
  - Lazy per-material loading (so unused PNGs never bloat unrelated .blend assets)
  - Physical Nishita Sky blended with sunlit golden cloud wisps (zero CPU volume cost!)
  - Real Mist-pass aerial perspective on exteriors + Fog Glow + subtle specular Streaks
  - Multi-map pure-code Pillow PBR: lit skyscraper curtain-wall atlas (box-mapped),
    furrowed dark oak bark albedo+bump, basalt courtyard pavers albedo+bump+wet puddles,
    Starrett black metrology granite, diagonal braided flex-hose weave, clean-room walls
  - Distance+noise mossy forest humus shader (replaces flat green moss ellipses!)
  - ShaderNodeBevel micro edge catch-lights, heat-blued Inconel spectrum, upward micro-dust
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


def setup_v5_compositor(glare_threshold=1.8, glare_mix=-0.72, use_mist=False, mist_color=(0.68, 0.72, 0.80, 1.0)):
    sc = bpy.context.scene
    sc.use_nodes = True
    sc.view_layers[0].use_pass_mist = use_mist
    if use_mist and sc.world:
        sc.world.mist_settings.start = 12.0
        sc.world.mist_settings.depth = 92.0
        sc.world.mist_settings.falloff = "QUADRATIC"

    nt = sc.node_tree
    nt.nodes.clear()
    rl = _n(nt, "CompositorNodeRLayers", (-780, 0))
    cur = rl.outputs["Image"]

    if use_mist and "Mist" in rl.outputs:
        m_mul = _n(nt, "CompositorNodeMath", (-520, -240))
        m_mul.operation = "MULTIPLY"
        m_mul.inputs[1].default_value = 0.44
        nt.links.new(rl.outputs["Mist"], m_mul.inputs[0])
        m_mix = _n(nt, "CompositorNodeMixRGB", (-340, 0))
        m_mix.blend_type = "MIX"
        m_mix.inputs[2].default_value = mist_color
        nt.links.new(m_mul.outputs["Value"], m_mix.inputs["Fac"])
        nt.links.new(cur, m_mix.inputs[1])
        cur = m_mix.outputs["Image"]

    glare = _n(nt, "CompositorNodeGlare", (-140, 0))
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.mix = glare_mix
    glare.threshold = glare_threshold
    glare.size = 7
    nt.links.new(cur, glare.inputs["Image"])

    # Ultra-subtle anamorphic/star specular glint on blinding plasma/chrome highlights
    streak = _n(nt, "CompositorNodeGlare", (60, 0))
    streak.glare_type = "STREAKS"
    streak.streaks = 4
    streak.quality = "HIGH"
    streak.mix = -0.89
    streak.threshold = 4.2
    streak.fade = 0.88
    streak.angle_offset = math.radians(18.0)
    nt.links.new(glare.outputs["Image"], streak.inputs["Image"])

    cb = _n(nt, "CompositorNodeColorBalance", (260, 0))
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.982, 0.991, 1.015)   # cool crisp shadows
    cb.gamma = (1.00, 1.00, 0.994)
    cb.gain = (1.032, 1.008, 0.972)   # rich warm cinema highlights
    nt.links.new(streak.outputs["Image"], cb.inputs["Image"])

    ld = _n(nt, "CompositorNodeLensdist", (460, 0))
    for k, val in (("Distortion", -0.0032), ("Distort", -0.0032), ("Dispersion", 0.0020)):
        if k in ld.inputs:
            ld.inputs[k].default_value = val
    nt.links.new(cb.outputs["Image"], ld.inputs["Image"])

    em = _n(nt, "CompositorNodeEllipseMask", (260, -300))
    em.width = 0.92; em.height = 0.92
    bl = _n(nt, "CompositorNodeBlur", (440, -300))
    bl.size_x = 180; bl.size_y = 180
    nt.links.new(em.outputs["Mask"], bl.inputs["Image"])
    vm = _n(nt, "CompositorNodeMapRange", (620, -300))
    vm.inputs["From Min"].default_value = 0.0; vm.inputs["From Max"].default_value = 1.0
    vm.inputs["To Min"].default_value = 0.83; vm.inputs["To Max"].default_value = 1.0
    nt.links.new(bl.outputs["Image"], vm.inputs["Value"])

    vig = _n(nt, "CompositorNodeMixRGB", (760, 0))
    vig.blend_type = "MULTIPLY"; vig.inputs["Fac"].default_value = 1.0
    nt.links.new(ld.outputs["Image"], vig.inputs[1])
    nt.links.new(vm.outputs["Value"], vig.inputs[2])

    comp = _n(nt, "CompositorNodeComposite", (980, 0))
    nt.links.new(vig.outputs["Image"], comp.inputs["Image"])


def build_v5_hdri_world(style="dark_studio"):
    w = bpy.data.worlds.new("OPO_HDRI_V5")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()

    out = _n(nt, "ShaderNodeOutputWorld", (1180, 0))
    bg = _n(nt, "ShaderNodeBackground", (940, 0))
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    if style == "golden_ext":
        # Physical Nishita Sky + procedural golden-hour cumulus/cirrus cloud deck!
        sky = _n(nt, "ShaderNodeTexSky", (-260, 220))
        sky.sky_type = "NISHITA"
        sky.sun_disc = True
        sky.sun_size = math.radians(0.85)
        sky.sun_intensity = 1.25
        sky.sun_elevation = math.radians(11.5)
        sky.sun_rotation = math.radians(130.0)
        sky.altitude = 120.0
        sky.air_density = 1.38
        sky.dust_density = 1.95
        sky.ozone_density = 1.6

        tc = _n(nt, "ShaderNodeTexCoord", (-1020, -180))
        sep = _n(nt, "ShaderNodeSeparateXYZ", (-800, -340))
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
        mp = _n(nt, "ShaderNodeMapping", (-800, -120))
        mp.inputs["Scale"].default_value = (1.6, 2.8, 9.5)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])

        cn = _n(nt, "ShaderNodeTexNoise", (-540, -120))
        cn.inputs["Scale"].default_value = 2.6; cn.inputs["Detail"].default_value = 9.0; cn.inputs["Roughness"].default_value = 0.62
        nt.links.new(mp.outputs["Vector"], cn.inputs["Vector"])

        cr = _n(nt, "ShaderNodeValToRGB", (-280, -120))
        cr.color_ramp.elements[0].position = 0.50; cr.color_ramp.elements[0].color = (0, 0, 0, 1)
        cr.color_ramp.elements[1].position = 0.72; cr.color_ramp.elements[1].color = (0.85, 0.85, 0.85, 1)
        nt.links.new(cn.outputs["Fac"], cr.inputs["Fac"])

        # Only show clouds above horizon (Z > 0.03)
        hm = _n(nt, "ShaderNodeMapRange", (-520, -360))
        hm.clamp = True; hm.inputs["From Min"].default_value = 0.02; hm.inputs["From Max"].default_value = 0.22
        nt.links.new(sep.outputs["Z"], hm.inputs["Value"])
        cm = _n(nt, "ShaderNodeMath", (-40, -240)); cm.operation = "MULTIPLY"
        nt.links.new(cr.outputs["Color"], cm.inputs[0]); nt.links.new(hm.outputs["Result"], cm.inputs[1])

        # Sunlit warm peach-gold cloud color!
        cmix = _n(nt, "ShaderNodeMix", (420, 60)); cmix.data_type = "RGBA"
        nt.links.new(cm.outputs["Value"], cmix.inputs["Factor"])
        nt.links.new(sky.outputs["Color"], cmix.inputs["A"])
        cmix.inputs["B"].default_value = (14.0, 9.2, 6.2, 1.0)
        bg.inputs["Strength"].default_value = 0.135
        nt.links.new(cmix.outputs["Result"], bg.inputs["Color"])
        return

    tc = _n(nt, "ShaderNodeTexCoord", (-860, 0))
    sep = _n(nt, "ShaderNodeSeparateXYZ", (-640, 0))
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    ramp = _n(nt, "ShaderNodeValToRGB", (-340, 180))
    cr = ramp.color_ramp
    if style == "dark_studio":
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.006, 0.011, 0.022, 1)
        cr.elements[1].position = 0.46; cr.elements[1].color = (0.038, 0.058, 0.095, 1)
        e2 = cr.elements.new(0.86); e2.color = (0.014, 0.024, 0.048, 1)
        bg.inputs["Strength"].default_value = 1.08
    else:
        cr.elements[0].position = 0.0; cr.elements[0].color = (0.068, 0.084, 0.112, 1)
        cr.elements[1].position = 0.48; cr.elements[1].color = (0.34, 0.39, 0.47, 1)
        e2 = cr.elements.new(0.84); e2.color = (0.12, 0.18, 0.26, 1)
        bg.inputs["Strength"].default_value = 0.96
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    wave = _n(nt, "ShaderNodeTexWave", (-580, -140))
    wave.wave_type = "BANDS"; wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = 2.15; wave.inputs["Distortion"].default_value = 0.08
    nt.links.new(tc.outputs["Generated"], wave.inputs["Vector"])
    sb = _n(nt, "ShaderNodeValToRGB", (-340, -140))
    sb.color_ramp.elements[0].position = 0.81; sb.color_ramp.elements[0].color = (0, 0, 0, 1)
    sb.color_ramp.elements[1].position = 0.92; sb.color_ramp.elements[1].color = (4.2, 4.35, 4.6, 1)
    nt.links.new(wave.outputs["Fac"], sb.inputs["Fac"])

    wave2 = _n(nt, "ShaderNodeTexWave", (-580, -340))
    wave2.wave_type = "BANDS"; wave2.bands_direction = "X"; wave2.inputs["Scale"].default_value = 1.25
    nt.links.new(tc.outputs["Generated"], wave2.inputs["Vector"])
    sb2 = _n(nt, "ShaderNodeValToRGB", (-340, -340))
    sb2.color_ramp.elements[0].position = 0.88; sb2.color_ramp.elements[0].color = (0, 0, 0, 1)
    sb2.color_ramp.elements[1].position = 0.965; sb2.color_ramp.elements[1].color = (2.0, 1.48, 1.00, 1)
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
        grain.inputs["Scale"].default_value = 38.0; grain.inputs["Distortion"].default_value = 0.20
        nt.links.new(tc.outputs["Object"], grain.inputs["Vector"])
        grain_out = grain.outputs["Fac"]
    else:
        grain = _n(nt, "ShaderNodeTexNoise", (-820, -140))
        grain.inputs["Scale"].default_value = n_scale
        grain.inputs["Detail"].default_value = 11.0; grain.inputs["Roughness"].default_value = 0.66
        nt.links.new(mp.outputs["Vector"], grain.inputs["Vector"])
        grain_out = grain.outputs["Fac"]

    smudge = _n(nt, "ShaderNodeTexNoise", (-820, -350))
    smudge.inputs["Scale"].default_value = smudge_scale
    smudge.inputs["Detail"].default_value = 5.5; smudge.inputs["Roughness"].default_value = 0.58
    nt.links.new(tc.outputs["Object"], smudge.inputs["Vector"])

    cr = _n(nt, "ShaderNodeValToRGB", (-520, 120))
    if heat_tint:
        c = cr.color_ramp
        c.elements[0].position = 0.20; c.elements[0].color = (0.18, 0.22, 0.36, 1.0)
        c.elements.new(0.42).color = (0.34, 0.24, 0.34, 1.0)
        c.elements.new(0.62).color = (0.60, 0.44, 0.26, 1.0)
        c.elements[3].position = 0.84; c.elements[3].color = (*base_rgb, 1.0)
    else:
        cr.color_ramp.elements[0].position = 0.24; cr.color_ramp.elements[0].color = (*dark_rgb, 1.0)
        cr.color_ramp.elements[1].position = 0.78; cr.color_ramp.elements[1].color = (*base_rgb, 1.0)
    nt.links.new(smudge.outputs["Fac"], cr.inputs["Fac"])

    geo = _n(nt, "ShaderNodeNewGeometry", (-820, 340))
    pw = _n(nt, "ShaderNodeValToRGB", (-520, 340))
    pw.color_ramp.elements[0].position = 0.512; pw.color_ramp.elements[0].color = (0, 0, 0, 1)
    pw.color_ramp.elements[1].position = 0.60; pw.color_ramp.elements[1].color = (0.74, 0.74, 0.74, 1)
    nt.links.new(geo.outputs["Pointiness"], pw.inputs["Fac"])

    ew_mix = _n(nt, "ShaderNodeMix", (-260, 220))
    ew_mix.data_type = "RGBA"; ew_mix.blend_type = "MIX"
    nt.links.new(pw.outputs["Color"], ew_mix.inputs["Factor"])
    nt.links.new(cr.outputs["Color"], ew_mix.inputs["A"])
    ew_mix.inputs["B"].default_value = (*edge_rgb, 1.0)
    col_cur = ew_mix.outputs["Result"]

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
        nt.links.new(col_cur, dmix.inputs["A"]); dmix.inputs["B"].default_value = (0.34, 0.33, 0.31, 1.0)
        col_cur = dmix.outputs["Result"]

    ao = _n(nt, "ShaderNodeAmbientOcclusion", (-500, 480))
    ao.samples = 6; ao.inputs["Distance"].default_value = dist
    ao_mix = _n(nt, "ShaderNodeMix", (100, 220))
    ao_mix.data_type = "RGBA"; ao_mix.blend_type = "MULTIPLY"; ao_mix.inputs["Factor"].default_value = 0.76
    nt.links.new(col_cur, ao_mix.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_mix.inputs["B"])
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
        if nrm_out is not None: nt.links.new(nrm_out, bmp.inputs["Normal"])
        nrm_out = bmp.outputs["Normal"]
    if nrm_out is not None: nt.links.new(nrm_out, bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat; bsdf.inputs["Coat Roughness"].default_value = 0.06
    if aniso > 0 and "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = aniso


class LazyMaterialLibrary:
    """Builds materials on demand so each .blend packs ONLY the textures it actually uses."""
    def __init__(self, tex_paths: dict[str, Path], pack_images: bool = True):
        self.tex = tex_paths
        self.pack_images = pack_images
        self.cache: dict[str, bpy.types.Material] = {}

    def _img(self, key: str, colorspace: str = "sRGB"):
        im = bpy.data.images.load(str(self.tex[key]), check_existing=True)
        try: im.colorspace_settings.name = colorspace
        except Exception: pass
        if self.pack_images:
            try: im.pack()
            except Exception: pass
        return im

    def _base(self, name: str):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear()
        out = _n(nt, "ShaderNodeOutputMaterial", (640, 0))
        b = _n(nt, "ShaderNodeBsdfPrincipled", (300, 0))
        nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
        self.cache[name] = m
        return nt, b, m

    def _uv_img(self, name, key, rough=0.28, metal=0.15, coat=0.35, emit=0.0):
        nt, b, m = self._base(name)
        tc = _n(nt, "ShaderNodeTexCoord", (-460, 0))
        ti = _n(nt, "ShaderNodeTexImage", (-180, 0))
        ti.image = self._img(key, "sRGB"); ti.extension = "CLIP"
        nt.links.new(tc.outputs["UV"], ti.inputs["Vector"])
        nt.links.new(ti.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
        if coat > 0 and "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.07
        if emit > 0 and "Emission Color" in b.inputs:
            nt.links.new(ti.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emit
        return m

    def __getitem__(self, name: str) -> bpy.types.Material:
        if name in self.cache:
            return self.cache[name]
        # Procedural CAD metals & surfaces
        if name == "anodized_navy_v5":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.048, 0.125, 0.25), (0.018, 0.048, 0.11), (0.38, 0.48, 0.62), n_scale=240, bump_str=0.025, rough_lo=0.18, rough_hi=0.36, metallic=0.88, coat=0.28, radial=True, bevel_r=0.008, dust_amt=0.14)
        elif name == "gunmetal_v5":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.125, 0.142, 0.168), (0.044, 0.052, 0.066), (0.64, 0.68, 0.74), n_scale=160, bump_str=0.032, rough_lo=0.15, rough_hi=0.34, metallic=0.96, aniso=0.62, scale_vec=(1, 20, 1), bevel_r=0.007, dust_amt=0.12)
        elif name == "titanium_v5":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.58, 0.60, 0.64), (0.28, 0.30, 0.34), (0.90, 0.92, 0.96), n_scale=185, bump_str=0.028, rough_lo=0.14, rough_hi=0.32, metallic=0.96, aniso=0.58, scale_vec=(16, 1, 1), bevel_r=0.007, dust_amt=0.10)
        elif name == "brushed_steel_v5":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.76, 0.79, 0.83), (0.42, 0.46, 0.50), (0.96, 0.98, 1.0), n_scale=205, bump_str=0.026, rough_lo=0.11, rough_hi=0.29, metallic=0.98, aniso=0.74, scale_vec=(1, 26, 1), bevel_r=0.005)
        elif name == "chrome_mirror":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.95, 0.96, 0.98), (0.82, 0.84, 0.87), (1, 1, 1), n_scale=280, bump_str=0.003, rough_lo=0.02, rough_hi=0.065, metallic=1.0, bevel_r=0.003)
        elif name == "copper_wound":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-960, 0))
            wv = _n(nt, "ShaderNodeTexWave", (-700, -140)); wv.wave_type = "BANDS"; wv.inputs["Scale"].default_value = 46.0
            nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
            _wear_ao_metal(nt, b, (0.92, 0.48, 0.27), (0.42, 0.17, 0.08), (1.0, 0.74, 0.50), n_scale=180, bump_str=0.03, rough_lo=0.11, rough_hi=0.28, metallic=0.98, aniso=0.66, scale_vec=(1, 22, 1), bevel_r=0.004)
            bmp2 = _n(nt, "ShaderNodeBump", (150, -300)); bmp2.inputs["Strength"].default_value = 0.30; bmp2.inputs["Distance"].default_value = 0.012
            nt.links.new(wv.outputs["Fac"], bmp2.inputs["Height"])
            if b.inputs["Normal"].is_linked: nt.links.new(b.inputs["Normal"].links[0].from_socket, bmp2.inputs["Normal"])
            nt.links.new(bmp2.outputs["Normal"], b.inputs["Normal"])
        elif name == "copper_fin":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.88, 0.45, 0.24), (0.40, 0.17, 0.08), (1.0, 0.72, 0.46), n_scale=170, bump_str=0.025, rough_lo=0.12, rough_hi=0.30, metallic=0.98, aniso=0.64, bevel_r=0.002)
        elif name == "brass_lathe":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.92, 0.72, 0.28), (0.50, 0.34, 0.09), (1.0, 0.90, 0.54), n_scale=160, bump_str=0.026, rough_lo=0.11, rough_hi=0.27, metallic=0.98, radial=True, bevel_r=0.004)
        elif name == "inconel_heat_v5":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.44, 0.46, 0.52), (0.16, 0.18, 0.24), (0.74, 0.70, 0.64), n_scale=90, smudge_scale=2.6, bump_str=0.055, rough_lo=0.16, rough_hi=0.38, metallic=0.95, bevel_r=0.007, heat_tint=True)
        elif name == "porcelain_insul":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.68, 0.64, 0.58), (0.38, 0.34, 0.30), (0.84, 0.80, 0.76), n_scale=110, bump_str=0.02, rough_lo=0.08, rough_hi=0.18, metallic=0.0, coat=0.88, bevel_r=0.006)
        elif name == "gold_pad":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.99, 0.78, 0.26), (0.76, 0.52, 0.12), (1.0, 0.94, 0.58), n_scale=190, bump_str=0.01, rough_lo=0.08, rough_hi=0.18, metallic=1.0)
        elif name == "rubber_v5":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.036, 0.038, 0.044), (0.012, 0.014, 0.016), (0.08, 0.085, 0.095), dist=0.20, n_scale=180, bump_str=0.12, rough_lo=0.66, rough_hi=0.92, metallic=0.0)
        elif name == "safety_yellow":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.94, 0.66, 0.08), (0.55, 0.34, 0.04), (0.99, 0.82, 0.34), dist=0.30, n_scale=48, smudge_scale=3.0, bump_str=0.05, rough_lo=0.30, rough_hi=0.56, metallic=0.0, bevel_r=0.004)
        elif name == "red_anodized":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.78, 0.08, 0.08), (0.36, 0.022, 0.022), (0.96, 0.38, 0.32), n_scale=195, bump_str=0.02, rough_lo=0.17, rough_hi=0.33, metallic=0.88, coat=0.32, bevel_r=0.005)
        elif name == "concrete_poured_v5":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.28, 0.285, 0.275), (0.10, 0.105, 0.102), (0.40, 0.395, 0.38), dist=0.65, n_scale=34, smudge_scale=2.6, bump_str=0.40, rough_lo=0.68, rough_hi=0.96, metallic=0.0, dust_amt=0.14)
        elif name == "asphalt_wet":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.075, 0.08, 0.09), (0.020, 0.022, 0.028), (0.12, 0.125, 0.135), dist=0.45, n_scale=125, smudge_scale=1.1, bump_str=0.36, rough_lo=0.12, rough_hi=0.86, metallic=0.02)
        elif name == "boulder_v5":
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, (0.30, 0.295, 0.275), (0.09, 0.09, 0.085), (0.48, 0.46, 0.43), dist=0.45, n_scale=32, smudge_scale=2.2, bump_str=0.58, rough_lo=0.72, rough_hi=0.96, metallic=0.0, dust_amt=0.16)
        # Lazy packed pure-code Pillow PBR maps!
        elif name == "gauge_dial_mat":
            m = self._uv_img(name, "gauge_dial", rough=0.42, metal=0.0, coat=0.0, emit=0.09)
        elif name == "plate_npu_mat":
            m = self._uv_img(name, "plate_npu", rough=0.25, metal=0.70, coat=0.38)
        elif name == "plate_gbx_mat":
            m = self._uv_img(name, "plate_gbx", rough=0.25, metal=0.70, coat=0.38)
        elif name == "brass_ruler_mat":
            m = self._uv_img(name, "brass_ruler", rough=0.22, metal=0.90, coat=0.22)
        elif name == "pcb_silk_mat":
            m = self._uv_img(name, "pcb_silk", rough=0.24, metal=0.18, coat=0.74)
        elif name == "placard_mag_mat":
            m = self._uv_img(name, "placard_mag", rough=0.35, metal=0.05, coat=0.20)
        elif name == "hazard_chevron_mat":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-600, 0)); mp = _n(nt, "ShaderNodeMapping", (-400, 0)); mp.inputs["Scale"].default_value = (1.6, 1.6, 1.6)
            ti = _n(nt, "ShaderNodeTexImage", (-160, 0)); ti.image = self._img("hazard_stripe", "sRGB"); ti.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
            nt.links.new(ti.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.40
        elif name == "skyline_tower_v5":
            # REAL lit dusk skyscraper curtain-wall atlas box-mapped onto background skyline towers!
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = _n(nt, "ShaderNodeMapping", (-480, 0)); mp.inputs["Scale"].default_value = (0.14, 0.14, 0.08)
            ti = _n(nt, "ShaderNodeTexImage", (-200, 140)); ti.image = self._img("skyline_facade", "sRGB"); ti.projection = "BOX"; ti.extension = "REPEAT"
            te = _n(nt, "ShaderNodeTexImage", (-200, -140)); te.image = self._img("skyline_emit", "sRGB"); te.projection = "BOX"; te.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], te.inputs["Vector"])
            nt.links.new(ti.outputs["Color"], b.inputs["Base Color"])
            if "Emission Color" in b.inputs:
                nt.links.new(te.outputs["Color"], b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = 0.95
            b.inputs["Metallic"].default_value = 0.45; b.inputs["Roughness"].default_value = 0.18
        elif name == "stone_paver_v5":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-880, 0)); mp = _n(nt, "ShaderNodeMapping", (-660, 0)); mp.inputs["Scale"].default_value = (0.34, 0.34, 0.34)
            ta = _n(nt, "ShaderNodeTexImage", (-380, 180)); ta.image = self._img("stone_paver_albedo", "sRGB"); ta.projection = "BOX"; ta.extension = "REPEAT"
            tb = _n(nt, "ShaderNodeTexImage", (-380, -80)); tb.image = self._img("stone_paver_bump", "Non-Color"); tb.projection = "BOX"; tb.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], ta.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])
            pud = _n(nt, "ShaderNodeTexNoise", (-420, -340)); pud.inputs["Scale"].default_value = 0.38; pud.inputs["Detail"].default_value = 6.0
            nt.links.new(tc.outputs["Object"], pud.inputs["Vector"])
            pr = _n(nt, "ShaderNodeValToRGB", (-140, -340))
            pr.color_ramp.elements[0].position = 0.44; pr.color_ramp.elements[0].color = (0.025, 0.025, 0.025, 1)
            pr.color_ramp.elements[1].position = 0.56; pr.color_ramp.elements[1].color = (0.76, 0.76, 0.76, 1)
            nt.links.new(pud.outputs["Fac"], pr.inputs["Fac"])
            bmp = _n(nt, "ShaderNodeBump", (40, -140)); bmp.inputs["Strength"].default_value = 0.42; bmp.inputs["Distance"].default_value = 0.018
            nt.links.new(tb.outputs["Color"], bmp.inputs["Height"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"]); nt.links.new(pr.outputs["Color"], b.inputs["Roughness"])
            nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
        elif name == "oak_bark_v5":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-800, 0)); mp = _n(nt, "ShaderNodeMapping", (-580, 0)); mp.inputs["Scale"].default_value = (1.6, 1.6, 0.85)
            ta = _n(nt, "ShaderNodeTexImage", (-300, 160)); ta.image = self._img("oak_bark_albedo", "sRGB"); ta.projection = "BOX"; ta.extension = "REPEAT"
            tb = _n(nt, "ShaderNodeTexImage", (-300, -140)); tb.image = self._img("oak_bark_bump", "Non-Color"); tb.projection = "BOX"; tb.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], ta.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])
            bmp = _n(nt, "ShaderNodeBump", (40, -140)); bmp.inputs["Strength"].default_value = 0.95; bmp.inputs["Distance"].default_value = 0.035
            nt.links.new(tb.outputs["Color"], bmp.inputs["Height"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
            b.inputs["Roughness"].default_value = 0.92
        elif name == "forest_floor_v5":
            # Distance + Noise organic moss ring around root flare tapering into dark humus & leaf litter!
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-1020, 0))
            ln = _n(nt, "ShaderNodeVectorMath", (-760, 260)); ln.operation = "LENGTH"
            nt.links.new(tc.outputs["Object"], ln.inputs[0])
            ns = _n(nt, "ShaderNodeTexNoise", (-760, 0)); ns.inputs["Scale"].default_value = 1.8; ns.inputs["Detail"].default_value = 8.0
            nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
            fine = _n(nt, "ShaderNodeTexNoise", (-760, -240)); fine.inputs["Scale"].default_value = 26.0; fine.inputs["Detail"].default_value = 10.0
            nt.links.new(tc.outputs["Object"], fine.inputs["Vector"])
            sub = _n(nt, "ShaderNodeMath", (-500, 140)); sub.operation = "MULTIPLY_ADD"; sub.inputs[1].default_value = 1.65
            nt.links.new(ns.outputs["Fac"], sub.inputs[0]); nt.links.new(ln.outputs["Value"], sub.inputs[2])
            mr = _n(nt, "ShaderNodeMapRange", (-280, 140)); mr.clamp = True; mr.inputs["From Min"].default_value = 1.6; mr.inputs["From Max"].default_value = 3.8
            nt.links.new(sub.outputs["Value"], mr.inputs["Value"])
            mx = _n(nt, "ShaderNodeMix", (0, 140)); mx.data_type = "RGBA"
            mx.inputs["A"].default_value = (0.048, 0.115, 0.025, 1.0)  # lush root-flare moss
            mx.inputs["B"].default_value = (0.075, 0.048, 0.028, 1.0)  # rich damp woodland humus
            nt.links.new(mr.outputs["Result"], mx.inputs["Factor"])
            nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
            bmp = _n(nt, "ShaderNodeBump", (20, -200)); bmp.inputs["Strength"].default_value = 0.65; bmp.inputs["Distance"].default_value = 0.025
            nt.links.new(fine.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
            b.inputs["Roughness"].default_value = 0.90
        elif name == "granite_starrett_v5":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = _n(nt, "ShaderNodeMapping", (-480, 0)); mp.inputs["Scale"].default_value = (0.85, 0.85, 0.85)
            ti = _n(nt, "ShaderNodeTexImage", (-220, 120)); ti.image = self._img("granite_speckle", "sRGB"); ti.projection = "BOX"; ti.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
            nt.links.new(ti.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = 0.11; b.inputs["Metallic"].default_value = 0.05
            if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = 0.65; b.inputs["Coat Roughness"].default_value = 0.04
        elif name == "braid_hose_v5":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = _n(nt, "ShaderNodeMapping", (-480, 0)); mp.inputs["Scale"].default_value = (12.0, 12.0, 12.0)
            tb = _n(nt, "ShaderNodeTexImage", (-220, -100)); tb.image = self._img("braid_weave", "Non-Color"); tb.projection = "BOX"; tb.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])
            bmp = _n(nt, "ShaderNodeBump", (40, -100)); bmp.inputs["Strength"].default_value = 0.45; bmp.inputs["Distance"].default_value = 0.008
            nt.links.new(tb.outputs["Color"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
            b.inputs["Base Color"].default_value = (0.34, 0.36, 0.40, 1.0); b.inputs["Metallic"].default_value = 0.90; b.inputs["Roughness"].default_value = 0.34
        elif name == "braid_fiber_dark":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = _n(nt, "ShaderNodeMapping", (-480, 0)); mp.inputs["Scale"].default_value = (18.0, 18.0, 18.0)
            tb = _n(nt, "ShaderNodeTexImage", (-220, -100)); tb.image = self._img("braid_weave", "Non-Color"); tb.projection = "BOX"; tb.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])
            bmp = _n(nt, "ShaderNodeBump", (40, -100)); bmp.inputs["Strength"].default_value = 0.48; bmp.inputs["Distance"].default_value = 0.006
            nt.links.new(tb.outputs["Color"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
            b.inputs["Base Color"].default_value = (0.045, 0.052, 0.068, 1.0); b.inputs["Roughness"].default_value = 0.72
        elif name == "cleanroom_wall_v5":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = _n(nt, "ShaderNodeMapping", (-480, 0)); mp.inputs["Scale"].default_value = (0.14, 0.14, 0.14)
            ti = _n(nt, "ShaderNodeTexImage", (-200, 80)); ti.image = self._img("cleanroom_wall", "sRGB"); ti.projection = "BOX"; ti.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
            nt.links.new(ti.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.46; b.inputs["Metallic"].default_value = 0.35
        elif name == "breadboard_stage":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-980, 0))
            vr = _n(nt, "ShaderNodeTexVoronoi", (-700, 0)); vr.feature = "F1"; vr.inputs["Scale"].default_value = 9.0; vr.inputs["Randomness"].default_value = 0.0
            nt.links.new(tc.outputs["Object"], vr.inputs["Vector"])
            rp = _n(nt, "ShaderNodeValToRGB", (-440, 120))
            rp.color_ramp.elements[0].position = 0.11; rp.color_ramp.elements[0].color = (0.006, 0.008, 0.012, 1)
            rp.color_ramp.elements[1].position = 0.15; rp.color_ramp.elements[1].color = (0.062, 0.072, 0.094, 1)
            nt.links.new(vr.outputs["Distance"], rp.inputs["Fac"])
            bmp = _n(nt, "ShaderNodeBump", (-120, -180)); bmp.inputs["Strength"].default_value = 0.54; bmp.inputs["Distance"].default_value = 0.02
            nt.links.new(rp.outputs["Color"], bmp.inputs["Height"])
            nt.links.new(rp.outputs["Color"], b.inputs["Base Color"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
            b.inputs["Metallic"].default_value = 0.72; b.inputs["Roughness"].default_value = 0.30
        elif name == "cleanroom_floor_tile":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-980, 0))
            br = _n(nt, "ShaderNodeTexBrick", (-700, 60))
            br.inputs["Scale"].default_value = 2.6; br.inputs["Mortar Size"].default_value = 0.020; br.inputs["Mortar Smooth"].default_value = 0.2
            br.inputs["Row Height"].default_value = 0.5; br.inputs["Brick Width"].default_value = 0.5
            br.inputs["Color1"].default_value = (0.072, 0.088, 0.110, 1); br.inputs["Color2"].default_value = (0.056, 0.068, 0.088, 1)
            br.inputs["Mortar"].default_value = (0.010, 0.014, 0.018, 1)
            nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
            ns = _n(nt, "ShaderNodeTexNoise", (-700, -180)); ns.inputs["Scale"].default_value = 8.5; ns.inputs["Detail"].default_value = 6.0
            nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
            rmp = _n(nt, "ShaderNodeMapRange", (-360, -180)); rmp.inputs["To Min"].default_value = 0.10; rmp.inputs["To Max"].default_value = 0.32
            nt.links.new(ns.outputs["Fac"], rmp.inputs["Value"])
            bmp = _n(nt, "ShaderNodeBump", (-80, -240)); bmp.inputs["Strength"].default_value = 0.30; bmp.inputs["Distance"].default_value = 0.01
            nt.links.new(br.outputs["Fac"], bmp.inputs["Height"])
            nt.links.new(br.outputs["Color"], b.inputs["Base Color"]); nt.links.new(rmp.outputs["Result"], b.inputs["Roughness"])
            nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"]); b.inputs["Metallic"].default_value = 0.46
        elif name in ("leaf_deep", "leaf_mid", "leaf_sun", "leaf_olive", "leaf_dry", "grass_blade", "fern_frond"):
            cfg = {
                "leaf_deep": ((0.060, 0.185, 0.038), (0.020, 0.075, 0.012), 0.32),
                "leaf_mid": ((0.112, 0.270, 0.054), (0.044, 0.135, 0.020), 0.36),
                "leaf_sun": ((0.220, 0.380, 0.074), (0.095, 0.205, 0.032), 0.45),
                "leaf_olive": ((0.165, 0.245, 0.058), (0.062, 0.112, 0.020), 0.34),
                "leaf_dry": ((0.30, 0.16, 0.058), (0.11, 0.058, 0.018), 0.10),
                "grass_blade": ((0.115, 0.255, 0.048), (0.038, 0.105, 0.016), 0.34),
                "fern_frond": ((0.090, 0.235, 0.045), (0.030, 0.100, 0.016), 0.38),
            }[name]
            nt, b, m = self._base(name)
            _wear_ao_metal(nt, b, cfg[0], cfg[1], cfg[0], dist=0.22, n_scale=28, smudge_scale=4.0, bump_str=0.14, rough_lo=0.24, rough_hi=0.48, metallic=0.0)
            tc_v = _n(nt, "ShaderNodeTexCoord", (-920, -520))
            wv_v = _n(nt, "ShaderNodeTexWave", (-680, -520)); wv_v.wave_type = "BANDS"; wv_v.bands_direction = "DIAGONAL"; wv_v.inputs["Scale"].default_value = 38.0
            nt.links.new(tc_v.outputs["Object"], wv_v.inputs["Vector"])
            bv = _n(nt, "ShaderNodeBump", (150, -340)); bv.inputs["Strength"].default_value = 0.22; bv.inputs["Distance"].default_value = 0.008
            nt.links.new(wv_v.outputs["Fac"], bv.inputs["Height"])
            if b.inputs["Normal"].is_linked: nt.links.new(b.inputs["Normal"].links[0].from_socket, bv.inputs["Normal"])
            nt.links.new(bv.outputs["Normal"], b.inputs["Normal"])
            if "Subsurface Weight" in b.inputs:
                b.inputs["Subsurface Weight"].default_value = cfg[2]
                b.inputs["Subsurface Radius"].default_value = (0.45, 0.95, 0.16)
                b.inputs["Subsurface Scale"].default_value = 0.08
        elif name == "glass_arch_v5":
            nt, b, m = self._base(name)
            tc = _n(nt, "ShaderNodeTexCoord", (-680, -200))
            ns = _n(nt, "ShaderNodeTexNoise", (-440, -200)); ns.inputs["Scale"].default_value = 2.0; ns.inputs["Detail"].default_value = 1.5
            nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
            bmp = _n(nt, "ShaderNodeBump", (-120, -200)); bmp.inputs["Strength"].default_value = 0.028; bmp.inputs["Distance"].default_value = 0.02
            nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
            b.inputs["Base Color"].default_value = (0.14, 0.26, 0.40, 1.0); b.inputs["Metallic"].default_value = 0.24; b.inputs["Roughness"].default_value = 0.022
            if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.80
            if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.52
        elif name == "glass_clear_v5":
            nt, b, m = self._base(name)
            b.inputs["Base Color"].default_value = (0.84, 0.93, 0.99, 1.0); b.inputs["Roughness"].default_value = 0.018
            if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.92
            if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.50
        elif name == "oil_amber":
            nt, b, m = self._base(name)
            b.inputs["Base Color"].default_value = (0.88, 0.44, 0.05, 1.0); b.inputs["Roughness"].default_value = 0.03
            if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.84
            if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.47
        elif name in ("office_warm_v5", "office_amber_dim", "office_cool_v5", "led_amber_v5", "led_cyan_v5", "led_green_v5", "led_red_v5", "lab_ctrl_glow"):
            rgb, st = {
                "office_warm_v5": ((1.0, 0.76, 0.44), 4.0),
                "office_amber_dim": ((0.95, 0.60, 0.26), 1.5),
                "office_cool_v5": ((0.68, 0.86, 1.0), 2.5),
                "led_amber_v5": ((1.0, 0.54, 0.10), 9.5),
                "led_cyan_v5": ((0.18, 0.92, 1.0), 8.5),
                "led_green_v5": ((0.14, 0.96, 0.36), 8.8),
                "led_red_v5": ((1.0, 0.09, 0.05), 12.0),
                "lab_ctrl_glow": ((0.38, 0.68, 1.0), 3.4),
            }[name]
            nt, b, m = self._base(name)
            b.inputs["Base Color"].default_value = (*rgb, 1.0)
            if "Emission Color" in b.inputs:
                b.inputs["Emission Color"].default_value = (*rgb, 1.0); b.inputs["Emission Strength"].default_value = st
        elif name == "plasma_core_v5":
            m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
            out = _n(nt, "ShaderNodeOutputMaterial", (680, 0))
            lw = _n(nt, "ShaderNodeLayerWeight", (-360, 140)); lw.inputs["Blend"].default_value = 0.52
            ns = _n(nt, "ShaderNodeTexNoise", (-360, -140)); ns.inputs["Scale"].default_value = 12.0; ns.inputs["Detail"].default_value = 9.0
            mx = _n(nt, "ShaderNodeMath", (-120, 0)); mx.operation = "MULTIPLY_ADD"; mx.inputs[1].default_value = 0.62
            nt.links.new(ns.outputs["Fac"], mx.inputs[0]); nt.links.new(lw.outputs["Facing"], mx.inputs[2])
            rp = _n(nt, "ShaderNodeValToRGB", (100, 0))
            rp.color_ramp.elements[0].position = 0.22; rp.color_ramp.elements[0].color = (0.98, 0.20, 0.06, 1)
            rp.color_ramp.elements.new(0.54).color = (1.0, 0.66, 0.16, 1)
            rp.color_ramp.elements[2].position = 0.85; rp.color_ramp.elements[2].color = (1.0, 0.98, 0.90, 1)
            nt.links.new(mx.outputs["Value"], rp.inputs["Fac"])
            em = _n(nt, "ShaderNodeEmission", (400, 0)); em.inputs["Strength"].default_value = 14.0
            nt.links.new(rp.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
            self.cache[name] = m
        elif name == "plasma_halo_v5":
            m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
            out = _n(nt, "ShaderNodeOutputMaterial", (680, 0))
            tr = _n(nt, "ShaderNodeBsdfTransparent", (180, 120))
            em = _n(nt, "ShaderNodeEmission", (180, -80)); em.inputs["Color"].default_value = (1.0, 0.24, 0.18, 1); em.inputs["Strength"].default_value = 5.0
            lw = _n(nt, "ShaderNodeLayerWeight", (-260, 0)); lw.inputs["Blend"].default_value = 0.34
            ns = _n(nt, "ShaderNodeTexNoise", (-260, -180)); ns.inputs["Scale"].default_value = 8.5; ns.inputs["Detail"].default_value = 7.0
            ml = _n(nt, "ShaderNodeMath", (-20, -40)); ml.operation = "MULTIPLY"
            nt.links.new(lw.outputs["Fresnel"], ml.inputs[0]); nt.links.new(ns.outputs["Fac"], ml.inputs[1])
            mx = _n(nt, "ShaderNodeMixShader", (420, 0))
            nt.links.new(ml.outputs["Value"], mx.inputs["Fac"])
            nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(em.outputs["Emission"], mx.inputs[2])
            nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
            self.cache[name] = m
        elif name == "horizon_forest":
            nt, b, m = self._base(name)
            b.inputs["Base Color"].default_value = (0.045, 0.095, 0.038, 1.0); b.inputs["Roughness"].default_value = 0.94
        else:
            raise KeyError(f"Unknown v5 material: {name}")
        return self.cache[name]
