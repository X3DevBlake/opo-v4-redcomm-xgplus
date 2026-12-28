#!/usr/bin/env python3
"""Zero-dependency HTTP/API server for the OPO 5,000,000-Sector Interactive 3D World.

Serves:
  - Static website (web/opo_5m_world/): Three.js 3D world, 91 PBR .glb masters, 91 C01+BP01 textures
  - GET /api/manifest              -> world_manifest.json (9 biomes, 89 families, 2 showcases)
  - GET /api/overview              -> biome_overview.json (100x80 atlas grid)
  - GET /api/chunk?tx=X&tz=Z       -> 625 x 8-byte binary real sector records (<0.5 ms mmap!)
  - GET /api/locate?id=SEC-...     -> O(1) exact world coordinates for any of the 5,000,000 IDs
  - GET /api/sector?id=SEC-...     -> Full SQLite spec + world coordinates
  - GET /api/search?q=...&fam=...  -> Fast PK / family / keyword search across 5,000,000 sectors
  - GET /api/asset/glb?id=SEC-...  -> LIVE compiled unique high-detail binary .glb for ANY sector!
  - GET /api/asset/svg?id=SEC-...  -> Exact extracted real .svg engineering blueprint from ZIP shard
  - GET /api/asset/recipe?id=...   -> Full JSON recipe + world coords + asset links

Usage:
  python3 scripts/world_5m/serve_world_5m.py --port 8790 --host 0.0.0.0
"""
from __future__ import annotations

import argparse
import gzip
import json
import mimetypes
import mmap
import re
import sqlite3
import struct
import sys
import threading
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
WEB = REPO / "web" / "opo_5m_world"
DATA = WEB / "data"
UNIV = REPO / "media" / "universe_5m"
DB_5M = UNIV / "sectors_5m.db"

sys.path.insert(0, str(HERE))
import sector_glb_compiler as sgc

mimetypes.add_type("model/gltf-binary", ".glb")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/octet-stream", ".bin")
mimetypes.add_type("image/svg+xml", ".svg")

ATLAS_W = 100
ATLAS_H = 80
CHUNK_DIM = 25
SLOTS_PER_CHUNK = 625

# Lazy-opened read-only thread-local SQLite + global mmap buffers
_TL = threading.local()
_CHUNKS_MMAP = None
_REV_MMAP = None
_MANIFEST_OBJ = None
_FAM_BY_IDX = []
_FAM_KEYWORDS = []
_BIOME_BY_FAM = {}
_ZIP_LOCK = threading.Lock()
_ZIP_CACHE: dict[str, zipfile.ZipFile] = {}


def _init_globals():
    global _CHUNKS_MMAP, _REV_MMAP, _MANIFEST_OBJ, _FAM_BY_IDX, _FAM_KEYWORDS, _BIOME_BY_FAM
    c_fd = open(DATA / "chunks_5m.bin", "rb")
    r_fd = open(DATA / "id_to_slot.bin", "rb")
    _CHUNKS_MMAP = mmap.mmap(c_fd.fileno(), 0, access=mmap.ACCESS_READ)
    _REV_MMAP = mmap.mmap(r_fd.fileno(), 0, access=mmap.ACCESS_READ)
    _MANIFEST_OBJ = json.loads((DATA / "world_manifest.json").read_text(encoding="utf-8"))
    _FAM_BY_IDX = [f["id"] for f in _MANIFEST_OBJ["families"]]
    _FAM_KEYWORDS = [
        (f["id"], f"{f['id']} {f['archetype']} {f['title']} {f['category']}".lower())
        for f in _MANIFEST_OBJ["families"]
    ]
    for b in _MANIFEST_OBJ["biomes"]:
        for fid in b["families"]:
            _BIOME_BY_FAM[fid] = b["id"]


