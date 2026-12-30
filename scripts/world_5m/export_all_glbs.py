#!/usr/bin/env python3
"""Export ALL 89 OPO 5M families + W00/X00 showcases as real PBR glTF 2.0 (.glb) 3D assets.

Uses a zero-dependency pure-Python glTF 2.0 binary writer inside Blender 4.0 headless:
- Evaluates modifiers (bevels, edge-splits, arrays, subdivs) and triangulates via bmesh
- Merges ALL geometry inside each asset BY MATERIAL (massive draw-call reduction for InstancedMesh!)
- Converts Blender Z-up (x, y, z) -> glTF Y-up (x, z, -y), centered in X/Z, resting at Y=0, max_dim=1.0
- Bakes representative PBR BaseColor, Metallic, Roughness, Emissive, and Alpha directly from nodes
- Zero GPU, zero Cycles rendering, zero numpy dependency.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "scripts" / "cad_studio"))
sys.path.insert(0, str(REPO / "scripts" / "universe_2p5m"))
sys.path.insert(0, str(REPO / "scripts" / "universe_5m"))


def _eval_color_from_node(node, depth=0):
    if node is None or depth > 6:
        return None
    if node.type == "RGB":
        c = node.outputs[0].default_value
        return (float(c[0]), float(c[1]), float(c[2]), float(c[3]))
    if node.type == "VALTORGB":
        elems = node.color_ramp.elements
        if elems:
            mid = elems[len(elems) // 2].color
            return (float(mid[0]), float(mid[1]), float(mid[2]), float(mid[3]))
    if node.type in ("MIX", "MIX_RGB"):
        for sock_name in ("A", "Color1", "B", "Color2"):
            sock = node.inputs.get(sock_name)
            if sock:
                if sock.is_linked:
                    r = _eval_color_from_node(sock.links[0].from_node, depth + 1)
                    if r:
                        return r
                elif hasattr(sock, "default_value") and len(sock.default_value) >= 3:
                    v = sock.default_value
                    return (float(v[0]), float(v[1]), float(v[2]), float(v[3]) if len(v) > 3 else 1.0)
    if node.type == "BSDF_PRINCIPLED":
        bc = node.inputs.get("Base Color")
        if bc:
            if bc.is_linked:
                return _eval_color_from_node(bc.links[0].from_node, depth + 1)
            v = bc.default_value
            return (float(v[0]), float(v[1]), float(v[2]), float(v[3]))
    if node.type == "EMISSION":
        c = node.inputs["Color"].default_value
        return (float(c[0]), float(c[1]), float(c[2]), 1.0)
    for inp in node.inputs:
        if inp.is_linked:
            r = _eval_color_from_node(inp.links[0].from_node, depth + 1)
            if r:
                return r
    return None


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _mat_to_gltf_pbr(mat) -> dict:
    """Convert a Blender material into a glTF 2.0 material dict."""
    if mat is None or mat.name.startswith("__fs_"):
        return {
            "name": "OPO_Default",
            "pbrMetallicRoughness": {"baseColorFactor": [0.72, 0.76, 0.82, 1.0], "metallicFactor": 0.25, "roughnessFactor": 0.45},
        }
    base = [0.70, 0.74, 0.80, 1.0]
    metallic = 0.0
    roughness = 0.48
    emissive = [0.0, 0.0, 0.0]
    alpha_mode = "OPAQUE"

    if mat.use_nodes and mat.node_tree:
        nt = mat.node_tree
        out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out_n and out_n.inputs["Surface"].is_linked:
            surf = out_n.inputs["Surface"].links[0].from_node
            if surf.type == "EMISSION":
                c = surf.inputs["Color"].default_value
                s = min(1.0, max(0.25, float(surf.inputs["Strength"].default_value) * 0.22))
                base = [_clamp01(c[0]), _clamp01(c[1]), _clamp01(c[2]), 1.0]
                emissive = [_clamp01(c[0] * s), _clamp01(c[1] * s), _clamp01(c[2] * s)]
                roughness = 0.28
            elif surf.type in ("BSDF_GLASS", "BSDF_TRANSPARENT"):
                c = surf.inputs["Color"].default_value
                base = [_clamp01(c[0]), _clamp01(c[1]), _clamp01(c[2]), 0.42]
                roughness = 0.10
                metallic = 0.05
                alpha_mode = "BLEND"
            elif surf.type == "MIX_SHADER":
                col = _eval_color_from_node(surf) or (0.55, 0.78, 0.86, 0.65)
                base = [_clamp01(col[0]), _clamp01(col[1]), _clamp01(col[2]), 0.68]
                roughness = 0.30
                alpha_mode = "BLEND"
                if sum(col[:3]) > 1.2:
                    emissive = [_clamp01(col[0] * 0.55), _clamp01(col[1] * 0.55), _clamp01(col[2] * 0.55)]
            elif surf.type == "BSDF_PRINCIPLED":
                bc = surf.inputs.get("Base Color")
                if bc:
                    rgba = _eval_color_from_node(bc.links[0].from_node) if bc.is_linked else tuple(bc.default_value)
                    if rgba:
                        base = [_clamp01(rgba[0]), _clamp01(rgba[1]), _clamp01(rgba[2]), _clamp01(rgba[3])]
                m_s = surf.inputs.get("Metallic")
                if m_s and not m_s.is_linked:
                    metallic = _clamp01(m_s.default_value)
                r_s = surf.inputs.get("Roughness")
                if r_s and not r_s.is_linked:
                    roughness = _clamp01(r_s.default_value)
                a_s = surf.inputs.get("Alpha")
                tr_s = surf.inputs.get("Transmission Weight") or surf.inputs.get("Transmission")
                if a_s and not a_s.is_linked and float(a_s.default_value) < 0.96:
                    base[3] = _clamp01(a_s.default_value)
                    alpha_mode = "BLEND"
                elif tr_s and not tr_s.is_linked and float(tr_s.default_value) > 0.35:
                    base[3] = max(0.36, 1.0 - float(tr_s.default_value) * 0.58)
                    alpha_mode = "BLEND"
                ec_s = surf.inputs.get("Emission Color") or surf.inputs.get("Emission")
                es_s = surf.inputs.get("Emission Strength")
                if ec_s and es_s and not es_s.is_linked and float(es_s.default_value) > 0.05:
                    ec = tuple(ec_s.default_value)
                    k = min(1.0, float(es_s.default_value) * 0.25)
                    emissive = [_clamp01(ec[0] * k), _clamp01(ec[1] * k), _clamp01(ec[2] * k)]

    out = {
        "name": mat.name[:64],
        "pbrMetallicRoughness": {
            "baseColorFactor": [round(v, 4) for v in base],
            "metallicFactor": round(metallic, 4),
            "roughnessFactor": round(roughness, 4),
        },
        "doubleSided": True,
    }
    if alpha_mode == "BLEND":
        out["alphaMode"] = "BLEND"
    if any(v > 0.01 for v in emissive):
        out["emissiveFactor"] = [round(v, 4) for v in emissive]
    return out


def _to_yup(v: Vector) -> tuple[float, float, float]:
    return (v.x, v.z, -v.y)


def _export_scene_to_glb(fid: str, out_glb: Path) -> dict:
    # Remove ShadowFloor, backdrops, non-meshes
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or obj.name in ("ShadowFloor", "Floor", "Backdrop", "GroundPlane"):
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh objects for {fid}")

    # Compute raw world-space bounds from evaluated meshes first
    raw_tris_est = 0
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    eval_cache = []
    for o in meshes:
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        if not me or len(me.vertices) == 0 or len(me.polygons) == 0:
            eo.to_mesh_clear()
            continue
        raw_tris_est += sum(max(1, len(p.vertices) - 2) for p in me.polygons)
        mw = o.matrix_world.copy()
        for corner in o.bound_box:
            wc = mw @ Vector(corner)
            mins.x = min(mins.x, wc.x); mins.y = min(mins.y, wc.y); mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x); maxs.y = max(maxs.y, wc.y); maxs.z = max(maxs.z, wc.z)
        eval_cache.append((o, mw, me, eo))

    if not eval_cache:
        raise RuntimeError(f"No evaluated geometry for {fid}")

    size = maxs - mins
    cx = 0.5 * (mins.x + maxs.x)
    cy = 0.5 * (mins.y + maxs.y)
    min_z = mins.z
    max_dim = max(size.x, size.y, size.z, 1e-4)
    scale = 1.0 / max_dim

    # Bucket triangles by material key (one glTF primitive per material!)
    mat_buckets: dict[str, dict] = {}
    verts_total = 0
    tris_total = 0

    for o, mw, me, eo in eval_cache:
        mats = list(o.data.materials)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.faces.ensure_lookup_table()
        bm.normal_update()

        for f in bm.faces:
            if len(f.verts) != 3:
                continue
            m = mats[f.material_index] if f.material_index < len(mats) else None
            mkey = m.name if m else "__default__"
            b = mat_buckets.get(mkey)
            if b is None:
                b = {"mat": _mat_to_gltf_pbr(m), "pos": [], "nrm": []}
                mat_buckets[mkey] = b
            fn = f.normal
            use_smooth = f.smooth
            for v in f.verts:
                # Normalize in Blender Z-up then convert to glTF Y-up
                p = Vector(((v.co.x - cx) * scale, (v.co.y - cy) * scale, (v.co.z - min_z) * scale))
                py = _to_yup(p)
                vn = v.normal if use_smooth and v.normal.length > 1e-6 else fn
                ny = _to_yup(vn.normalized() if vn.length > 1e-6 else Vector((0, 0, 1)))
                b["pos"].extend(py)
                b["nrm"].extend(ny)
            verts_total += 3
            tris_total += 1
        bm.free()
        eo.to_mesh_clear()

    # Pack into single glTF 2.0 binary chunk
    bin_buf = bytearray()
    buffer_views = []
    accessors = []
    materials = []
    primitives = []

    def add_bytes(data: bytes, target: int | None = None) -> int:
        pad = (4 - (len(bin_buf) % 4)) % 4
        if pad:
            bin_buf.extend(b"\x00" * pad)
        offset = len(bin_buf)
        bin_buf.extend(data)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    for mkey in sorted(mat_buckets.keys()):
        b = mat_buckets[mkey]
        pos = b["pos"]
        nrm = b["nrm"]
        count = len(pos) // 3
        if count == 0:
            continue
        pmin = [min(pos[i::3]) for i in range(3)]
        pmax = [max(pos[i::3]) for i in range(3)]

        pos_bytes = struct.pack(f"<{len(pos)}f", *pos)
        nrm_bytes = struct.pack(f"<{len(nrm)}f", *nrm)
        bv_pos = add_bytes(pos_bytes, 34962)  # ARRAY_BUFFER
        bv_nrm = add_bytes(nrm_bytes, 34962)

        acc_pos = len(accessors)
        accessors.append({
            "bufferView": bv_pos, "componentType": 5126, "count": count, "type": "VEC3",
            "min": [round(v, 5) for v in pmin], "max": [round(v, 5) for v in pmax],
        })
        acc_nrm = len(accessors)
        accessors.append({
            "bufferView": bv_nrm, "componentType": 5126, "count": count, "type": "VEC3",
        })
        mat_idx = len(materials)
        materials.append(b["mat"])
        primitives.append({
            "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm},
            "material": mat_idx,
            "mode": 4,  # TRIANGLES
        })

    gltf = {
        "asset": {"version": "2.0", "generator": "OPO-5M-PurePython-GLB-Exporter/1.0"},
        "scene": 0,
        "scenes": [{"name": f"OPO_{fid}", "nodes": [0]}],
        "nodes": [{"name": f"OPO_{fid}", "mesh": 0}],
        "meshes": [{"name": f"Mesh_{fid}", "primitives": primitives}],
        "materials": materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_buf)}],
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    jpad = (4 - (len(json_bytes) % 4)) % 4
    if jpad:
        json_bytes += b" " * jpad
    bpad = (4 - (len(bin_buf) % 4)) % 4
    if bpad:
        bin_buf.extend(b"\x00" * bpad)

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    with open(out_glb, "wb") as fp:
        fp.write(struct.pack("<III", 0x46546C67, 2, total_len))
        fp.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        fp.write(json_bytes)
        fp.write(struct.pack("<II", len(bin_buf), 0x004E4942))
        fp.write(bin_buf)

    return {
        "fid": fid,
        "glb_bytes": out_glb.stat().st_size,
        "primitives": len(primitives),
        "verts": verts_total,
        "tris": tris_total,
        "materials": len(materials),
        "orig_dims_bu": [round(size.x, 3), round(size.y, 3), round(size.z, 3)],
        "norm_dims_yup": [round(size.x * scale, 3), round(size.z * scale, 3), round(size.y * scale, 3)],
    }


def export_s_domains(out_dir: Path) -> list[dict]:
    import blender_neuralcube as bn
    import blender_archetypes_ext as bae

    meta = []
    spec_dir = REPO / "scripts" / "cad_studio" / "specs" / "domains"
    for spec_p in sorted(spec_dir.glob("s*.json")):
        spec = json.loads(spec_p.read_text(encoding="utf-8"))
        fid = spec["device_id"].replace("OPO-", "")
        t0 = time.perf_counter()
        bn.clear_scene()
        mats = bn.make_materials()
        arch = spec.get("archetype", "neural_cube")
        mode = "hero_3q"
        if arch == "neural_cube":
            bn.build_neuralcube(spec, mats, mode=mode)
        elif arch in ("outdoor_cabinet", "rack_enclosure", "sensor_pod"):
            bn.build_archetype(spec, mats, mode=mode)
        else:
            helpers = {
                "make_box": bn.make_box,
                "make_cyl": bn.make_cyl,
                "make_annulus": bn.make_annulus,
                "make_rounded_prism": bn.make_rounded_prism,
                "make_col": bn.make_col,
            }
            anc, _ = bae.build_extended_archetype(arch, spec, mats, mode, helpers)
            if anc is None:
                bn.build_archetype(spec, mats, mode=mode)
        info = _export_scene_to_glb(fid, out_dir / f"{fid}.glb")
        info["archetype"] = arch
        info["group"] = "S"
        info["seconds"] = round(time.perf_counter() - t0, 2)
        meta.append(info)
        print(f"[GLB] {fid} ({arch}) -> {info['glb_bytes']//1024} KB, {info['tris']} tris, {info['primitives']} prims ({info['seconds']}s)", flush=True)
    return meta


def export_w_families(out_dir: Path) -> list[dict]:
    import blender_universe as bu
    import world_materials as wm

    fids = ["W00"] + [f"W{i:02d}" for i in range(1, 33)]
    meta = []
    for fid in fids:
        t0 = time.perf_counter()
        bu.clear_scene()
        mats = wm.make_world_materials()
        bu.build_world_family(fid, mats)
        info = _export_scene_to_glb(fid, out_dir / f"{fid}.glb")
        info["group"] = "W"
        info["seconds"] = round(time.perf_counter() - t0, 2)
        meta.append(info)
        print(f"[GLB] {fid} -> {info['glb_bytes']//1024} KB, {info['tris']} tris, {info['primitives']} prims ({info['seconds']}s)", flush=True)
    return meta


def export_x_families(out_dir: Path) -> list[dict]:
    import blender_universe as bu
    import blender_wave2_hd as bw
    import hd_materials as hm

    fids = ["X00"] + [f"X{i:02d}" for i in range(1, 33)]
    meta = []
    for fid in fids:
        t0 = time.perf_counter()
        bu.clear_scene()
        mats = hm.make_hd_materials()
        bw.build_wave2_family(fid, mats)
        info = _export_scene_to_glb(fid, out_dir / f"{fid}.glb")
        info["group"] = "X"
        info["seconds"] = round(time.perf_counter() - t0, 2)
        meta.append(info)
        print(f"[GLB] {fid} -> {info['glb_bytes']//1024} KB, {info['tris']} tris, {info['primitives']} prims ({info['seconds']}s)", flush=True)
    return meta


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", choices=["all", "S", "W", "X"], default="all")
    ap.add_argument("--out", required=True)
    ap.add_argument("--meta", required=True)
    args = ap.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    meta_path = Path(args.meta)
    existing = {}
    if meta_path.exists():
        for row in json.loads(meta_path.read_text(encoding="utf-8")):
            existing[row["fid"]] = row

    rows = []
    if args.group in ("all", "S"):
        rows += export_s_domains(out_dir)
    if args.group in ("all", "W"):
        rows += export_w_families(out_dir)
    if args.group in ("all", "X"):
        rows += export_x_families(out_dir)

    for r in rows:
        existing[r["fid"]] = r
    merged = [existing[k] for k in sorted(existing.keys())]
    meta_path.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    total_mb = sum(r["glb_bytes"] for r in merged) / (1024 * 1024)
    print(f"[GLB] DONE group={args.group}: {len(rows)} exported ({len(merged)} total, {total_mb:.2f} MB)", flush=True)


if __name__ == "__main__":
    main()
