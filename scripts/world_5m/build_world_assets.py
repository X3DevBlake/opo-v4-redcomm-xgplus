#!/usr/bin/env python3
"""Build ALL website assets & the 5,000,000-sector spatial atlas index for OPO 5M World.

Outputs (under web/opo_5m_world/):
  - assets/tex/<FID>_c01.jpg   (91 crisp studio renders, max 640px wide)
  - assets/tex/<FID>_bp01.jpg  (91 Prussian-navy blueprint sheets, max 1280px wide)
  - data/world_manifest.json   (89 families + 2 showcases, 9 themed biomes, exact chunk map)
  - data/chunks_5m.bin         (EXACT 5,000,000 real sector asset records x 8 bytes = 40.00 MB!)
  - data/id_to_slot.bin        (EXACT O(1) sector numeric ID -> (chunk_idx, slot) = 20.00 MB!)
  - data/biome_overview.json   (precomputed color/elevation/density grid for 100x80 macro map)
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import struct
import sys
import time
from pathlib import Path
from PIL import Image

REPO = Path(__file__).resolve().parent.parent.parent
WEB = REPO / "web" / "opo_5m_world"
TEX_DIR = WEB / "assets" / "tex"
DATA_DIR = WEB / "data"
GLB_META = WEB / "assets" / "glb_manifest.json"
DB_5M = REPO / "media" / "universe_5m" / "sectors_5m.db"

sys.path.insert(0, str(REPO / "scripts" / "universe_2p5m"))
sys.path.insert(0, str(REPO / "scripts" / "universe_5m"))
import world_taxonomy as wt
import wave2_taxonomy as w2

# 9 cohesive continent/biome regions — chunk counts sum to 8,000 exact (x 625 = 5,000,000!)
# Arranged on a 100 x 80 macro-chunk atlas (each chunk = 25 x 25 = 625 real sectors).
BIOMES = [
    {
        "id": "foundry",
        "name": "OPO Hardware Foundry",
        "short": "Foundry",
        "color": "#58a6ff",
        "ground": "#1c2839",
        "elev": 4.2,
        "desc": "100,000 OPO core hardware & catalog sectors (50K real Drive rows + 50K queued 100K slots).",
        "families": [f"S{i:02d}" for i in range(1, 26)],
        "showcase": "S01",
    },
    {
        "id": "metropolis",
        "name": "Skybridge Metropolis",
        "short": "Metropolis",
        "color": "#64d2ff",
        "ground": "#223143",
        "elev": 3.0,
        "desc": "Skyscrapers, elevated eVTOL air bridges, bridges, habitats, rooms, domes, vertical farms & kitchens.",
        "families": ["W06", "W07", "W15", "W16", "W17", "W18", "W19", "W20", "W21", "W22", "X13", "X14", "X15", "X16"],
        "showcase": "X00",
    },
    {
        "id": "power",
        "name": "Power & Megastructures",
        "short": "Power",
        "color": "#f0a943",
        "ground": "#362b22",
        "elev": 3.6,
        "desc": "Hydro dams, superconducting fusion tokamaks, solar heliostat towers, offshore wind & civil rigs.",
        "families": ["W03", "W04", "X01", "X02", "X03", "X04"],
        "showcase": "X02",
    },
    {
        "id": "transit",
        "name": "Ports, Rail & Aviation",
        "short": "Transit",
        "color": "#38b2ac",
        "ground": "#1e3238",
        "elev": 1.6,
        "desc": "Highways, passenger cars, heavy haulers, Arielle eVTOLs, maglev trains, cargo ships & hangars.",
        "families": ["W05", "W08", "W09", "W10", "X05", "X06", "X07"],
        "showcase": "X05",
    },
    {
        "id": "robotics",
        "name": "Robotics & Silicon Labs",
        "short": "Robotics",
        "color": "#e07b53",
        "ground": "#2d242a",
        "elev": 2.8,
        "desc": "6-axis robots, cutaway turbofans, planetary gearboxes, 300mm wafers, tools, pianos, espresso & microscopes.",
        "families": ["X09", "X10", "X11", "X12", "X17", "X18", "X19", "X20"],
        "showcase": "X11",
    },
    {
        "id": "alpine",
        "name": "Terrains, Forests & Flora",
        "short": "Flora",
        "color": "#5cb874",
        "ground": "#1d3528",
        "elev": 5.2,
        "desc": "Mountains, biomes, procedural branching trees, shrubs, turf grass, rivers, fungi & lotus flowers.",
        "families": ["W01", "W02", "W11", "W12", "W13", "W14", "X22", "X23"],
        "showcase": "W00",
    },
    {
        "id": "matter",
        "name": "Reefs, Fauna & Micro-Matter",
        "short": "Matter",
        "color": "#d4b46a",
        "ground": "#1e303f",
        "elev": 0.9,
        "desc": "Coral reefs, manta rays, wildlife, insects, DNA/nanotubes, woven textiles, glass, alloys, paper & fossils.",
        "families": ["W24", "W25", "W26", "W27", "W28", "W29", "X21", "X24", "X25", "X26", "X27", "X28"],
        "showcase": "X25",
    },
    {
        "id": "weather",
        "name": "Storms, Volcanoes & Aurora",
        "short": "FX Realm",
        "color": "#ec6d4b",
        "ground": "#2b2024",
        "elev": 6.4,
        "desc": "Fire plumes, cloud decks, forked lightning, EF5 tornadoes, erupting volcanoes & aurora peaks.",
        "families": ["W30", "W31", "W32", "X29", "X30", "X32"],
        "showcase": "X30",
    },
    {
        "id": "orbit",
        "name": "Orbital Ring & Cosmos",
        "short": "Orbit",
        "color": "#90b8f8",
        "ground": "#111c33",
        "elev": 11.5,
        "desc": "Orbital satellites, rotating torus space stations & Saturn-class ringed gas giants above the horizon.",
        "families": ["W23", "X08", "X31"],
        "showcase": "X31",
    },
]

ATLAS_W = 100
ATLAS_H = 80
CHUNK_DIM = 25
SLOTS_PER_CHUNK = CHUNK_DIM * CHUNK_DIM  # 625
TOTAL_CHUNKS = ATLAS_W * ATLAS_H         # 8,000


def _resize_jpg(src: Path, dst: Path, max_w: int, quality: int):
    with Image.open(src) as im:
        im = im.convert("RGB")
        if im.width > max_w:
            nh = int(round(im.height * (max_w / im.width)))
            im = im.resize((max_w, nh), Image.Resampling.LANCZOS)
        im.save(dst, "JPEG", quality=quality, optimize=True)


def build_textures() -> dict[str, dict]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    out = {}
    # S01..S25
    for p in sorted((REPO / "media" / "code_cad_studio" / "domains_25" / "plates").glob("OPO-S*_C01.jpg")):
        fid = p.name.split("_")[0].replace("OPO-", "")
        bp = Path(str(p).replace("_C01.jpg", "_BP01.jpg"))
        _resize_jpg(p, TEX_DIR / f"{fid}_c01.jpg", 640, 82)
        if bp.exists():
            _resize_jpg(bp, TEX_DIR / f"{fid}_bp01.jpg", 1280, 82)
        out[fid] = {"c01": f"assets/tex/{fid}_c01.jpg", "bp01": f"assets/tex/{fid}_bp01.jpg"}
    # W00..W32
    for p in sorted((REPO / "media" / "universe_2p5m" / "masters").glob("W*_C01.jpg")):
        fid = p.name.split("_")[0]
        bp = p.parent / f"{fid}_BP01.jpg"
        _resize_jpg(p, TEX_DIR / f"{fid}_c01.jpg", 640, 82)
        if bp.exists():
            _resize_jpg(bp, TEX_DIR / f"{fid}_bp01.jpg", 1280, 82)
        out[fid] = {"c01": f"assets/tex/{fid}_c01.jpg", "bp01": f"assets/tex/{fid}_bp01.jpg"}
    # X00..X32
    for p in sorted((REPO / "media" / "universe_5m" / "masters").glob("X*_C01.jpg")):
        fid = p.name.split("_")[0]
        bp = p.parent / f"{fid}_BP01.jpg"
        _resize_jpg(p, TEX_DIR / f"{fid}_c01.jpg", 640, 84)
        if bp.exists():
            _resize_jpg(bp, TEX_DIR / f"{fid}_bp01.jpg", 1280, 84)
        out[fid] = {"c01": f"assets/tex/{fid}_c01.jpg", "bp01": f"assets/tex/{fid}_bp01.jpg"}
    print(f"[ASSETS] Optimized {len(out)} C01+BP01 web textures -> {TEX_DIR}")
    return out


def _assign_chunks_to_biomes(biome_chunk_counts: dict[str, int]) -> tuple[dict[str, list[tuple[int, int]]], list[str]]:
    """Contiguous Voronoi-seed / boustrophedon-strip fill of the 100x80 macro-chunk atlas.
    Places Foundry at the heart, Orbit along the northern sky-rim, Flora & Matter south, etc.
    """
    # Strip/zone packing guarantees exact chunk counts with contiguous scenic continents!
    ordered_layout = [
        "orbit",       # y=0..3.7 (370 chunks across north crown)
        "weather",     # 735
        "power",       # 740
        "robotics",    # 1000
        "foundry",     # 160 (right beside metropolis & robotics!)
        "metropolis",  # 1700
        "transit",     # 855
        "alpine",      # 970
        "matter",      # 1470
    ]
    # Use a 2D weighted-nearest-seed fill for organic continent shapes while guaranteeing EXACT counts!
    centers = {
        "orbit":      (50, 4),
        "weather":    (12, 16),
        "power":      (84, 18),
        "robotics":   (78, 42),
        "foundry":    (48, 36),
        "metropolis": (46, 26),
        "transit":    (18, 44),
        "alpine":     (22, 66),
        "matter":     (68, 66),
    }
    remaining = dict(biome_chunk_counts)
    owner = [[""] * ATLAS_W for _ in range(ATLAS_H)]
    assigned: dict[str, list[tuple[int, int]]] = {b: [] for b in biome_chunk_counts}

    # Build priority queue of (tx, tz) for each biome sorted by distance from its scenic capital
    candidates = []
    for tz in range(ATLAS_H):
        for tx in range(ATLAS_W):
            # Subtle organic wobble so borders feel like continents, not spreadsheet rectangles
            wob = 2.6 * math.sin(tx * 0.17 + tz * 0.13) + 1.8 * math.cos(tx * 0.09 - tz * 0.21)
            candidates.append((tx, tz, wob))

    # First claim Foundry right around the central plaza (48, 36) so spawn is unmistakable
    def claim_biome(bid: str, extra_bias=None):
        cx, cz = centers[bid]
        need = remaining[bid]
        free = []
        for tx, tz, wob in candidates:
            if owner[tz][tx]:
                continue
            d = math.hypot((tx - cx) * 1.0, (tz - cz) * 1.15) + wob
            if extra_bias:
                d += extra_bias(tx, tz)
            free.append((d, tx, tz))
        free.sort(key=lambda x: x[0])
        for _, tx, tz in free[:need]:
            owner[tz][tx] = bid
            assigned[bid].append((tx, tz))
            remaining[bid] -= 1

    claim_biome("foundry")
    claim_biome("orbit", lambda x, z: z * 2.2)
    claim_biome("weather", lambda x, z: x * 0.25 + z * 0.15)
    claim_biome("power", lambda x, z: (ATLAS_W - x) * 0.22 + z * 0.15)
    claim_biome("metropolis")
    claim_biome("robotics")
    claim_biome("transit")
    claim_biome("alpine")
    claim_biome("matter")

    assert sum(remaining.values()) == 0, f"Unassigned chunks: {remaining}"
    flat_owner = [owner[tz][tx] for tz in range(ATLAS_H) for tx in range(ATLAS_W)]
    return assigned, flat_owner


def main():
    t0 = time.perf_counter()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tex_map = build_textures()
    glb_list = json.loads(GLB_META.read_text(encoding="utf-8"))
    glb_by_fid = {r["fid"]: r for r in glb_list}

    # Build family dictionary
    fam_info: dict[str, dict] = {}
    for p in sorted((REPO / "scripts" / "cad_studio" / "specs" / "domains").glob("s*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        fid = d["device_id"].replace("OPO-", "")
        fam_info[fid] = {
            "id": fid, "group": "S", "archetype": d.get("archetype", ""),
            "category": "OPO Hardware & Core Systems", "title": d.get("name", fid),
        }
    for fid, v in wt.WORLD_FAMILIES.items():
        fam_info[fid] = {"id": fid, "group": "W", "archetype": v["archetype"], "category": v["category"], "title": v.get("title") or v.get("label") or fid}
    for fid, v in w2.WAVE2_FAMILIES.items():
        fam_info[fid] = {"id": fid, "group": "X", "archetype": v["archetype"], "category": v["category"], "title": v.get("title") or v.get("label") or fid}

    ordered_fids = sorted(fam_info.keys())
    fid_to_idx = {fid: i for i, fid in enumerate(ordered_fids)}
    assert len(ordered_fids) == 89, len(ordered_fids)

    fid_to_biome = {}
    for b in BIOMES:
        for fid in b["families"]:
            fid_to_biome[fid] = b["id"]

    # Query exact DB row counts per family
    conn = sqlite3.connect(str(DB_5M))
    fam_counts = dict(conn.execute("SELECT family_id, COUNT(*) FROM sectors GROUP BY family_id").fetchall())
    total_rows = sum(fam_counts.values())
    assert total_rows == 5_000_000, f"Expected 5,000,000 rows, got {total_rows}"

    biome_chunk_counts = {}
    for b in BIOMES:
        s_cnt = sum(fam_counts.get(f, 0) for f in b["families"])
        assert s_cnt % SLOTS_PER_CHUNK == 0, f"Biome {b['id']} count {s_cnt} not divisible by 625!"
        biome_chunk_counts[b["id"]] = s_cnt // SLOTS_PER_CHUNK
        b["sectors"] = s_cnt
        b["chunks"] = s_cnt // SLOTS_PER_CHUNK

    assigned, flat_owner = _assign_chunks_to_biomes(biome_chunk_counts)

    # Sort each biome's chunks cleanly so walking through reads coherently by family district
    biome_slots = {}
    for bid, coords in assigned.items():
        coords.sort(key=lambda c: (c[1], c[0]))
        biome_slots[bid] = [tz * ATLAS_W + tx for (tx, tz) in coords]

    # Allocate exact 40.00 MB chunk asset buffer (8 bytes per sector: uint32 id_num, uint8 fam_idx, uint8 yaw_q, uint8 scale_q, uint8 tint_q)
    # Plus 20.00 MB reverse lookup id_to_slot[id_num - 1] = uint32 (chunk_idx << 10 | slot_idx)
    print("[ATLAS] Packing ALL 5,000,000 real sectors into chunks_5m.bin (40 MB) + id_to_slot.bin (20 MB)...", flush=True)
    chunks_buf = bytearray(TOTAL_CHUNKS * SLOTS_PER_CHUNK * 8)
    rev_buf = bytearray(5_000_000 * 4)

    biome_cursor = {b["id"]: 0 for b in BIOMES}
    sample_id_by_fid: dict[str, str] = {}
    sample_pos_by_fid: dict[str, list[float]] = {}
    min_id, max_id = 10**9, 0
    seen_count = 0

    cur = conn.execute("SELECT sector_id, family_id, width, depth, height, dna_hash FROM sectors ORDER BY family_id, sector_id")
    struct_pack8 = struct.Struct("<IBBBB").pack_into
    struct_pack4 = struct.Struct("<I").pack_into

    # Track biome fill sequentially using row-by-row assignment
    for sid, fid, w, d, h, dna in cur:
        id_num = int(sid.split("-")[1])
        if id_num < min_id: min_id = id_num
        if id_num > max_id: max_id = id_num
        bid = fid_to_biome[fid]
        pos = biome_cursor[bid]
        biome_cursor[bid] = pos + 1
        chunk_pos = pos // SLOTS_PER_CHUNK
        slot_idx = pos % SLOTS_PER_CHUNK
        chunk_idx = biome_slots[bid][chunk_pos]
        fidx = fid_to_idx[fid]

        # Deterministic visual variation encoded per sector (yaw, scale, tint)
        hv = (id_num * 2654435761) & 0xFFFFFFFF
        yaw_q = (hv >> 24) & 0xFF
        scale_raw = 0.72 + 0.52 * (((hv >> 16) & 0xFF) / 255.0)
        scale_q = max(1, min(255, int(round(scale_raw * 100))))
        tint_q = (hv >> 8) & 0xFF

        off8 = (chunk_idx * SLOTS_PER_CHUNK + slot_idx) * 8
        struct_pack8(chunks_buf, off8, id_num, fidx, yaw_q, scale_q, tint_q)
        if 1 <= id_num <= 5_000_000:
            struct_pack4(rev_buf, (id_num - 1) * 4, (chunk_idx << 10) | slot_idx)

        if fid not in sample_id_by_fid:
            tx = chunk_idx % ATLAS_W
            tz = chunk_idx // ATLAS_W
            sx = slot_idx % CHUNK_DIM
            sz = slot_idx // CHUNK_DIM
            sample_id_by_fid[fid] = sid
            sample_pos_by_fid[fid] = [tx * CHUNK_DIM + sx, tz * CHUNK_DIM + sz, tx, tz]
        seen_count += 1

    conn.close()
    assert seen_count == 5_000_000 and min_id == 1 and max_id == 5_000_000, (seen_count, min_id, max_id)

    (DATA_DIR / "chunks_5m.bin").write_bytes(chunks_buf)
    (DATA_DIR / "id_to_slot.bin").write_bytes(rev_buf)
    print(f"[ATLAS] Verified 5,000,000 exact IDs ({min_id}..{max_id}) in {time.perf_counter()-t0:.2f}s!", flush=True)

    # Biome centroids & world spawn points + overview grid
    biome_idx_map = {b["id"]: i for i, b in enumerate(BIOMES)}
    owner_indices = [biome_idx_map[bid] for bid in flat_owner]
    for b in BIOMES:
        coords = assigned[b["id"]]
        avg_tx = sum(c[0] for c in coords) / len(coords)
        avg_tz = sum(c[1] for c in coords) / len(coords)
        b["center_chunk"] = [round(avg_tx, 1), round(avg_tz, 1)]
        b["spawn_xz"] = [round((avg_tx + 0.5) * CHUNK_DIM, 1), round((avg_tz + 0.5) * CHUNK_DIM, 1)]
        b["sample_id"] = sample_id_by_fid[b["families"][0]]

    # Dominant family per chunk (for crisp color-coded macro-atlas & distant terrain shading)
    chunk_dom_fam = []
    for cidx in range(TOTAL_CHUNKS):
        base = cidx * SLOTS_PER_CHUNK * 8
        # Sample center slot of chunk (representative)
        fidx = chunks_buf[base + 312 * 8 + 4]
        chunk_dom_fam.append(fidx)

    families_out = []
    for i, fid in enumerate(ordered_fids):
        info = fam_info[fid]
        g = glb_by_fid.get(fid, {})
        families_out.append({
            "idx": i,
            "id": fid,
            "group": info["group"],
            "biome": fid_to_biome[fid],
            "category": info["category"],
            "archetype": info["archetype"],
            "title": info["title"],
            "sectors": int(fam_counts.get(fid, 0)),
            "glb": f"assets/glb/{fid}.glb",
            "glb_bytes": g.get("glb_bytes", 0),
            "tris": g.get("tris", 0),
            "prims": g.get("primitives", 0),
            "orig_dims_bu": g.get("orig_dims_bu", [1, 1, 1]),
            "c01": tex_map.get(fid, {}).get("c01", ""),
            "bp01": tex_map.get(fid, {}).get("bp01", ""),
            "sample_id": sample_id_by_fid.get(fid, ""),
            "sample_xz": sample_pos_by_fid.get(fid, [0, 0, 0, 0])[:2],
            "sample_chunk": sample_pos_by_fid.get(fid, [0, 0, 0, 0])[2:],
        })

    showcases = [
        {"id": "W00", "title": "Living World Diorama", "glb": "assets/glb/W00.glb", "c01": tex_map["W00"]["c01"], "bp01": tex_map["W00"]["bp01"], "tris": glb_by_fid.get("W00", {}).get("tris", 0)},
        {"id": "X00", "title": "Mega-City HD Showcase", "glb": "assets/glb/X00.glb", "c01": tex_map["X00"]["c01"], "bp01": tex_map["X00"]["bp01"], "tris": glb_by_fid.get("X00", {}).get("tris", 0)},
    ]

    manifest = {
        "title": "OPO 5M World Atlas",
        "total_sectors": 5_000_000,
        "total_families": 89,
        "total_glb_masters": len(glb_list),
        "total_glb_mb": round(sum(r["glb_bytes"] for r in glb_list) / (1024 * 1024), 2),
        "atlas_w_chunks": ATLAS_W,
        "atlas_h_chunks": ATLAS_H,
        "chunk_dim": CHUNK_DIM,
        "slots_per_chunk": SLOTS_PER_CHUNK,
        "total_chunks": TOTAL_CHUNKS,
        "world_width": ATLAS_W * CHUNK_DIM,
        "world_depth": ATLAS_H * CHUNK_DIM,
        "biomes": BIOMES,
        "families": families_out,
        "showcases": showcases,
    }
    (DATA_DIR / "world_manifest.json").write_text(json.dumps(manifest, separators=(",", ":")), encoding="utf-8")
    (DATA_DIR / "biome_overview.json").write_text(
        json.dumps({"w": ATLAS_W, "h": ATLAS_H, "biomes": owner_indices, "dom_fam": chunk_dom_fam}, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"[ATLAS] DONE in {time.perf_counter()-t0:.2f}s! Manifest + 40 MB chunks + 20 MB reverse lookup ready.")


if __name__ == "__main__":
    main()