def _db() -> sqlite3.Connection:
    conn = getattr(_TL, "conn", None)
    if conn is None:
        conn = sqlite3.connect(f"file:{DB_5M}?mode=ro", uri=True, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        _TL.conn = conn
    return conn


def _fmt_sid(n: int) -> str:
    return f"SEC-{n:05d}" if n < 100000 else f"SEC-{n:07d}"


def _locate_num(id_num: int) -> dict | None:
    if not (1 <= id_num <= 5_000_000):
        return None
    packed = struct.unpack_from("<I", _REV_MMAP, (id_num - 1) * 4)[0]
    chunk_idx = packed >> 10
    slot_idx = packed & 0x3FF
    tx = chunk_idx % ATLAS_W
    tz = chunk_idx // ATLAS_W
    sx = slot_idx % CHUNK_DIM
    sz = slot_idx // CHUNK_DIM
    off8 = (chunk_idx * SLOTS_PER_CHUNK + slot_idx) * 8
    _, fidx, yaw_q, scale_q, tint_q = struct.unpack_from("<IBBBB", _CHUNKS_MMAP, off8)
    fid = _FAM_BY_IDX[fidx]
    return {
        "id_num": id_num,
        "sector_id": _fmt_sid(id_num),
        "tx": tx,
        "tz": tz,
        "slot": slot_idx,
        "world_x": tx * CHUNK_DIM + sx,
        "world_z": tz * CHUNK_DIM + sz,
        "fam_idx": fidx,
        "family_id": fid,
        "biome_id": _BIOME_BY_FAM.get(fid, "foundry"),
        "yaw_rad": round((yaw_q / 255.0) * 6.283185, 4),
        "scale": round(scale_q / 100.0, 3),
        "tint_q": tint_q,
    }


def _fetch_sector_row(sid_raw: str) -> dict | None:
    sid = sid_raw.strip().upper()
    row = _db().execute("SELECT * FROM sectors WHERE sector_id = ?", (sid,)).fetchone()
    if row:
        return dict(row)
    # Try normalized padding (e.g. SEC-42 -> SEC-00042, SEC-5000000 -> SEC-5000000)
    m = re.match(r"^(?:SEC-)?(\d+)$", sid)
    if m:
        n = int(m.group(1))
        for cand in (f"SEC-{n:05d}", f"SEC-{n:07d}", f"SEC-{n:06d}"):
            row = _db().execute("SELECT * FROM sectors WHERE sector_id = ?", (cand,)).fetchone()
            if row:
                return dict(row)
    return None


def _read_svg(pack_rel: str, member: str) -> bytes:
    with _ZIP_LOCK:
        zf = _ZIP_CACHE.get(pack_rel)
        if zf is None:
            if len(_ZIP_CACHE) > 24:
                oldest = next(iter(_ZIP_CACHE))
                try:
                    _ZIP_CACHE.pop(oldest).close()
                except Exception:
                    pass
            zf = zipfile.ZipFile(UNIV / pack_rel, "r")
            _ZIP_CACHE[pack_rel] = zf
        return zf.read(member)


class WorldHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def _send(self, body: bytes, ctype: str, status: int = 200, extra: dict | None = None, allow_gzip: bool = False):
        headers = {"Content-Type": ctype, "Cache-Control": "no-cache" if ctype.startswith("text/html") else "public, max-age=3600"}
        if extra:
            headers.update(extra)
        if allow_gzip and len(body) > 2048 and "gzip" in (self.headers.get("Accept-Encoding") or ""):
            body = gzip.compress(body, compresslevel=4)
            headers["Content-Encoding"] = "gzip"
        headers["Content-Length"] = str(len(body))
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, obj, status: int = 200, allow_gzip: bool = True):
        self._send(json.dumps(obj, separators=(",", ":")).encode("utf-8"), "application/json; charset=utf-8", status=status, allow_gzip=allow_gzip)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/manifest":
            return self._send((DATA / "world_manifest.json").read_bytes(), "application/json; charset=utf-8", allow_gzip=True)

        if path == "/api/overview":
            return self._send((DATA / "biome_overview.json").read_bytes(), "application/json; charset=utf-8", allow_gzip=True)

        if path == "/api/chunk":
            try:
                tx = int((qs.get("tx") or ["0"])[0])
                tz = int((qs.get("tz") or ["0"])[0])
            except ValueError:
                return self._send_json({"error": "bad coords"}, 400)
            if not (0 <= tx < ATLAS_W and 0 <= tz < ATLAS_H):
                return self._send(b"", "application/octet-stream")
            cidx = tz * ATLAS_W + tx
            start = cidx * SLOTS_PER_CHUNK * 8
            raw = _CHUNKS_MMAP[start:start + SLOTS_PER_CHUNK * 8]
            return self._send(raw, "application/octet-stream", extra={"X-Chunk-Idx": str(cidx), "X-Chunk-Count": str(SLOTS_PER_CHUNK)})

        if path == "/api/locate":
            sid = (qs.get("id") or [""])[0].strip().upper()
            m = re.match(r"^(?:SEC-)?(\d+)$", sid)
            if not m:
                return self._send_json({"error": "invalid id"}, 400)
            loc = _locate_num(int(m.group(1)))
            if not loc:
                return self._send_json({"error": "not found"}, 404)
            return self._send_json(loc)

        if path == "/api/sector":
            sid = (qs.get("id") or [""])[0]
            rec = _fetch_sector_row(sid)
            if not rec:
                return self._send_json({"error": "sector not found"}, 404)
            loc = _locate_num(int(rec["sector_id"].split("-")[1]))
            rec["world"] = loc
            rec["glb_url"] = f"/api/asset/glb?id={rec['sector_id']}&inline=1"
            rec["glb_dl_url"] = f"/api/asset/glb?id={rec['sector_id']}"
            rec["svg_url"] = f"/api/asset/svg?id={rec['sector_id']}"
            rec["svg_dl_url"] = f"/api/asset/svg?id={rec['sector_id']}&dl=1"
            return self._send_json(rec)

        if path == "/api/search":
            q = (qs.get("q") or [""])[0].strip()
            fam = (qs.get("fam") or [""])[0].strip().upper()
            biome = (qs.get("biome") or [""])[0].strip().lower()
            limit = max(1, min(80, int((qs.get("limit") or ["30"])[0])))
            cols = "sector_id,family_id,category,archetype,product_name,width,depth,height,unit,standard_code,data_source,dna_hash"

            # 1. Exact ID / numeric search (instant O(1) PK hit!)
            m = re.match(r"^(?:SEC-)?(\d+)$", q.strip().upper())
            if m:
                rec = _fetch_sector_row(q)
                rows = [rec] if rec else []
            elif fam:
                if q:
                    rows = [dict(r) for r in _db().execute(
                        f"SELECT {cols} FROM sectors WHERE family_id=? AND (product_name LIKE ? OR standard_code LIKE ? OR dna_hash LIKE ?) LIMIT ?",
                        (fam, f"%{q}%", f"%{q}%", f"%{q}%", limit),
                    ).fetchall()]
                else:
                    rows = [dict(r) for r in _db().execute(
                        f"SELECT {cols} FROM sectors WHERE family_id=? LIMIT ?",
                        (fam, limit),
                    ).fetchall()]
            elif q:
                ql = q.lower()
                matched_fams = [fid for fid, blob in _FAM_KEYWORDS if ql in blob]
                rows = []
                if matched_fams:
                    per = max(3, limit // len(matched_fams))
                    for fid in matched_fams[:8]:
                        part = _db().execute(f"SELECT {cols} FROM sectors WHERE family_id=? LIMIT ?", (fid, per)).fetchall()
                        rows.extend(dict(r) for r in part)
                        if len(rows) >= limit:
                            rows = rows[:limit]
                            break
                if not rows:
                    rows = [dict(r) for r in _db().execute(
                        f"SELECT {cols} FROM sectors WHERE product_name LIKE ? OR standard_code LIKE ? OR materials LIKE ? LIMIT ?",
                        (f"%{q}%", f"%{q}%", f"%{q}%", limit),
                    ).fetchall()]
            elif biome:
                bfams = [f for f, bid in _BIOME_BY_FAM.items() if bid == biome]
                rows = []
                if bfams:
                    per = max(2, limit // len(bfams))
                    for fid in bfams:
                        part = _db().execute(f"SELECT {cols} FROM sectors WHERE family_id=? LIMIT ?", (fid, per)).fetchall()
                        rows.extend(dict(r) for r in part)
                        if len(rows) >= limit:
                            rows = rows[:limit]
                            break
            else:
                rows = []
                for fid in ("S01", "W07", "X02", "X10", "X11", "X18", "X25", "X30", "X31", "X32"):
                    r = _db().execute(f"SELECT {cols} FROM sectors WHERE family_id=? LIMIT 2", (fid,)).fetchall()
                    rows.extend(dict(x) for x in r)

            for r in rows:
                loc = _locate_num(int(r["sector_id"].split("-")[1]))
                if loc:
                    r["tx"], r["tz"], r["world_x"], r["world_z"], r["biome_id"] = loc["tx"], loc["tz"], loc["world_x"], loc["world_z"], loc["biome_id"]
            return self._send_json({"count": len(rows), "items": rows})

        if path == "/api/asset/glb":
            sid = (qs.get("id") or [""])[0]
            rec = _fetch_sector_row(sid)
            if not rec:
                return self._send_json({"error": "sector not found"}, 404)
            inline = (qs.get("inline") or [""])[0] == "1"
            glb_bytes = sgc.compile_sector_glb(rec, include_plinth=True)
            extra = {"X-OPO-Sector": rec["sector_id"], "X-OPO-Family": rec["family_id"]}
            if not inline:
                extra["Content-Disposition"] = f'attachment; filename="{rec["sector_id"]}_{rec["family_id"]}.glb"'
            return self._send(glb_bytes, "model/gltf-binary", extra=extra)

        if path == "/api/asset/svg":
            sid = (qs.get("id") or [""])[0]
            rec = _fetch_sector_row(sid)
            if not rec:
                return self._send_json({"error": "sector not found"}, 404)
            svg_bytes = _read_svg(rec["pack_rel_path"], rec["svg_member"])
            dl = (qs.get("dl") or [""])[0] == "1"
            extra = {"Content-Disposition": f'attachment; filename="{rec["svg_member"]}"'} if dl else {}
            return self._send(svg_bytes, "image/svg+xml; charset=utf-8", extra=extra, allow_gzip=True)

        if path == "/api/asset/recipe":
            sid = (qs.get("id") or [""])[0]
            rec = _fetch_sector_row(sid)
            if not rec:
                return self._send_json({"error": "sector not found"}, 404)
            rec["world"] = _locate_num(int(rec["sector_id"].split("-")[1]))
            rec["assets"] = {
                "unique_glb": f"/api/asset/glb?id={rec['sector_id']}",
                "master_glb": f"/assets/glb/{rec['family_id']}.glb",
                "unique_svg": f"/api/asset/svg?id={rec['sector_id']}",
                "c01_render": f"/assets/tex/{rec['family_id']}_c01.jpg",
                "bp01_sheet": f"/assets/tex/{rec['family_id']}_bp01.jpg",
            }
            return self._send(
                json.dumps(rec, indent=2).encode("utf-8"),
                "application/json; charset=utf-8",
                extra={"Content-Disposition": f'attachment; filename="{rec["sector_id"]}_recipe.json"'},
            )

        # Static file serving
        rel = "index.html" if path in ("/", "") else urllib.parse.unquote(path.lstrip("/"))
        fp = (WEB / rel).resolve()
        if not str(fp).startswith(str(WEB.resolve())) or not fp.is_file():
            return self._send_json({"error": "not found"}, 404)
        ctype = mimetypes.guess_type(str(fp))[0] or "application/octet-stream"
        allow_gz = fp.suffix in (".js", ".css", ".html", ".json", ".svg")
        return self._send(fp.read_bytes(), ctype, allow_gzip=allow_gz)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8790)
    args = ap.parse_args()
    _init_globals()
    srv = ThreadingHTTPServer((args.host, args.port), WorldHandler)
    print(f"[OPO-5M-WORLD] Serving ALL 5,000,000 interactive assets on http://{args.host}:{args.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
