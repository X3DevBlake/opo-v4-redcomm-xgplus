#!/usr/bin/env python3
"""Extended parametric 3D hardware archetypes for OPO S01-S25 macro-domains.

Zero image_gen: builds crisp beveled industrial-design silhouettes in Blender 4.0
using the shared OPO material palette (bead-blasted Ti-6Al-4V, forged 3K CFRP,
deep Prussian-navy #0B2545, crimson DPST kill-switch, C11000 copper, FKM, optical cyan).
"""
from __future__ import annotations

import math
import bpy


def build_extended_archetype(arch, spec, mats, mode, helpers):
    """Build one of 21 distinct domain archetypes and return (anchors_3d, cam_preset)."""
    make_box = helpers["make_box"]
    make_cyl = helpers["make_cyl"]
    make_annulus = helpers["make_annulus"]
    make_rounded_prism = helpers["make_rounded_prism"]
    make_col = helpers["make_col"]

    g = make_col(f"Arch_{arch}")
    dims = spec["dimensions_mm"]
    cam = ((-3.45, -3.65, 2.05), (0.0, 0.0, 0.55), 50.0)
    anchors = {
        "bbox_w_l": (-1.0, -0.7, 0.0),
        "bbox_w_r": (1.0, -0.7, 0.0),
        "bbox_h_b": (-1.0, -0.7, 0.0),
        "bbox_h_t": (-1.0, -0.7, 1.0),
        "top_cfrp": (0.2, 0.0, 0.8),
        "kill_switch": (0.5, -0.5, 0.35),
        "base_collar": (-0.6, -0.3, 0.1),
        "center": (0.0, 0.0, 0.45),
    }

    if arch == "drone":
        # X-frame forged-carbon recon quadcopter with Ti joints, rotors, skids & gimbal
        make_rounded_prism("Drone_Body", 0.58, 1.12, 0.24, 0.12, 0.52, mats["forged_cfrp"], g, bevel=0.015)
        make_rounded_prism("Drone_Band", 0.61, 0.96, 0.09, 0.13, 0.57, mats["ti_bead"], g, bevel=0.008)
        make_box("Drone_LED", 0.032, 0.52, 0.018, (0, -0.05, 0.768), mats["cyan_optic"], g, bevel=0.004)
        make_cyl("Drone_Kill", 0.048, 0.025, (0, 0.24, 0.768), mats["anodized_crimson"], g, verts=24)
        # Landing skids
        for sx in (-1, 1):
            make_cyl(f"Skid_Rail_{sx}", 0.030, 1.15, (sx * 0.52, 0.0, 0.035), mats["forged_cfrp"], g, rot=(math.pi * 0.5, 0, 0))
            for sy in (-0.34, 0.34):
                make_cyl(f"Skid_Cap_{sx}_{sy}", 0.036, 0.07, (sx * 0.52, sy * 1.65, 0.035), mats["elastomer"], g, rot=(math.pi * 0.5, 0, 0))
                make_cyl(f"Skid_Strut_{sx}_{sy}", 0.022, 0.54, (sx * 0.40, sy, 0.29), mats["forged_cfrp"], g, rot=(0, -0.38 * sx, 0))
        # 4 arms + Ti clamps + brushless motors + twin swept blades
        for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
            ang = math.atan2(sy * 0.85, sx * 0.95)
            mx, my = sx * 0.92, sy * 0.82
            dx, dy = mx - sx * 0.28, my - sy * 0.24
            arm_len = math.hypot(dx, dy)
            cx_arm, cy_arm = sx * 0.28 + dx * 0.5, sy * 0.24 + dy * 0.5
            arm_ang = math.atan2(dy, dx)
            make_cyl(f"Arm_{idx}", 0.036, arm_len, (cx_arm, cy_arm, 0.62), mats["forged_cfrp"], g, rot=(0, math.pi * 0.5, arm_ang))
            make_box(f"Clamp_{idx}", 0.11, 0.11, 0.10, (sx * 0.31, sy * 0.28, 0.62), mats["ti_bead"], g, bevel=0.008)
            make_cyl(f"Motor_{idx}", 0.105, 0.11, (mx, my, 0.68), mats["dark_metal"], g, verts=32)
            make_cyl(f"MotorRing_{idx}", 0.108, 0.025, (mx, my, 0.69), mats["copper"], g, verts=32)
            make_cyl(f"Spinner_{idx}", 0.042, 0.06, (mx, my, 0.76), mats["ti_bright"], g, verts=20)
            p_ang = ang + 0.55 * (1 if idx % 2 == 0 else -1)
            for bi in (-1, 1):
                make_box(f"Prop_{idx}_{bi}", 0.56, 0.075, 0.012, (mx + bi * 0.28 * math.cos(p_ang), my + bi * 0.28 * math.sin(p_ang), 0.755), mats["forged_cfrp"], g, bevel=0.003, rot=(0.14 * bi, 0, p_ang))
        # Underslung 3-axis thermal/EO gimbal payload
        make_box("Gimbal_Yoke", 0.16, 0.12, 0.18, (0.0, -0.34, 0.42), mats["ti_bead"], g, bevel=0.008)
        make_box("Gimbal_Cam", 0.30, 0.22, 0.20, (0.0, -0.38, 0.29), mats["dark_metal"], g, bevel=0.010)
        make_cyl("Gimbal_Lens", 0.078, 0.09, (-0.06, -0.50, 0.29), mats["silicon_die"], g, rot=(math.pi * 0.5, 0, 0))
        make_cyl("Gimbal_LensRing", 0.084, 0.03, (-0.06, -0.49, 0.29), mats["anodized_navy"], g, rot=(math.pi * 0.5, 0, 0))
        cam = ((-2.95, -3.15, 1.85), (0.0, 0.0, 0.48), 44.0)
        anchors.update({"bbox_w_l": (-1.1, -0.9, 0.03), "bbox_w_r": (1.1, -0.9, 0.03), "bbox_h_b": (-1.1, -0.9, 0.0), "bbox_h_t": (-1.1, -0.9, 0.78), "top_cfrp": (0.0, 0.0, 0.77), "kill_switch": (0.0, 0.24, 0.77), "base_collar": (0.52, -0.3, 0.04)})

    elif arch == "trifold_phone":
        # Open Z-fold tri-screen titanium command slate
        pw, pd, ph = 0.66, 1.38, 0.045
        for idx, (ox, oz, ry) in enumerate([(-0.68, 0.14, 0.12), (0.0, 0.10, 0.0), (0.68, 0.14, -0.12)]):
            p_b = make_rounded_prism(f"Tri_Frame_{idx}", pw, pd, ph, 0.05, 0.0, mats["ti_bead"], g, bevel=0.006)
            p_b.location = (ox, 0.0, oz)
            p_b.rotation_euler = (0, ry, 0)
            scr = make_rounded_prism(f"Tri_OLED_{idx}", pw - 0.04, pd - 0.04, 0.012, 0.04, ph - 0.005, mats["silicon_die"], g, bevel=0.002)
            scr.location = (ox, 0.0, oz)
            scr.rotation_euler = (0, ry, 0)
            if idx < 2:
                make_cyl(f"Tri_Hinge_{idx}", 0.028, pd - 0.04, (ox + 0.34, 0.0, oz + 0.02), mats["anodized_navy"], g, rot=(math.pi * 0.5, 0, 0))
        # Subtle glowing cyan UI edge bar + crimson DPST switch on right frame
        make_box("Tri_CyanBar", 0.012, 0.90, 0.012, (0.0, 0.0, 0.155), mats["cyan_optic"], g)
        make_box("Tri_Kill", 0.025, 0.14, 0.022, (1.01, -0.35, 0.19), mats["anodized_crimson"], g, bevel=0.003)
        cam = ((-2.35, -2.55, 1.95), (0.0, 0.0, 0.14), 48.0)
        anchors.update({"bbox_w_l": (-1.01, -0.69, 0.1), "bbox_w_r": (1.01, -0.69, 0.1), "bbox_h_b": (-1.01, -0.69, 0.08), "bbox_h_t": (-1.01, -0.69, 0.20), "top_cfrp": (0.0, 0.0, 0.16), "kill_switch": (1.01, -0.35, 0.19), "base_collar": (-0.34, -0.69, 0.12)})

    elif arch == "laptop":
        # Open Dual-OLED rugged field laptop
        make_rounded_prism("Lap_Base", 1.72, 1.18, 0.075, 0.05, 0.0, mats["ti_bead"], g, bevel=0.008)
        make_rounded_prism("Lap_Deck", 1.56, 0.58, 0.012, 0.02, 0.070, mats["silicon_die"], g, bevel=0.002)
        make_rounded_prism("Lap_Keys", 1.48, 0.42, 0.014, 0.02, 0.072, mats["forged_cfrp"], g, bevel=0.002)
        make_box("Lap_Kill", 0.11, 0.028, 0.028, (0.87, -0.25, 0.04), mats["anodized_crimson"], g, bevel=0.004)
        make_cyl("Lap_Hinge", 0.038, 1.42, (0.0, 0.56, 0.095), mats["anodized_navy"], g, rot=(0, math.pi * 0.5, 0))
        # Tilted OLED lid
        lid = make_rounded_prism("Lap_Lid", 1.72, 1.14, 0.045, 0.05, 0.0, mats["forged_cfrp"], g, bevel=0.007)
        lid.location = (0.0, 0.72, 0.63)
        lid.rotation_euler = (1.32, 0.0, 0.0)
        disp = make_rounded_prism("Lap_Screen", 1.62, 1.02, 0.010, 0.03, 0.040, mats["silicon_die"], g, bevel=0.002)
        disp.location = (0.0, 0.70, 0.63)
        disp.rotation_euler = (1.32, 0.0, 0.0)
        cam = ((-2.95, -3.25, 1.85), (0.0, 0.12, 0.45), 48.0)
        anchors.update({"bbox_w_l": (-0.86, -0.59, 0.0), "bbox_w_r": (0.86, -0.59, 0.0), "bbox_h_b": (-0.86, -0.59, 0.0), "bbox_h_t": (-0.86, 0.72, 1.18), "top_cfrp": (0.0, 0.72, 1.15), "kill_switch": (0.87, -0.25, 0.04), "base_collar": (-0.6, -0.59, 0.04)})

    elif arch == "headset":
        # Planar / XR over-ear pro headset with forged-carbon earcups & elastomer cushions
        for sx in (-1, 1):
            make_cyl(f"Cup_Outer_{sx}", 0.38, 0.16, (sx * 0.58, 0.0, 0.44), mats["forged_cfrp"], g, verts=48, rot=(0, math.pi * 0.5, 0))
            make_cyl(f"Cup_Ring_{sx}", 0.39, 0.05, (sx * 0.54, 0.0, 0.44), mats["ti_bright"], g, verts=48, rot=(0, math.pi * 0.5, 0))
            make_cyl(f"Cup_Pad_{sx}", 0.39, 0.14, (sx * 0.43, 0.0, 0.44), mats["elastomer"], g, verts=48, rot=(0, math.pi * 0.5, 0))
            make_box(f"Yoke_{sx}", 0.05, 0.10, 0.44, (sx * 0.66, 0.0, 0.72), mats["ti_bead"], g, bevel=0.008)
        make_box("Cup_Kill", 0.045, 0.10, 0.04, (0.67, -0.22, 0.34), mats["anodized_crimson"], g, bevel=0.005)
        # Smooth continuous curved headband arch
        for bi in range(15):
            t = (bi / 14.0) * math.pi
            bx = 0.66 * math.cos(t)
            bz = 0.90 + 0.52 * math.sin(t)
            make_box(f"Band_{bi}", 0.20, 0.22, 0.068, (bx, 0.0, bz), mats["anodized_navy"] if bi in (0, 14) else mats["forged_cfrp"], g, bevel=0.012, rot=(0, math.pi * 0.5 - t, 0))
        cam = ((-2.55, -2.95, 1.55), (0.0, 0.0, 0.76), 50.0)
        anchors.update({"bbox_w_l": (-0.68, 0.0, 0.44), "bbox_w_r": (0.68, 0.0, 0.44), "bbox_h_b": (-0.68, 0.0, 0.05), "bbox_h_t": (-0.68, 0.0, 1.44), "top_cfrp": (0.0, 0.0, 1.44), "kill_switch": (0.67, -0.22, 0.34), "base_collar": (-0.43, 0.0, 0.25)})

    elif arch == "smartwatch":
        # Ti-6Al-4V dive chrono watch with sapphire glass & crimson fluted crown
        make_rounded_prism("Wch_Case", 0.92, 1.06, 0.28, 0.22, 0.12, mats["ti_bead"], g, bevel=0.020)
        make_rounded_prism("Wch_Bezel", 0.84, 0.96, 0.06, 0.19, 0.38, mats["anodized_navy"], g, bevel=0.012)
        make_rounded_prism("Wch_Glass", 0.76, 0.88, 0.025, 0.16, 0.43, mats["silicon_die"], g, bevel=0.006)
        make_cyl("Wch_DialRing", 0.28, 0.01, (0, 0, 0.456), mats["cyan_optic"], g, verts=48)
        make_cyl("Wch_DialCore", 0.25, 0.014, (0, 0, 0.456), mats["dark_port_void"], g, verts=48)
        make_cyl("Wch_Crown", 0.11, 0.12, (0.50, 0.05, 0.27), mats["anodized_crimson"], g, verts=24, rot=(0, math.pi * 0.5, 0))
        make_box("Wch_Pusher", 0.08, 0.20, 0.08, (0.48, -0.22, 0.27), mats["ti_bright"], g, bevel=0.008)
        for sy in (-1, 1):
            make_rounded_prism(f"Wch_Strap_{sy}", 0.58, 0.62, 0.10, 0.04, 0.18, mats["elastomer"], g, bevel=0.012)
            bpy.data.objects[f"Wch_Strap_{sy}"].location = (0.0, sy * 0.82, 0.0)
        cam = ((-2.35, -2.55, 1.95), (0.0, 0.0, 0.28), 52.0)
        anchors.update({"bbox_w_l": (-0.48, -0.53, 0.12), "bbox_w_r": (0.55, -0.53, 0.12), "bbox_h_b": (-0.48, -0.53, 0.12), "bbox_h_t": (-0.48, -0.53, 0.46), "top_cfrp": (0.0, 0.0, 0.46), "kill_switch": (0.50, 0.05, 0.27), "base_collar": (0.0, -0.82, 0.22)})

    elif arch == "optical_rig":
        # Modular cinema camera body with bayonet lens barrel & copper focus rings
        make_rounded_prism("Cam_Body", 0.88, 0.96, 0.82, 0.08, 0.05, mats["forged_cfrp"], g, bevel=0.014)
        make_box("Cam_TopHandle", 0.16, 0.82, 0.11, (0.0, 0.04, 1.02), mats["ti_bead"], g, bevel=0.010)
        make_box("Cam_PostF", 0.14, 0.12, 0.18, (0.0, -0.26, 0.92), mats["ti_bead"], g, bevel=0.006)
        make_box("Cam_PostR", 0.14, 0.12, 0.18, (0.0, 0.34, 0.92), mats["ti_bead"], g, bevel=0.006)
        make_box("Cam_Rec", 0.10, 0.10, 0.045, (0.28, -0.28, 0.88), mats["anodized_crimson"], g, bevel=0.006)
        make_cyl("Lens_Mount", 0.34, 0.18, (0.0, -0.56, 0.46), mats["ti_bright"], g, verts=48, rot=(math.pi * 0.5, 0, 0))
        make_cyl("Lens_Barrel", 0.30, 0.68, (0.0, -0.92, 0.46), mats["dark_metal"], g, verts=48, rot=(math.pi * 0.5, 0, 0))
        make_cyl("Lens_Focus", 0.315, 0.14, (0.0, -0.86, 0.46), mats["anodized_navy"], g, verts=48, rot=(math.pi * 0.5, 0, 0))
        make_cyl("Lens_CuRing", 0.318, 0.035, (0.0, -1.06, 0.46), mats["copper"], g, verts=48, rot=(math.pi * 0.5, 0, 0))
        make_cyl("Lens_Glass", 0.24, 0.04, (0.0, -1.25, 0.46), mats["silicon_die"], g, verts=48, rot=(math.pi * 0.5, 0, 0))
        cam = ((-2.95, -3.25, 1.75), (0.0, -0.28, 0.52), 48.0)
        anchors.update({"bbox_w_l": (-0.44, -1.25, 0.05), "bbox_w_r": (0.44, -1.25, 0.05), "bbox_h_b": (-0.44, -0.48, 0.05), "bbox_h_t": (-0.44, -0.48, 1.07), "top_cfrp": (0.0, 0.04, 1.07), "kill_switch": (0.28, -0.28, 0.88), "base_collar": (0.0, -0.56, 0.46)})

    elif arch == "wafer_chamber":
        # Precision metamaterial / wafer-scale test stage with glass dome & gold rings
        make_cyl("Stage_Base", 0.92, 0.22, (0, 0, 0.11), mats["ti_bead"], g, verts=64)
        make_cyl("Stage_Collar", 0.86, 0.10, (0, 0, 0.27), mats["anodized_navy"], g, verts=64)
        make_cyl("Wafer_Disc", 0.66, 0.04, (0, 0, 0.34), mats["silicon_die"], g, verts=64)
        make_annulus("Wafer_Clamp", 0.72, 0.64, 0.06, 0.32, mats["gold"], g, segs=64, bevel=0.004)
        for hx in (-0.35, 0.0, 0.35):
            for hy in (-0.35, 0.0, 0.35):
                make_box(f"MetaCell_{hx}_{hy}", 0.16, 0.16, 0.045, (hx, hy, 0.385), mats["copper"], g, bevel=0.005)
        make_cyl("Chamber_Dome", 0.78, 0.56, (0, 0, 0.62), mats["tinted_glass"], g, verts=48)
        make_annulus("Chamber_Cap", 0.80, 0.70, 0.07, 0.88, mats["forged_cfrp"], g, segs=48, bevel=0.006)
        make_box("Stage_Kill", 0.12, 0.08, 0.08, (0.68, -0.62, 0.12), mats["anodized_crimson"], g, bevel=0.008)
        cam = ((-2.95, -3.15, 2.05), (0.0, 0.0, 0.48), 50.0)
        anchors.update({"bbox_w_l": (-0.92, -0.45, 0.0), "bbox_w_r": (0.92, -0.45, 0.0), "bbox_h_b": (-0.92, 0.0, 0.0), "bbox_h_t": (-0.92, 0.0, 0.95), "top_cfrp": (0.0, 0.0, 0.95), "kill_switch": (0.68, -0.62, 0.12)})

    elif arch == "bio_capsule":
        # Hermetic non-clinical bio micro-node / organ-on-chip chamber
        make_cyl("Bio_Base", 0.52, 0.24, (0, 0, 0.12), mats["anodized_navy"], g, verts=48)
        make_cyl("Bio_CuRing", 0.53, 0.06, (0, 0, 0.27), mats["copper"], g, verts=48)
        make_cyl("Bio_Glass", 0.44, 0.92, (0, 0, 0.76), mats["tinted_glass"], g, verts=48)
        make_cyl("Bio_Core", 0.16, 0.68, (0, 0, 0.76), mats["cyan_optic"], g, verts=32)
        make_cyl("Bio_Cap", 0.50, 0.18, (0, 0, 1.30), mats["forged_cfrp"], g, verts=48)
        for ai in range(4):
            ang = ai * math.pi * 0.5 + 0.4
            make_cyl(f"Bio_Rod_{ai}", 0.025, 1.15, (0.48 * math.cos(ang), 0.48 * math.sin(ang), 0.76), mats["ti_bright"], g, verts=16)
        make_cyl("Bio_Valve", 0.07, 0.08, (0.50, -0.18, 0.16), mats["anodized_crimson"], g, verts=20, rot=(0, math.pi * 0.5, 0))
        cam = ((-2.95, -3.15, 1.65), (0.0, 0.0, 0.72), 50.0)
        anchors.update({"bbox_w_l": (-0.53, 0.0, 0.0), "bbox_w_r": (0.53, 0.0, 0.0), "bbox_h_b": (-0.53, 0.0, 0.0), "bbox_h_t": (-0.53, 0.0, 1.39), "top_cfrp": (0.0, 0.0, 1.39), "kill_switch": (0.50, -0.18, 0.16)})

    elif arch == "aero_sedan":
        # Sculptural 800V fastback EV silhouette
        make_rounded_prism("EV_Lower", 0.94, 2.24, 0.34, 0.22, 0.16, mats["ti_bead"], g, bevel=0.04)
        make_rounded_prism("EV_Skirt", 0.98, 1.98, 0.08, 0.16, 0.14, mats["anodized_navy"], g, bevel=0.015)
        cabin = make_rounded_prism("EV_Cabin", 0.76, 1.18, 0.30, 0.24, 0.44, mats["silicon_die"], g, bevel=0.08)
        cabin.location = (0.0, 0.10, 0.0)
        make_box("EV_DRL_F", 0.76, 0.04, 0.025, (0.0, -1.11, 0.36), mats["cyan_optic"], g, bevel=0.006)
        make_box("EV_Tail_R", 0.78, 0.04, 0.025, (0.0, 1.11, 0.40), mats["anodized_crimson"], g, bevel=0.006)
        for sx in (-1, 1):
            for sy in (-0.68, 0.72):
                make_cyl(f"EV_Tire_{sx}_{sy}", 0.21, 0.14, (sx * 0.47, sy, 0.21), mats["elastomer"], g, verts=36, rot=(0, math.pi * 0.5, 0))
                make_cyl(f"EV_Rim_{sx}_{sy}", 0.14, 0.15, (sx * 0.47, sy, 0.21), mats["ti_bright"], g, verts=24, rot=(0, math.pi * 0.5, 0))
        cam = ((-3.15, -3.55, 1.45), (0.0, 0.0, 0.34), 46.0)
        anchors.update({"bbox_w_l": (-0.54, -1.12, 0.0), "bbox_w_r": (0.54, -1.12, 0.0), "bbox_h_b": (-0.54, 0.0, 0.0), "bbox_h_t": (-0.54, 0.0, 0.76), "top_cfrp": (0.0, 0.10, 0.74), "kill_switch": (0.0, 1.11, 0.40)})

    elif arch == "aero_pod":
        # Symmetric autonomous ground transit pod
        make_rounded_prism("Pod_Skirt", 0.88, 1.92, 0.22, 0.26, 0.08, mats["anodized_navy"], g, bevel=0.02)
        make_rounded_prism("Pod_Shell", 0.94, 1.84, 0.76, 0.30, 0.26, mats["ti_bead"], g, bevel=0.06)
        make_rounded_prism("Pod_Glass", 0.96, 1.56, 0.34, 0.28, 0.54, mats["silicon_die"], g, bevel=0.04)
        make_rounded_prism("Pod_Roof", 0.82, 1.54, 0.08, 0.24, 0.98, mats["forged_cfrp"], g, bevel=0.02)
        make_box("Pod_LIDAR", 0.52, 0.06, 0.04, (0.0, -0.92, 0.92), mats["cyan_optic"], g, bevel=0.006)
        for sx in (-1, 1):
            for sy in (-0.58, 0.58):
                make_cyl(f"Pod_Wheel_{sx}_{sy}", 0.15, 0.12, (sx * 0.42, sy, 0.15), mats["elastomer"], g, verts=32, rot=(0, math.pi * 0.5, 0))
        cam = ((-3.15, -3.45, 1.55), (0.0, 0.0, 0.52), 48.0)
        anchors.update({"bbox_w_l": (-0.48, -0.96, 0.0), "bbox_w_r": (0.48, -0.96, 0.0), "bbox_h_b": (-0.48, 0.0, 0.0), "bbox_h_t": (-0.48, 0.0, 1.06), "top_cfrp": (0.0, 0.0, 1.06), "kill_switch": (0.0, -0.92, 0.92)})

    elif arch == "marine_hull":
        # Autonomous twin-hull hydrofoil USV catamaran
        for sx in (-1, 1):
            make_rounded_prism(f"Hull_{sx}", 0.26, 2.15, 0.22, 0.12, 0.05, mats["forged_cfrp"], g, bevel=0.025)
            bpy.data.objects[f"Hull_{sx}"].location = (sx * 0.56, 0.0, 0.0)
            make_box(f"Foil_{sx}", 0.08, 0.36, 0.18, (sx * 0.56, 0.35, -0.02), mats["anodized_navy"], g, bevel=0.008)
        make_rounded_prism("Deck_Bridge", 1.24, 1.18, 0.12, 0.14, 0.26, mats["ti_bead"], g, bevel=0.015)
        make_rounded_prism("Deck_Cab", 0.72, 0.76, 0.26, 0.12, 0.36, mats["forged_cfrp"], g, bevel=0.020)
        make_box("Deck_Visor", 0.64, 0.04, 0.08, (0.0, -0.37, 0.50), mats["cyan_optic"], g, bevel=0.006)
        make_cyl("Mast_Pole", 0.035, 0.38, (0.0, 0.18, 0.78), mats["ti_bright"], g, verts=16)
        make_cyl("Mast_Radar", 0.16, 0.09, (0.0, 0.18, 0.98), mats["anodized_navy"], g, verts=32)
        make_cyl("USV_Kill", 0.045, 0.04, (0.30, 0.22, 0.62), mats["anodized_crimson"], g, verts=20)
        cam = ((-3.15, -3.55, 1.75), (0.0, 0.0, 0.42), 46.0)
        anchors.update({"bbox_w_l": (-0.69, -1.07, 0.05), "bbox_w_r": (0.69, -1.07, 0.05), "bbox_h_b": (-0.69, 0.0, 0.0), "bbox_h_t": (-0.69, 0.18, 1.03), "top_cfrp": (0.0, 0.18, 0.98), "kill_switch": (0.30, 0.22, 0.62)})

    elif arch == "subsea_auv":
        # Hadal pressure hull AUV with acrylic dome, cruciform fins & shrouded thruster
        make_cyl("AUV_Hull", 0.28, 1.65, (0.0, 0.0, 0.46), mats["ti_bead"], g, verts=48, rot=(math.pi * 0.5, 0, 0))
        make_cyl("AUV_Band", 0.29, 0.18, (0.0, -0.38, 0.46), mats["anodized_navy"], g, verts=48, rot=(math.pi * 0.5, 0, 0))
        make_cyl("AUV_Dome", 0.25, 0.20, (0.0, -0.90, 0.46), mats["tinted_glass"], g, verts=48, rot=(math.pi * 0.5, 0, 0))
        make_cyl("AUV_Optic", 0.12, 0.08, (0.0, -0.84, 0.46), mats["cyan_optic"], g, verts=32, rot=(math.pi * 0.5, 0, 0))
        make_annulus("AUV_Shroud", 0.28, 0.22, 0.22, 0.0, mats["forged_cfrp"], g, segs=48, bevel=0.008)
        sh = bpy.data.objects["AUV_Shroud"]
        sh.rotation_euler = (math.pi * 0.5, 0, 0)
        sh.location = (0.0, 0.95, 0.46)
        for ang in (0.0, math.pi * 0.5):
            make_box(f"AUV_Fin_{ang:.1f}", 0.92, 0.26, 0.028, (0.0, 0.72, 0.46), mats["anodized_crimson"] if ang == 0 else mats["forged_cfrp"], g, bevel=0.005, rot=(0, ang, 0))
        cam = ((-2.95, -3.45, 1.55), (0.0, 0.0, 0.46), 46.0)
        anchors.update({"bbox_w_l": (-0.46, 0.72, 0.46), "bbox_w_r": (0.46, 0.72, 0.46), "bbox_h_b": (0.0, 0.0, 0.18), "bbox_h_t": (0.0, 0.0, 0.92), "top_cfrp": (0.0, -0.38, 0.75), "kill_switch": (0.35, 0.72, 0.46)})

    elif arch == "orbital_craft":
        # Zero-jet orbital/hover concept saucer with cupola & cyan emitter ring
        make_cyl("Orb_Belly", 1.08, 0.16, (0, 0, 0.36), mats["forged_cfrp"], g, verts=64)
        make_cyl("Orb_Deck", 0.96, 0.18, (0, 0, 0.52), mats["ti_bead"], g, verts=64)
        make_annulus("Orb_Emitter", 1.04, 0.94, 0.06, 0.44, mats["cyan_optic"], g, segs=64, bevel=0.0)
        make_cyl("Orb_Cupola", 0.42, 0.24, (0, 0, 0.72), mats["tinted_glass"], g, verts=48)
        make_cyl("Orb_RingTop", 0.46, 0.06, (0, 0, 0.62), mats["anodized_navy"], g, verts=48)
        for li in range(4):
            a = li * math.pi * 0.5 + 0.78
            make_cyl(f"Orb_Strut_{li}", 0.032, 0.38, (0.68 * math.cos(a), 0.68 * math.sin(a), 0.18), mats["ti_bright"], g, rot=(0.25 * math.sin(a), -0.25 * math.cos(a), 0))
            make_cyl(f"Orb_Pad_{li}", 0.11, 0.03, (0.72 * math.cos(a), 0.72 * math.sin(a), 0.015), mats["elastomer"], g, verts=20)
        cam = ((-3.25, -3.55, 1.85), (0.0, 0.0, 0.42), 48.0)
        anchors.update({"bbox_w_l": (-1.08, 0.0, 0.36), "bbox_w_r": (1.08, 0.0, 0.36), "bbox_h_b": (-1.08, 0.0, 0.0), "bbox_h_t": (-1.08, 0.0, 0.84), "top_cfrp": (0.0, 0.0, 0.84), "kill_switch": (0.75, -0.35, 0.56)})

    elif arch == "utility_tower":
        # Smart-infrastructure phased-array node tower
        make_box("Twr_Pad", 0.88, 0.88, 0.12, (0, 0, 0.06), mats["dark_metal"], g, bevel=0.012)
        make_box("Twr_Cab", 0.52, 0.48, 0.56, (0, -0.10, 0.40), mats["powder_slate"], g, bevel=0.012)
        make_cyl("Twr_Mast", 0.08, 1.85, (0, 0.05, 1.02), mats["ti_bead"], g, verts=24)
        for si in range(3):
            a = si * (2 * math.pi / 3) + 0.5
            px, py = 0.20 * math.cos(a), 0.05 + 0.20 * math.sin(a)
            make_box(f"Twr_Sector_{si}", 0.14, 0.06, 0.52, (px, py, 1.66), mats["anodized_navy"], g, bevel=0.008, rot=(0, 0, a + math.pi * 0.5))
        make_box("Twr_Solar", 0.68, 0.46, 0.028, (0.0, -0.18, 1.24), mats["silicon_die"], g, bevel=0.004, rot=(0.55, 0, 0))
        make_box("Twr_Beacon", 0.06, 0.06, 0.08, (0, 0.05, 1.98), mats["anodized_crimson"], g, bevel=0.008)
        cam = ((-3.35, -3.75, 1.85), (0.0, 0.0, 1.00), 46.0)
        anchors.update({"bbox_w_l": (-0.44, -0.44, 0.0), "bbox_w_r": (0.44, -0.44, 0.0), "bbox_h_b": (-0.44, 0.0, 0.0), "bbox_h_t": (-0.44, 0.0, 2.02), "top_cfrp": (0.0, 0.05, 1.98), "kill_switch": (0.20, -0.34, 0.42)})

    elif arch == "smart_habitat":
        # Cantilevered smart-building architectural pavilion
        make_box("Hab_Plinth", 1.96, 1.48, 0.12, (0, 0, 0.06), mats["dark_metal"], g, bevel=0.01)
        make_box("Hab_Core", 1.48, 1.02, 0.72, (-0.12, 0.06, 0.48), mats["ti_bead"], g, bevel=0.015)
        make_box("Hab_Glass", 1.28, 0.94, 0.56, (0.14, -0.10, 0.44), mats["tinted_glass"], g, bevel=0.008)
        make_box("Hab_Roof", 1.88, 1.38, 0.10, (0.04, 0.0, 0.90), mats["forged_cfrp"], g, bevel=0.015)
        for ri in range(6):
            make_box(f"Hab_Solar_{ri}", 1.56, 0.14, 0.02, (0.04, -0.45 + ri * 0.18, 0.96), mats["anodized_navy"], g, bevel=0.003, rot=(0.14, 0, 0))
        cam = ((-3.45, -3.75, 1.85), (0.0, 0.0, 0.48), 46.0)
        anchors.update({"bbox_w_l": (-0.98, -0.74, 0.0), "bbox_w_r": (0.98, -0.74, 0.0), "bbox_h_b": (-0.98, 0.0, 0.0), "bbox_h_t": (-0.98, 0.0, 0.98), "top_cfrp": (0.04, 0.0, 0.96), "kill_switch": (-0.70, -0.46, 0.38)})

    elif arch == "cnc_gantry":
        # 5-axis CNC mill gantry
        make_box("CNC_Base", 1.42, 1.28, 0.22, (0, 0, 0.11), mats["dark_metal"], g, bevel=0.015)
        make_box("CNC_Bed", 0.96, 0.84, 0.08, (0, -0.08, 0.26), mats["ti_bright"], g, bevel=0.006)
        for sx in (-1, 1):
            make_box(f"CNC_Col_{sx}", 0.20, 0.32, 1.18, (sx * 0.56, 0.24, 0.80), mats["ti_bead"], g, bevel=0.012)
        make_box("CNC_Beam", 1.38, 0.26, 0.22, (0.0, 0.24, 1.28), mats["anodized_navy"], g, bevel=0.012)
        make_box("CNC_Head", 0.28, 0.32, 0.44, (0.0, 0.06, 1.06), mats["forged_cfrp"], g, bevel=0.010)
        make_cyl("CNC_Spindle", 0.09, 0.26, (0.0, 0.06, 0.72), mats["ti_bright"], g, verts=32)
        make_cyl("CNC_Tool", 0.025, 0.14, (0.0, 0.06, 0.52), mats["copper"], g, verts=16)
        make_box("CNC_EStop", 0.09, 0.09, 0.09, (0.58, -0.52, 0.24), mats["anodized_crimson"], g, bevel=0.008)
        cam = ((-3.25, -3.55, 1.95), (0.0, 0.0, 0.68), 46.0)
        anchors.update({"bbox_w_l": (-0.71, -0.64, 0.0), "bbox_w_r": (0.71, -0.64, 0.0), "bbox_h_b": (-0.71, 0.0, 0.0), "bbox_h_t": (-0.71, 0.24, 1.39), "top_cfrp": (0.0, 0.24, 1.39), "kill_switch": (0.58, -0.52, 0.24)})

    elif arch == "water_unit":
        # Dual-vessel water/agri filtration skid with copper manifold
        make_box("WU_Skid", 1.54, 0.96, 0.14, (0, 0, 0.07), mats["dark_metal"], g, bevel=0.012)
        for sx in (-0.38, 0.38):
            make_cyl(f"WU_Tank_{sx}", 0.28, 1.18, (sx, 0.0, 0.73), mats["ti_bead"], g, verts=40)
            make_cyl(f"WU_Cap_{sx}", 0.29, 0.10, (sx, 0.0, 1.34), mats["anodized_navy"], g, verts=40)
        make_cyl("WU_PipeTop", 0.045, 0.86, (0.0, -0.18, 1.16), mats["copper"], g, rot=(0, math.pi * 0.5, 0))
        make_cyl("WU_PipeBot", 0.045, 0.86, (0.0, -0.26, 0.42), mats["copper"], g, rot=(0, math.pi * 0.5, 0))
        make_cyl("WU_Valve", 0.068, 0.08, (0.0, -0.28, 0.42), mats["anodized_crimson"], g, verts=20, rot=(math.pi * 0.5, 0, 0))
        cam = ((-3.25, -3.55, 1.85), (0.0, 0.0, 0.68), 46.0)
        anchors.update({"bbox_w_l": (-0.77, -0.48, 0.0), "bbox_w_r": (0.77, -0.48, 0.0), "bbox_h_b": (-0.77, 0.0, 0.0), "bbox_h_t": (-0.77, 0.0, 1.39), "top_cfrp": (0.38, 0.0, 1.39), "kill_switch": (0.0, -0.28, 0.42)})

    elif arch == "smart_appliance":
        # Minimalist smart climate / HVAC tower monolith
        make_rounded_prism("App_Plinth", 0.68, 0.64, 0.10, 0.14, 0.0, mats["anodized_navy"], g, bevel=0.012)
        make_rounded_prism("App_Body", 0.62, 0.58, 1.56, 0.12, 0.10, mats["ti_bead"], g, bevel=0.018)
        make_rounded_prism("App_Top", 0.58, 0.54, 0.05, 0.11, 1.66, mats["forged_cfrp"], g, bevel=0.008)
        for li in range(16):
            make_box(f"App_Slit_{li}", 0.40, 0.02, 0.016, (0.0, -0.295, 0.42 + li * 0.052), mats["dark_port_void"], g)
        make_cyl("App_Dial", 0.10, 0.03, (0.0, -0.295, 1.40), mats["cyan_optic"], g, verts=32, rot=(math.pi * 0.5, 0, 0))
        make_cyl("App_DialCore", 0.075, 0.036, (0.0, -0.295, 1.40), mats["dark_metal"], g, verts=32, rot=(math.pi * 0.5, 0, 0))
        cam = ((-3.15, -3.55, 1.85), (0.0, 0.0, 0.85), 48.0)
        anchors.update({"bbox_w_l": (-0.34, -0.32, 0.0), "bbox_w_r": (0.34, -0.32, 0.0), "bbox_h_b": (-0.34, 0.0, 0.0), "bbox_h_t": (-0.34, 0.0, 1.71), "top_cfrp": (0.0, 0.0, 1.71), "kill_switch": (0.0, -0.295, 1.40)})

    elif arch == "agv_pallet":
        # Autonomous warehouse AMR mobile robot platform
        make_rounded_prism("AGV_Body", 1.18, 1.68, 0.24, 0.16, 0.10, mats["ti_bead"], g, bevel=0.018)
        make_rounded_prism("AGV_Deck", 1.06, 1.54, 0.04, 0.14, 0.34, mats["forged_cfrp"], g, bevel=0.008)
        make_box("AGV_Bumper_F", 1.02, 0.08, 0.10, (0.0, -0.84, 0.18), mats["anodized_crimson"], g, bevel=0.012)
        make_box("AGV_LIDAR", 0.42, 0.05, 0.05, (0.0, -0.84, 0.28), mats["cyan_optic"], g, bevel=0.006)
        for sx in (-1, 1):
            for sy in (-0.52, 0.52):
                make_cyl(f"AGV_W_{sx}_{sy}", 0.11, 0.10, (sx * 0.56, sy, 0.11), mats["elastomer"], g, verts=28, rot=(0, math.pi * 0.5, 0))
        cam = ((-2.95, -3.25, 1.75), (0.0, 0.0, 0.24), 48.0)
        anchors.update({"bbox_w_l": (-0.61, -0.84, 0.0), "bbox_w_r": (0.61, -0.84, 0.0), "bbox_h_b": (-0.61, 0.0, 0.0), "bbox_h_t": (-0.61, 0.0, 0.38), "top_cfrp": (0.0, 0.0, 0.38), "kill_switch": (0.0, -0.84, 0.18)})

    elif arch == "metrology_bench":
        # Precision optical/metrology granite-style bench & probe arm
        make_box("Met_Plate", 1.48, 1.12, 0.16, (0, 0, 0.08), mats["forged_cfrp"], g, bevel=0.012)
        make_box("Met_Trim", 1.50, 1.14, 0.04, (0, 0, 0.04), mats["anodized_navy"], g, bevel=0.006)
        for sx in (-0.54, 0.54):
            make_cyl(f"Met_Post_{sx}", 0.065, 0.88, (sx, 0.30, 0.60), mats["ti_bright"], g, verts=24)
        make_box("Met_Bridge", 1.24, 0.14, 0.14, (0.0, 0.30, 0.94), mats["ti_bead"], g, bevel=0.010)
        make_box("Met_Carriage", 0.22, 0.22, 0.28, (0.0, 0.22, 0.92), mats["anodized_navy"], g, bevel=0.008)
        make_cyl("Met_Probe", 0.025, 0.42, (0.0, 0.18, 0.60), mats["gold"], g, verts=16)
        make_cyl("Met_Tip", 0.032, 0.04, (0.0, 0.18, 0.38), mats["anodized_crimson"], g, verts=16)
        make_box("Met_Coupon", 0.38, 0.38, 0.08, (0.0, -0.05, 0.20), mats["copper"], g, bevel=0.006)
        cam = ((-3.15, -3.35, 1.85), (0.0, 0.0, 0.48), 48.0)
        anchors.update({"bbox_w_l": (-0.75, -0.57, 0.0), "bbox_w_r": (0.75, -0.57, 0.0), "bbox_h_b": (-0.75, 0.0, 0.0), "bbox_h_t": (-0.75, 0.30, 1.06), "top_cfrp": (0.0, 0.30, 1.02), "kill_switch": (0.0, 0.18, 0.38)})

    else:
        return None, None

    return anchors, cam
