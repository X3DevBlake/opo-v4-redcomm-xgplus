#!/usr/bin/env python3
"""OPO v5+ Cinema Extended Material Library (Lazy Shared-Atlas).

Adds 3K twill carbon weave, black walnut wood grain, monocrystalline solar cells,
fine brushed anodized aluminum, stealth matte ceramic, arctic white ceramic, leather
earcup grain, water ripples, and OLED glass display shaders on top of cinema_materials_v5.
"""
from __future__ import annotations

from pathlib import Path
import bpy

import cinema_materials_v5 as cm

REPO = Path(__file__).resolve().parent.parent.parent
LIB_TEX = REPO / "media" / "opo_5m_shared_lib_v5p" / "textures"


def build_tex_map(tex_dir: Path = LIB_TEX) -> dict[str, Path]:
    mp = {p.stem: p for p in tex_dir.glob("*.png")}
    aliases = {
        "gauge_dial": "gauge_dial_bar",
        "plate_npu": "plate_npu_s01c",
        "plate_gbx": "plate_gbx_x11b",
        "brass_ruler": "brass_ruler_mm",
        "pcb_silk": "pcb_silkscreen_s01c",
        "hazard_stripe": "hazard_chevron",
        "placard_mag": "placard_stellarator",
        "braid_weave": "braid_weave_bump",
        "cleanroom_wall": "cleanroom_panel",
        "skyline_emit": "skyline_facade_emit",
    }
    for ak, stem in aliases.items():
        if stem in mp:
            mp[ak] = mp[stem]
    return mp


