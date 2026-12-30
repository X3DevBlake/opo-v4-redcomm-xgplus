#!/usr/bin/env python3
"""Builds the 19 newly discovered live-Drive `New opo cad` product/generation folders
missing from the older 110-folder catalog snapshot, bringing the collection to 129 / 129 (100% live Drive).

Exports compact v5+ Cinema .blend assets + renders ALL 19 into a 4x5 contact sheet
+ combines with the 110 existing .blend assets into NEW_OPO_CAD_ALL_129_V5P_BLENDS.zip.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import time
import zipfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent.parent
OUT110 = REPO / "media" / "new_opo_cad_110_v5p"
OUT = REPO / "media" / "new_opo_cad_129_v5p"
BLEND_DIR = OUT / "blend"
RAW_DIR = OUT / "raw"

sys.path.insert(0, str(REPO / "scripts" / "world_5m"))
import build_new_opo_cad_110_v5p as b110
import cinema_materials_v5 as cm
import v5p_materials as vp

EXTRA_19 = [
    "OPO-BAND-05_Gen1_sEMG_NeuralWristband",
    "OPO-BIO-01_Gen1_NonClinical_BioSensor_ConceptPod",
    "OPO-FAN-01_Gen1_Bladeless_AirPurifierTower",
    "OPO-GLASS-05_Gen2_DisplaySunglasses_Band05",
    "OPO-MAR-DSC-09",
    "OPO-MAR-MTH-10",
    "OPO-MAR-ORB-08",
    "OPO-MAR-TRI-07",
    "OPO-MESH-01_Gen1_WiFi7_TriBand_MeshRouter",
    "OPO-MOB-CAR-04_Tier2_TriDomain",
    "OPO-MOB-SUV-07",
    "OPO-MOB-TRK-06",
    "OPO-SPK-01_Gen1_Reference_SmartSpeaker_Monolith",
    "OPO-VAC-01_Gen1_LiDAR_RoboticVacuum_Dock",
    "OPO-WASH-01_Gen1_HeatPump_WasherDryer_Monolith",
    "SEC-00038_v01_MRAM_ReRAM_NVM",
    "SEC-21713_v01_Polarizing_Beam_Splitter",
    "SEC-30929_v01_HVAC_Roofline_Inverter_Pod",
    "SEC-49189_v01_Cleanroom_ESD_Filter_Hood",
]


def _box(*a, **kw): return b110._box(*a, **kw)
def _cyl(*a, **kw): return b110._cyl(*a, **kw)
def _ring(*a, **kw): return b110._ring(*a, **kw)
def _sphere(*a, **kw): return b110._sphere(*a, **kw)
def _rod(*a, **kw): return b110._rod(*a, **kw)
def _tube(*a, **kw): return b110._tube(*a, **kw)
def _uv_quad(*a, **kw): return b110._uv_quad(*a, **kw)
def _vhull(*a, **kw): return b110._vhull(*a, **kw)
def _loft_car(*a, **kw): return b110._loft_car(*a, **kw)
def _loft_canopy(*a, **kw): return b110._loft_canopy(*a, **kw)


def _build_extra(folder: str, mats, col):
    fl = folder.lower()
    if "mar-tri" in fl or "mar-mth" in fl:
        _box("Stage", 90.0, 90.0, 0.12, (0, 0, -0.06), mats["water_ripple_v5p"], col, sharp=False)
        _box("SeaBed", 90.0, 90.0, 0.20, (0, 0, -0.35), mats["anodized_navy_v5"], col, sharp=False)
    elif "mob-" in fl:
        _box("Stage", 90.0, 90.0, 0.12, (0, 0, -0.06), mats["asphalt_wet"], col, sharp=False)
    else:
        _box("Stage", 90.0, 90.0, 0.12, (0, 0, -0.06), mats["breadboard_stage"], col, sharp=False)

    # 1) sEMG Neural Wristband
    if folder.startswith("OPO-BAND-05"):
        pts = [(0.68 * math.cos(t), 0.56 * math.sin(t), 0.56) for t in [math.tau * i / 36 for i in range(36)]]
        _tube("Band", pts, 0.11, mats["stealth_matte_v5p"], col, segs=18, closed=True)
        _box("SensorPod", 0.58, 0.24, 0.28, (0, -0.58, 0.56), mats["titanium_v5"], col, bevel=0.05)
        _box("LedStrip", 0.34, 0.025, 0.032, (0, -0.71, 0.56), mats["led_cyan_v5"], col)
        for i in range(8):
            a = i * math.tau / 8
            _cyl(f"Elec_{i}", 0.048, 0.06, (0.56 * math.cos(a), 0.44 * math.sin(a), 0.56), mats["gold_pad"], col, rot=(math.pi / 2, 0, a - math.pi / 2), segs=20)
        return ((1.85, -2.55, 1.48), (0, 0, 0.54), 48.0)

    # 2) Non-Clinical BioSensor Concept Pod
    if folder.startswith("OPO-BIO-01"):
        _cyl("Dock", 0.72, 0.16, (0, 0, 0.08), mats["anodized_navy_v5"], col, segs=44, bevel=0.025)
        _ring("DockGlow", 0.62, 0.58, 0.028, (0, 0, 0.17), mats["led_cyan_v5"], col, segs=44)
        _sphere("PodBody", 0.48, (0, 0, 0.52), mats["ceramic_white_v5p"], col, segs=36, rings=24)
        _ring("OptRing", 0.28, 0.21, 0.08, (0, -0.44, 0.56), mats["titanium_v5"], col, rot=(math.pi / 2, 0, 0), segs=36)
        _cyl("Sapphire", 0.21, 0.04, (0, -0.46, 0.56), mats["lens_coated_v5p"], col, rot=(math.pi / 2, 0, 0), segs=32, sharp=False)
        return ((2.1, -2.9, 1.35), (0, 0, 0.48), 46.0)

    # 3) Bladeless Air Purifier Tower
    if folder.startswith("OPO-FAN-01"):
        _cyl("HEPA", 0.56, 0.92, (0, 0, 0.46), mats["ceramic_white_v5p"], col, segs=44, bevel=0.04)
        for i in range(18):
            a = i * math.tau / 18
            _box(f"Vent_{i}", 0.025, 0.06, 0.62, (0.555 * math.cos(a), 0.555 * math.sin(a), 0.46), mats["gunmetal_v5"], col, rot=(0, 0, a))
        _ring("BaseGlow", 0.57, 0.54, 0.025, (0, 0, 0.92), mats["led_cyan_v5"], col, segs=44)
        # Tall open stadium air amplifier loop
        loop = []
        for i in range(32):
            t = i * math.tau / 32
            loop.append((0.46 * math.cos(t), 0.0, 1.88 + 0.92 * math.sin(t)))
        _tube("AirLoop", loop, 0.135, mats["brushed_alu_v5p"], col, segs=22, closed=True)
        _uv_quad("Status", 0.34, 0.18, (0, -0.575, 0.72), mats["oled_screen_v5p"], col)
        return ((3.1, -4.6, 2.05), (0, 0, 1.48), 44.0)

    # 4) Waveguide Display Sunglasses (Band05 paired)
    if folder.startswith("OPO-GLASS-05"):
        for sx in (-0.42, 0.42):
            _ring(f"Frame_{sx}", 0.30, 0.255, 0.065, (sx, -0.45, 0.56), mats["carbon_weave_v5p"], col, rot=(math.pi / 2, 0, 0), segs=36)
            _cyl(f"Lens_{sx}", 0.258, 0.02, (sx, -0.45, 0.56), mats["lens_coated_v5p"], col, rot=(math.pi / 2, 0, 0), segs=32, sharp=False)
            _tube(f"Temple_{sx}", [(sx * 1.66, -0.42, 0.58), (sx * 1.72, 0.15, 0.56), (sx * 1.62, 0.72, 0.48), (sx * 1.48, 0.98, 0.36)], 0.032, mats["titanium_v5"], col, segs=12)
        _rod("Bridge", (-0.16, -0.45, 0.62), (0.16, -0.45, 0.62), 0.026, 0.026, mats["titanium_v5"], col)
        _box("WaveguideLed", 0.14, 0.02, 0.018, (0.64, -0.49, 0.72), mats["led_cyan_v5"], col)
        return ((2.1, -3.0, 1.25), (0, 0.08, 0.54), 48.0)

    # 5) Disc Aero-Hydro Craft (OPO-MAR-DSC-09)
    if folder.startswith("OPO-MAR-DSC-09"):
        _cyl("Disc", 1.85, 0.34, (0, 0, 0.46), mats["titanium_v5"], col, r_top=1.35, segs=48, bevel=0.06)
        _cyl("UnderDisc", 1.75, 0.22, (0, 0, 0.22), mats["carbon_weave_v5p"], col, r_top=1.82, segs=48)
        _ring("RimGlow", 1.88, 1.78, 0.045, (0, 0, 0.36), mats["led_cyan_v5"], col, segs=48)
        _sphere("Canopy", 0.72, (0, -0.10, 0.62), mats["lens_coated_v5p"], col, segs=36, rings=20)
        for i in range(6):
            a = i * math.tau / 6
            _ring(f"Jet_{i}", 0.22, 0.15, 0.16, (1.42 * math.cos(a), 1.42 * math.sin(a), 0.30), mats["chrome_mirror"], col, segs=20)
        return ((4.6, -5.8, 2.35), (0, 0, 0.55), 38.0)

    # 6) Marine Mothership Catamaran (OPO-MAR-MTH-10)
    if folder.startswith("OPO-MAR-MTH-10"):
        for sx in (-1.15, 1.15):
            _vhull(f"Hull_{sx}", 5.6, 0.78, 0.78, (sx, 0, 0.02), mats["paint_ocean_blue"], col)
        _box("FlightDeck", 2.95, 4.65, 0.18, (0, 0.25, 0.78), mats["gunmetal_v5"], col, bevel=0.03)
        _box("Bridge", 1.75, 1.65, 0.78, (0, 0.55, 1.24), mats["ceramic_white_v5p"], col, bevel=0.06)
        _box("BridgeGlass", 1.62, 0.85, 0.28, (0, 0.02, 1.38), mats["glass_arch_v5"], col, rot=(math.radians(-18), 0, 0), sharp=False)
        _cyl("Mast", 0.06, 1.15, (0, 0.85, 2.18), mats["titanium_v5"], col)
        _box("Radar", 0.92, 0.16, 0.08, (0, 0.85, 2.68), mats["ceramic_white_v5p"], col)
        _ring("Helipad", 0.68, 0.60, 0.025, (0, -1.15, 0.89), mats["safety_yellow"], col, segs=36)
        return ((5.8, -7.2, 3.15), (0, 0.05, 0.92), 38.0)

    # 7) Aerial / Wingless Aerospace R&D Concept — Orb (OPO-MAR-ORB-08; NOT subsea-only)
    if folder.startswith("OPO-MAR-ORB-08"):
        _cyl("Fuselage", 0.62, 4.6, (0, 0, 0.82), mats["ceramic_white_v5p"], col, r_top=0.14, rot=(math.pi / 2, 0, 0), segs=36, bevel=0.04)
        _box("HeatBelly", 0.96, 3.25, 0.16, (0, 0.62, 0.42), mats["stealth_matte_v5p"], col, bevel=0.05)
        for sx in (-1, 1):
            _box(f"DeltaW_{sx}", 1.95, 2.15, 0.10, (sx * 1.18, 0.72, 0.56), mats["ceramic_white_v5p"], col, bevel=0.025, rot=(0, 0, sx * math.radians(28)))
            _box(f"Tail_{sx}", 0.08, 0.95, 0.88, (sx * 1.55, 1.85, 1.02), mats["stealth_matte_v5p"], col, bevel=0.02, rot=(math.radians(-18), sx * 0.28, 0))
            _cyl(f"Noz_{sx}", 0.24, 0.34, (sx * 0.32, 2.38, 0.72), mats["inconel_heat_v5"], col, r_top=0.14, rot=(math.pi / 2, 0, 0), segs=24)
        _box("Cockpit", 0.62, 0.98, 0.28, (0, -0.82, 1.16), mats["lens_coated_v5p"], col, bevel=0.10, rot=(math.radians(-16), 0, 0), sharp=False)
        return ((5.2, -6.4, 2.65), (0, 0.2, 0.82), 38.0)

    # 8) Trimaran Racing Vessel (OPO-MAR-TRI-07)
    if folder.startswith("OPO-MAR-TRI-07"):
        _vhull("MainHull", 5.2, 0.96, 0.76, (0, 0, 0.02), mats["paint_ocean_blue"], col)
        for sx in (-1.45, 1.45):
            _vhull(f"Ama_{sx}", 4.1, 0.38, 0.52, (sx, 0.22, 0.02), mats["ceramic_white_v5p"], col)
            for by in (-0.75, 0.85):
                _rod(f"Beam_{sx}_{by}", (0, by, 0.72), (sx, by, 0.50), 0.068, 0.055, mats["carbon_weave_v5p"], col)
        _box("Deck", 0.82, 2.85, 0.06, (0, 0.25, 0.74), mats["wood_walnut_v5p"], col, bevel=0.015)
        _box("Windshield", 0.86, 0.05, 0.44, (0, -0.35, 1.04), mats["glass_arch_v5"], col, rot=(math.radians(-42), 0, 0), sharp=False)
        _tube("WingMast", [(0, 0.65, 0.76), (0, 0.72, 2.15)], 0.055, mats["carbon_weave_v5p"], col, segs=12)
        return ((5.2, -6.5, 2.55), (0, 0.05, 0.78), 38.0)

    # 9) WiFi-7 Tri-Band Mesh Router
    if folder.startswith("OPO-MESH-01"):
        _box("Monolith", 0.92, 0.92, 1.56, (0, 0, 0.78), mats["ceramic_white_v5p"], col, bevel=0.14, segs=4)
        for zi in range(8):
            _box(f"Louver_{zi}", 0.95, 0.95, 0.022, (0, 0, 0.22 + zi * 0.055), mats["gunmetal_v5"], col, bevel=0.005)
        _ring("TopHalo", 0.34, 0.28, 0.032, (0, 0, 1.58), mats["led_cyan_v5"], col, segs=36)
        _uv_quad("NamePlate", 0.44, 0.22, (0, -0.468, 1.08), mats["opo_nameplate_v5p"], col)
        return ((2.5, -3.4, 1.65), (0, 0, 0.78), 46.0)

    # 10) Tri-Domain Aero Car (Tier 2)
    if folder.startswith("OPO-MOB-CAR-04_Tier2"):
        _loft_car("AeroBody", mats["anodized_navy_v5"], col)
        _loft_canopy("GlassCanopy", mats["glass_arch_v5"], col)
        for sx in (-1.22, 1.22):
            for sy in (-1.42, 1.42):
                _ring(f"HoverDuct_{sx}_{sy}", 0.44, 0.32, 0.22, (sx, sy, 0.42), mats["carbon_weave_v5p"], col, segs=32)
                _ring(f"HoverGlow_{sx}_{sy}", 0.33, 0.29, 0.04, (sx, sy, 0.32), mats["led_cyan_v5"], col, segs=32)
        _box("RearWing", 2.38, 0.42, 0.05, (0, 2.24, 1.22), mats["carbon_weave_v5p"], col, rot=(math.radians(-6), 0, 0))
        return ((4.8, -5.9, 2.15), (0, -0.05, 0.68), 40.0)

    # 11) Electric Adventure SUV & Utility Truck
    if folder.startswith(("OPO-MOB-SUV-07", "OPO-MOB-TRK-06")):
        is_suv = folder.startswith("OPO-MOB-SUV")
        _box("Body", 2.08, 4.92 if not is_suv else 4.78, 0.84, (0, 0, 0.84), mats["anodized_navy_v5"] if is_suv else mats["titanium_v5"], col, bevel=0.14, segs=3)
        # Sleek raked greenhouse trapezoid (bmesh loft)
        bm = bmesh.new()
        st = (
            [(-1.26, 0.92, 1.18), (-0.54, 0.82, 1.84), (1.88, 0.80, 1.82), (2.22, 0.90, 1.18)]
            if is_suv else
            [(-1.42, 0.92, 1.18), (-0.68, 0.82, 1.84), (0.38, 0.82, 1.82), (0.62, 0.92, 1.18)]
        )
        rings = []
        for y, hw, zt in st:
            rings.append([bm.verts.new(p) for p in ((0, y, 1.14), (hw, y, 1.16), (hw * 0.88, y, zt), (0, y, zt + 0.02), (-hw * 0.88, y, zt), (-hw, y, 1.16))])
        m = len(rings[0])
        for i in range(len(rings) - 1):
            for k in range(m):
                kn = (k + 1) % m; bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
        bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.05, segments=2, affect="EDGES", clamp_overlap=True)
        me = bpy.data.meshes.new("Cab"); bm.to_mesh(me); bm.free()
        co = bpy.data.objects.new("Cab", me); co.data.materials.append(mats["glass_arch_v5"]); col.objects.link(co)
        cm.add_sharp_cad_normals(co, 34.0)
        _box("LightBar", 1.82, 0.06, 0.07, (0, -2.42 if not is_suv else -2.35, 1.06), mats["led_cyan_v5"], col)
        _box("TailBar", 1.86, 0.06, 0.07, (0, 2.44 if not is_suv else 2.38, 1.08), mats["led_red_v5"], col)
        if not is_suv:
            _box("BedFloor", 1.82, 1.98, 0.08, (0, 1.38, 1.18), mats["stealth_matte_v5p"], col)
        for sx in (-1.04, 1.04):
            for sy in (-1.52, 1.52):
                _ring(f"Tire_{sx}_{sy}", 0.46, 0.29, 0.34, (sx, sy, 0.46), mats["rubber_v5"], col, rot=(0, math.pi / 2, 0), segs=40)
                _cyl(f"Rim_{sx}_{sy}", 0.29, 0.32, (sx, sy, 0.46), mats["gunmetal_v5"], col, rot=(0, math.pi / 2, 0), segs=24)
        return ((4.9, -6.2, 2.45), (0, -0.05, 0.98), 40.0)

    # 12) Reference Smart Speaker Monolith
    if folder.startswith("OPO-SPK-01"):
        _box("Tower", 0.86, 0.78, 2.18, (0, 0, 1.09), mats["wood_walnut_v5p"], col, bevel=0.08, segs=3)
        for i, (sz, r) in enumerate(((0.52, 0.28), (1.16, 0.22), (1.68, 0.14))):
            _ring(f"DrvR_{i}", r, r * 0.74, 0.05, (0, -0.40, sz), mats["brass_lathe"], col, rot=(math.pi / 2, 0, 0), segs=36)
            _cyl(f"Cone_{i}", r * 0.74, 0.03, (0, -0.38, sz), mats["carbon_weave_v5p"], col, rot=(math.pi / 2, 0, 0), segs=28)
        _ring("TopRing", 0.28, 0.24, 0.028, (0, 0, 2.20), mats["led_amber_v5"], col, segs=36)
        return ((2.8, -4.1, 1.88), (0, 0, 1.12), 46.0)

    # 13) LiDAR Robotic Vacuum + Auto-Empty Dock
    if folder.startswith("OPO-VAC-01"):
        _cyl("Puck", 0.72, 0.22, (0, -0.58, 0.11), mats["stealth_matte_v5p"], col, segs=44, bevel=0.035)
        _cyl("LiDAR", 0.18, 0.10, (0, -0.58, 0.27), mats["titanium_v5"], col, segs=32, bevel=0.015)
        _ring("PuckGlow", 0.70, 0.66, 0.022, (0, -0.58, 0.23), mats["led_cyan_v5"], col, segs=44)
        _box("DockTower", 0.88, 0.64, 1.48, (0, 0.56, 0.74), mats["ceramic_white_v5p"], col, bevel=0.08, segs=3)
        _box("DockBase", 0.92, 0.98, 0.10, (0, 0.18, 0.05), mats["gunmetal_v5"], col, bevel=0.02)
        return ((2.9, -4.0, 1.65), (0, -0.05, 0.64), 46.0)

    # 14) Heat-Pump Washer-Dryer Monolith
    if folder.startswith("OPO-WASH-01"):
        _box("Cab", 1.38, 1.18, 2.48, (0, 0, 1.24), mats["ceramic_white_v5p"], col, bevel=0.06, segs=3)
        for dz in (0.72, 1.82):
            _ring(f"DoorR_{dz}", 0.44, 0.34, 0.09, (0, -0.60, dz), mats["titanium_v5"], col, rot=(math.pi / 2, 0, 0), segs=40)
            _cyl(f"DrumG_{dz}", 0.34, 0.04, (0, -0.59, dz), mats["glass_arch_v5"], col, rot=(math.pi / 2, 0, 0), segs=36, sharp=False)
        _uv_quad("StripUI", 0.96, 0.18, (0, -0.60, 1.27), mats["oled_screen_v5p"], col)
        return ((3.4, -4.8, 2.05), (0, 0, 1.24), 44.0)

    # 15) SEC-00038 MRAM/ReRAM NVM Die Package
    if folder.startswith("SEC-00038"):
        _box("PCB", 1.68, 1.68, 0.12, (0, 0, 0.06), mats["anodized_navy_v5"], col, bevel=0.02)
        _box("Interposer", 1.18, 1.18, 0.10, (0, 0, 0.17), mats["gold_pad"], col, bevel=0.015)
        _box("Die", 0.72, 0.72, 0.18, (0, 0, 0.31), mats["copper_wound"], col, bevel=0.02)
        for i in range(6):
            t = -0.55 + 1.10 * (i / 5)
            _box(f"PinX_{i}", 0.06, 0.22, 0.04, (t, -0.84, 0.09), mats["gold_pad"], col)
            _box(f"PinY_{i}", 0.22, 0.06, 0.04, (0.84, t, 0.09), mats["gold_pad"], col)
        return ((2.6, -3.2, 1.95), (0, 0, 0.22), 46.0)

    # 16) SEC-21713 Polarizing Beam Splitter Cube
    if folder.startswith("SEC-21713"):
        _cyl("Post", 0.18, 0.72, (0, 0, 0.36), mats["gunmetal_v5"], col, segs=32, bevel=0.015)
        _box("StageM", 1.05, 1.05, 0.14, (0, 0, 0.78), mats["anodized_navy_v5"], col, bevel=0.02)
        _box("Cube", 0.78, 0.78, 0.78, (0, 0, 1.24), mats["glass_clear_v5"], col, bevel=0.015, sharp=False)
        _box("DiagFilm", 1.06, 0.02, 0.76, (0, 0, 1.24), mats["lens_coated_v5p"], col, rot=(0, 0, math.pi / 4), sharp=False)
        return ((2.6, -3.2, 1.95), (0, 0, 1.02), 46.0)

    # 17) SEC-30929 HVAC Roofline Inverter Pod
    if folder.startswith("SEC-30929"):
        _box("Pod", 2.24, 1.38, 1.08, (0, 0, 0.54), mats["titanium_v5"], col, bevel=0.05, segs=3)
        for sx in (-0.52, 0.52):
            _ring(f"Shroud_{sx}", 0.42, 0.34, 0.12, (sx, -0.70, 0.56), mats["gunmetal_v5"], col, rot=(math.pi / 2, 0, 0), segs=36)
            _cyl(f"Hub_{sx}", 0.12, 0.08, (sx, -0.68, 0.56), mats["red_anodized"], col, rot=(math.pi / 2, 0, 0), segs=20)
        _uv_quad("NamePlate", 0.58, 0.28, (0, 0.70, 0.78), mats["opo_nameplate_v5p"], col, rot=(0, 0, math.pi))
        return ((3.4, -4.5, 1.95), (0, 0, 0.56), 44.0)

    # 18) SEC-49189 Cleanroom ESD Filter Hood
    _box("Hood", 2.15, 1.55, 0.88, (0, 0, 0.82), mats["brushed_alu_v5p"], col, bevel=0.04)
    _box("HEPACore", 1.88, 1.28, 0.18, (0, 0, 0.38), mats["ceramic_white_v5p"], col, bevel=0.01)
    for sx in (-0.98, 0.98):
        for sy in (-0.68, 0.68):
            _rod(f"Leg_{sx}_{sy}", (sx, sy, 0), (sx, sy, 0.38), 0.045, 0.045, mats["gunmetal_v5"], col)
    _uv_quad("NamePlate", 0.62, 0.28, (0, -0.785, 0.86), mats["opo_nameplate_v5p"], col)
    return ((3.4, -4.6, 1.95), (0, 0, 0.72), 44.0)


def make_sheet(out_jpg: Path, kb_map: dict[str, float]):
    tw, th = 460, 306
    cols, rows = 4, 5
    pad = 14; hdr_h = 96; cap_h = 38
    W = cols * tw + (cols + 1) * pad
    H = hdr_h + rows * (th + cap_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (10, 14, 22))
    d = ImageDraw.Draw(canvas)
    try:
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
        fc = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
        fm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 11)
    except Exception:
        fb = fs = fc = fm = ImageFont.load_default()
    d.rectangle((0, 0, W, hdr_h), fill=(13, 22, 38))
    d.line((0, hdr_h - 2, W, hdr_h - 2), fill=(62, 186, 232), width=3)
    d.text((pad + 6, 32), "NEW OPO CAD  ·  19 NEW LIVE-DRIVE FOLDERS (COMPLETES 129 / 129)", fill=(238, 245, 255), font=fb, anchor="lm")
    d.text((pad + 6, 68), "All 19 newly discovered live-Drive folders built in v5+ Cinema Blender 4.0.2 CPU  ·  Shared 25-Tex PBR Atlas  ·  Zero image_gen", fill=(142, 188, 224), font=fs, anchor="lm")
    for idx, folder in enumerate(EXTRA_19):
        r, c = divmod(idx, cols)
        x0 = pad + c * (tw + pad); y0 = hdr_h + pad + r * (th + cap_h + pad)
        src = RAW_DIR / f"{folder}.png"
        if src.exists():
            canvas.paste(Image.open(src).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x0, y0))
        d.rectangle((x0, y0, x0 + tw, y0 + th + cap_h), outline=(44, 68, 98), width=2)
        d.rectangle((x0, y0 + th, x0 + tw, y0 + th + cap_h), fill=(15, 23, 36))
        short = folder.split("_Gen")[0].split("_v01")[0]
        d.text((x0 + 8, y0 + th + 19), f"{idx+1:02d}. {short}", fill=(235, 242, 250), font=fc, anchor="lm")
        d.text((x0 + tw - 8, y0 + th + 19), f"{kb_map.get(folder, 0):.1f} KB", fill=(104, 212, 240), font=fm, anchor="rm")
    # Summary card in 20th slot
    x0 = pad + 3 * (tw + pad); y0 = hdr_h + pad + 4 * (th + cap_h + pad)
    d.rectangle((x0, y0, x0 + tw, y0 + th + cap_h), fill=(13, 24, 42), outline=(62, 186, 232), width=2)
    d.text((x0 + tw // 2, y0 + 110), "129 / 129", fill=(94, 242, 198), font=fb, anchor="mm")
    d.text((x0 + tw // 2, y0 + 162), "110 Catalog + 19 Live Drive", fill=(232, 244, 255), font=fs, anchor="mm")
    d.text((x0 + tw // 2, y0 + 206), "100% Complete v5+ Library", fill=(142, 188, 224), font=fc, anchor="mm")
    canvas.save(out_jpg, quality=92, optimize=True)
    print(f"[SHEET-19] {out_jpg} ({out_jpg.stat().st_size/1024:.1f} KB, {W}x{H})", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--render-slice", default="", help="start:end slice of EXTRA_19 to render")
    ap.add_argument("--pack", action="store_true")
    ap.add_argument("--samples", type=int, default=24)
    args = ap.parse_args(argv)

    BLEND_DIR.mkdir(parents=True, exist_ok=True); RAW_DIR.mkdir(parents=True, exist_ok=True)
    if args.render_slice:
        s, e = [int(x) for x in args.render_slice.split(":")]
        for folder in EXTRA_19[s:e]:
            t0 = time.perf_counter()
            b110.clear()
            mats = vp.V5PMaterialLibrary(pack_images=False)
            col = bpy.data.collections.new(folder); bpy.context.scene.collection.children.link(col)
            cam_t = _build_extra(folder, mats, col)
            b110.setup_studio(cam_t, samples=args.samples, rx=540, ry=360)
            bpy.context.scene.render.filepath = str(RAW_DIR / f"{folder}.png")
            bpy.ops.render.render(write_still=True)
            print(f"[EXTRA-RND] {folder} in {time.perf_counter()-t0:.1f}s", flush=True)
        return

    if args.pack:
        rows = json.loads((OUT110 / "new_opo_cad_110_manifest.json").read_text())
        for bp in (OUT110 / "blend").glob("*.blend"):
            shutil.copy2(bp, BLEND_DIR / bp.name)
        extra_rows = json.loads((OUT / "extra_19_manifest.json").read_text())
        kb_map = {r["folder"]: r["blend_kb"] for r in extra_rows}
        sheet_jpg = OUT / "new_opo_cad_extra19_showcase_v5p.jpg"
        make_sheet(sheet_jpg, kb_map)
        all_rows = sorted(rows + extra_rows, key=lambda x: x["folder"])
        for i, r in enumerate(all_rows, 1): r["idx"] = i
        man_p = OUT / "new_opo_cad_129_manifest.json"
        man_p.write_text(json.dumps(all_rows, indent=2), encoding="utf-8")
        blends = sorted(BLEND_DIR.glob("*.blend"))
        assert len(blends) == 129, f"Expected 129 blends, got {len(blends)}"
        zp = OUT / "NEW_OPO_CAD_ALL_129_V5P_BLENDS.zip"
        with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for bp in blends: zf.write(bp, arcname=f"blend/{bp.name}")
            zf.write(man_p, arcname=man_p.name)
            zf.write(sheet_jpg, arcname=sheet_jpg.name)
            s12 = OUT110 / "new_opo_cad_12_heroes_v5p.jpg"
            if s12.exists(): zf.write(s12, arcname=s12.name)
        print(f"[PACK-129] {zp} ({zp.stat().st_size/(1024*1024):.2f} MB, {len(blends)} .blend files)", flush=True)
        return

    extra_rows = []
    t0 = time.perf_counter()
    for i, folder in enumerate(EXTRA_19, 1):
        b110.clear()
        mats = vp.V5PMaterialLibrary(pack_images=False)
        col = bpy.data.collections.new(folder); bpy.context.scene.collection.children.link(col)
        _build_extra(folder, mats, col)
        try:
            col.asset_mark()
            col.asset_data.description = f"New OPO CAD v5+ Cinema (live Drive delta): {folder}"
        except Exception: pass
        bp = BLEND_DIR / f"{folder}_V5P.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(bp), compress=True)
        kb = round(bp.stat().st_size / 1024, 1)
        extra_rows.append({"idx": 110 + i, "folder": folder, "blend_kb": kb, "path": f"media/new_opo_cad_129_v5p/blend/{bp.name}"})
        print(f"[EXTRA-19] {i}/19 {folder} ({kb} KB)", flush=True)
    (OUT / "extra_19_manifest.json").write_text(json.dumps(extra_rows, indent=2), encoding="utf-8")
    print(f"[EXTRA-19] COMPLETE in {time.perf_counter()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
