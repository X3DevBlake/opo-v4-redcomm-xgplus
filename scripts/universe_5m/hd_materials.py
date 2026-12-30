#!/usr/bin/env python3
"""High-detail procedural PBR materials for Wave 2 (X01-X32 + X00 Mega-City Showcase).

Extends Wave 1 world_materials with molten magma, fusion plasma, iridescent wafer,
patina copper dome, coral polyps, mushroom spotted cap, woven fabric, aurora ribbons,
banded gas giant, icy planet rings, soil strata, and brushed espresso stainless.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "universe_2p5m"))
import world_materials as wm
import bpy


def _set(node, names, val):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = val
            return node.inputs[n]
    return None


def make_hd_materials() -> dict:
    mats = wm.make_world_materials()

    def solid(name, rgba, metallic=0.0, rough=0.45, coat=0.0, trans=0.0, alpha=1.0, emit=None, emit_str=0.0, ior=1.45):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        _set(b, ["Base Color"], rgba)
        _set(b, ["Metallic"], metallic)
        _set(b, ["Roughness"], rough)
        _set(b, ["Coat Weight", "Clearcoat"], coat)
        _set(b, ["Transmission Weight", "Transmission"], trans)
        _set(b, ["Alpha"], alpha)
        _set(b, ["IOR"], ior)
        if emit is not None:
            _set(b, ["Emission Color", "Emission"], emit)
            _set(b, ["Emission Strength"], emit_str)
        mats[name] = m
        return m

    def banded(name, colors, scale=6.0, rough=0.42, metallic=0.0, distort=2.5):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        _set(b, ["Roughness"], rough)
        _set(b, ["Metallic"], metallic)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        wv = nt.nodes.new("ShaderNodeTexWave")
        wv.wave_type = "BANDS"
        wv.bands_direction = "Z"
        wv.inputs["Scale"].default_value = scale
        wv.inputs["Distortion"].default_value = distort
        wv.inputs["Detail"].default_value = 6.0
        cr = nt.nodes.new("ShaderNodeValToRGB")
        elems = cr.color_ramp.elements
        elems[0].position = 0.0
        elems[0].color = colors[0]
        elems[-1].position = 1.0
        elems[-1].color = colors[-1]
        for i, col in enumerate(colors[1:-1], start=1):
            e = elems.new(i / (len(colors) - 1))
            e.color = col
        nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
        nt.links.new(wv.outputs["Fac"], cr.inputs["Fac"])
        nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
        mats[name] = m
        return m

    # Specialty Wave 2 shaders
    solid("plasma_tokamak", (0.85, 0.25, 0.98, 1), rough=0.1, emit=(0.82, 0.28, 1.0, 1), emit_str=7.5)
    solid("lava_molten", (1.0, 0.32, 0.02, 1), rough=0.25, emit=(1.0, 0.30, 0.02, 1), emit_str=6.2)
    solid("lava_hot", (1.0, 0.85, 0.20, 1), rough=0.2, emit=(1.0, 0.78, 0.14, 1), emit_str=9.0)
    solid("basalt_dark", (0.04, 0.042, 0.048, 1), rough=0.86)
    solid("patina_copper", (0.20, 0.56, 0.48, 1), metallic=0.68, rough=0.38)
    solid("travertine", (0.82, 0.77, 0.67, 1), rough=0.62)
    solid("wafer_irid", (0.12, 0.30, 0.54, 1), metallic=0.98, rough=0.06, coat=1.0)
    solid("container_red", (0.62, 0.11, 0.09, 1), metallic=0.22, rough=0.45)
    solid("container_teal", (0.06, 0.38, 0.46, 1), metallic=0.22, rough=0.45)
    solid("container_ochre", (0.76, 0.52, 0.10, 1), metallic=0.22, rough=0.45)
    solid("hull_red", (0.44, 0.06, 0.06, 1), rough=0.58)
    solid("hull_navy", (0.04, 0.09, 0.17, 1), metallic=0.35, rough=0.42)
    solid("piano_ebony", (0.015, 0.016, 0.020, 1), metallic=0.08, rough=0.07, coat=1.0)
    solid("spruce_warm", (0.72, 0.52, 0.30, 1), rough=0.32, coat=0.4)
    solid("coral_pink", (0.90, 0.24, 0.38, 1), rough=0.68)
    solid("coral_orange", (0.94, 0.44, 0.14, 1), rough=0.68)
    solid("coral_cyan", (0.10, 0.72, 0.74, 1), rough=0.62)
    solid("mushroom_red", (0.74, 0.07, 0.08, 1), rough=0.42, coat=0.25)
    solid("mushroom_cream", (0.88, 0.84, 0.75, 1), rough=0.72)
    solid("petal_lotus", (0.94, 0.44, 0.66, 1), rough=0.38, coat=0.18)
    solid("petal_inner", (0.98, 0.76, 0.86, 1), rough=0.36, coat=0.18)
    solid("dna_red", (0.84, 0.16, 0.22, 1), metallic=0.25, rough=0.24, coat=0.6)
    solid("dna_blue", (0.10, 0.42, 0.88, 1), metallic=0.25, rough=0.24, coat=0.6)
    solid("dna_gold", (0.92, 0.70, 0.12, 1), metallic=0.45, rough=0.22, coat=0.6)
    solid("dna_teal", (0.08, 0.74, 0.62, 1), metallic=0.25, rough=0.24, coat=0.6)
    solid("warp_indigo", (0.07, 0.16, 0.38, 1), rough=0.88)
    solid("weft_cream", (0.84, 0.79, 0.68, 1), rough=0.88)
    solid("leather_tan", (0.42, 0.22, 0.09, 1), rough=0.46, coat=0.22)
    solid("led_grow", (0.92, 0.22, 0.78, 1), rough=0.2, emit=(0.95, 0.22, 0.82, 1), emit_str=3.5)
    solid("aurora_green", (0.12, 0.96, 0.56, 1), rough=0.2, alpha=0.62, emit=(0.10, 0.95, 0.52, 1), emit_str=4.5)
    solid("aurora_violet", (0.58, 0.22, 0.98, 1), rough=0.2, alpha=0.52, emit=(0.56, 0.20, 0.98, 1), emit_str=3.8)
    solid("planet_ring", (0.80, 0.74, 0.62, 1), rough=0.55, alpha=0.72, trans=0.35)
    solid("moon_ice", (0.68, 0.72, 0.78, 1), rough=0.82)
    solid("coal_seam", (0.03, 0.032, 0.036, 1), rough=0.68)
    solid("fossil_shell", (0.76, 0.70, 0.56, 1), rough=0.45, coat=0.25)
    solid("tornado_dust", (0.34, 0.35, 0.38, 1), rough=0.92)
    banded(
        "gas_giant",
        [
            (0.76, 0.62, 0.44, 1),
            (0.56, 0.38, 0.24, 1),
            (0.88, 0.80, 0.66, 1),
            (0.68, 0.42, 0.26, 1),
            (0.82, 0.72, 0.56, 1),
            (0.46, 0.34, 0.24, 1),
        ],
        scale=3.8, rough=0.52, distort=1.8,
    )
    solid("whaleskin", (0.09, 0.16, 0.26, 1), rough=0.28, coat=0.45)
    solid("whale_belly", (0.78, 0.82, 0.86, 1), rough=0.40)
    solid("espresso_chrome", (0.78, 0.80, 0.83, 1), metallic=0.98, rough=0.10)
    return mats