class V5PMaterialLibrary(cm.LazyMaterialLibrary):
    def __init__(self, tex_dir: Path = LIB_TEX, pack_images: bool = False):
        super().__init__(build_tex_map(tex_dir), pack_images=pack_images)

    def __getitem__(self, name: str) -> bpy.types.Material:
        if name in self.cache:
            return self.cache[name]
        if name == "carbon_weave_v5p":
            nt, b, m = self._base(name)
            tc = cm._n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = cm._n(nt, "ShaderNodeMapping", (-480, 0))
            mp.inputs["Scale"].default_value = (4.0, 4.0, 4.0)
            ta = cm._n(nt, "ShaderNodeTexImage", (-220, 140)); ta.image = self._img("carbon_weave", "sRGB"); ta.projection = "BOX"; ta.extension = "REPEAT"
            tb = cm._n(nt, "ShaderNodeTexImage", (-220, -140)); tb.image = self._img("carbon_weave_bump", "Non-Color"); tb.projection = "BOX"; tb.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], ta.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])
            bmp = cm._n(nt, "ShaderNodeBump", (40, -140)); bmp.inputs["Strength"].default_value = 0.30; bmp.inputs["Distance"].default_value = 0.004
            nt.links.new(tb.outputs["Color"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Metallic"].default_value = 0.25; b.inputs["Roughness"].default_value = 0.24
            if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = 0.78; b.inputs["Coat Roughness"].default_value = 0.05
            return m
        if name == "wood_walnut_v5p":
            nt, b, m = self._base(name)
            tc = cm._n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = cm._n(nt, "ShaderNodeMapping", (-480, 0))
            mp.inputs["Scale"].default_value = (1.8, 1.8, 1.8)
            ta = cm._n(nt, "ShaderNodeTexImage", (-220, 80)); ta.image = self._img("wood_walnut", "sRGB"); ta.projection = "BOX"; ta.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], ta.inputs["Vector"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = 0.34
            if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = 0.45; b.inputs["Coat Roughness"].default_value = 0.12
            return m
        if name == "solar_cell_v5p":
            nt, b, m = self._base(name)
            tc = cm._n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = cm._n(nt, "ShaderNodeMapping", (-480, 0))
            mp.inputs["Scale"].default_value = (2.4, 2.4, 2.4)
            ta = cm._n(nt, "ShaderNodeTexImage", (-220, 80)); ta.image = self._img("solar_cell", "sRGB"); ta.projection = "BOX"; ta.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], ta.inputs["Vector"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Metallic"].default_value = 0.65; b.inputs["Roughness"].default_value = 0.14
            if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = 0.85; b.inputs["Coat Roughness"].default_value = 0.04
            return m
        if name == "brushed_alu_v5p":
            nt, b, m = self._base(name)
            tc = cm._n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = cm._n(nt, "ShaderNodeMapping", (-480, 0))
            mp.inputs["Scale"].default_value = (2.0, 2.0, 2.0)
            ta = cm._n(nt, "ShaderNodeTexImage", (-220, 80)); ta.image = self._img("brushed_alu", "sRGB"); ta.projection = "BOX"; ta.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], ta.inputs["Vector"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Metallic"].default_value = 0.96; b.inputs["Roughness"].default_value = 0.22
            if "Anisotropic" in b.inputs: b.inputs["Anisotropic"].default_value = 0.62
            return m
        if name == "ceramic_white_v5p":
            nt, b, m = self._base(name)
            cm._wear_ao_metal(nt, b, (0.88, 0.89, 0.91), (0.64, 0.66, 0.70), (0.97, 0.98, 1.0), n_scale=180, bump_str=0.008, rough_lo=0.06, rough_hi=0.14, metallic=0.0, coat=0.92, bevel_r=0.006)
            return m
        if name == "stealth_matte_v5p":
            nt, b, m = self._base(name)
            cm._wear_ao_metal(nt, b, (0.045, 0.048, 0.056), (0.018, 0.020, 0.024), (0.14, 0.15, 0.18), n_scale=220, bump_str=0.018, rough_lo=0.38, rough_hi=0.58, metallic=0.22, bevel_r=0.006)
            return m
        if name == "leather_dark_v5p":
            nt, b, m = self._base(name)
            cm._wear_ao_metal(nt, b, (0.058, 0.048, 0.044), (0.022, 0.018, 0.016), (0.14, 0.11, 0.095), n_scale=145, bump_str=0.14, rough_lo=0.42, rough_hi=0.68, metallic=0.0, bevel_r=0.004)
            return m
        if name == "paint_aero_red":
            nt, b, m = self._base(name)
            cm._wear_ao_metal(nt, b, (0.68, 0.045, 0.045), (0.30, 0.012, 0.012), (0.96, 0.34, 0.28), n_scale=210, bump_str=0.004, rough_lo=0.06, rough_hi=0.14, metallic=0.68, coat=1.0, bevel_r=0.008)
            return m
        if name == "paint_ocean_blue":
            nt, b, m = self._base(name)
            cm._wear_ao_metal(nt, b, (0.05, 0.18, 0.36), (0.018, 0.075, 0.18), (0.35, 0.60, 0.85), n_scale=210, bump_str=0.004, rough_lo=0.05, rough_hi=0.13, metallic=0.72, coat=1.0, bevel_r=0.008)
            return m
        if name == "lens_coated_v5p":
            nt, b, m = self._base(name)
            b.inputs["Base Color"].default_value = (0.06, 0.22, 0.42, 1.0)
            b.inputs["Metallic"].default_value = 0.38; b.inputs["Roughness"].default_value = 0.015
            if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.84
            if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.62
            if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.01
            return m
        if name == "oled_screen_v5p":
            nt, b, m = self._base(name)
            tc = cm._n(nt, "ShaderNodeTexCoord", (-560, 40))
            ta = cm._n(nt, "ShaderNodeTexImage", (-240, 40)); ta.image = self._img("oled_opo_ui", "sRGB"); ta.extension = "CLIP"
            nt.links.new(tc.outputs["UV"], ta.inputs["Vector"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = 0.03
            if "Emission Color" in b.inputs:
                nt.links.new(ta.outputs["Color"], b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = 1.65
            if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.015
            return m
        if name == "watch_chrono_dial_v5p":
            nt, b, m = self._base(name)
            tc = cm._n(nt, "ShaderNodeTexCoord", (-560, 40))
            ta = cm._n(nt, "ShaderNodeTexImage", (-240, 40)); ta.image = self._img("watch_chrono_dial", "sRGB"); ta.extension = "CLIP"
            nt.links.new(tc.outputs["UV"], ta.inputs["Vector"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Metallic"].default_value = 0.42; b.inputs["Roughness"].default_value = 0.18
            if "Emission Color" in b.inputs:
                nt.links.new(ta.outputs["Color"], b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = 0.18
            return m
        if name == "opo_nameplate_v5p":
            nt, b, m = self._base(name)
            tc = cm._n(nt, "ShaderNodeTexCoord", (-560, 40))
            ta = cm._n(nt, "ShaderNodeTexImage", (-240, 40)); ta.image = self._img("opo_nameplate_v5p", "sRGB"); ta.extension = "CLIP"
            nt.links.new(tc.outputs["UV"], ta.inputs["Vector"])
            nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Metallic"].default_value = 0.85; b.inputs["Roughness"].default_value = 0.24
            return m
        if name == "water_ripple_v5p":
            nt, b, m = self._base(name)
            tc = cm._n(nt, "ShaderNodeTexCoord", (-700, 0)); mp = cm._n(nt, "ShaderNodeMapping", (-480, 0))
            mp.inputs["Scale"].default_value = (1.5, 1.5, 1.5)
            tb = cm._n(nt, "ShaderNodeTexImage", (-220, -100)); tb.image = self._img("water_ripple", "Non-Color"); tb.projection = "BOX"; tb.extension = "REPEAT"
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])
            bmp = cm._n(nt, "ShaderNodeBump", (40, -100)); bmp.inputs["Strength"].default_value = 0.28; bmp.inputs["Distance"].default_value = 0.015
            nt.links.new(tb.outputs["Color"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
            b.inputs["Base Color"].default_value = (0.04, 0.24, 0.36, 1.0); b.inputs["Roughness"].default_value = 0.04
            if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.85
            if "IOR" in b.inputs: b.inputs["IOR"].default_value = 1.333
            return m
        return super().__getitem__(name)
