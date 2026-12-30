#!/usr/bin/env python3
"""Zero-dependency HTTP browser & live SVG streamer for ALL 5,000,000 sectors (89 families).

Usage (on a local clone): python3 scripts/universe_5m/serve_5m.py --port 8780
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent / "media" / "universe_5m"
DB = ROOT / "sectors_5m.db"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if parsed.path.startswith("/_archetypes/"):
            fp = (ROOT / parsed.path.lstrip("/")).resolve()
            if fp.exists() and str(fp).endswith((".png", ".jpg")):
                self._send(fp.read_bytes(), "image/png" if fp.suffix == ".png" else "image/jpeg")
                return
            self.send_error(404)
            return
        if parsed.path == "/svg":
            sid = (qs.get("id") or [""])[0]
            conn = sqlite3.connect(str(DB))
            row = conn.execute("SELECT pack_rel_path, svg_member FROM sectors WHERE sector_id=?", (sid,)).fetchone()
            conn.close()
            if not row:
                self.send_error(404)
                return
            with zipfile.ZipFile(ROOT / row[0], "r") as zf:
                self._send(zf.read(row[1]), "image/svg+xml; charset=utf-8")
            return
        if parsed.path == "/api/search":
            q = (qs.get("q") or [""])[0].strip()
            fam = (qs.get("fam") or [""])[0].strip()
            limit = min(200, int((qs.get("limit") or ["50"])[0]))
            sql = "SELECT sector_id,family_id,category,archetype,product_name,width,depth,height,unit,standard_code,data_source FROM sectors WHERE 1=1"
            params = []
            if fam:
                sql += " AND family_id=?"
                params.append(fam)
            if q:
                sql += " AND (sector_id LIKE ? OR product_name LIKE ? OR standard_code LIKE ?)"
                like = f"%{q}%"
                params.extend([like, like, like])
            sql += f" LIMIT {limit}"
            conn = sqlite3.connect(str(DB))
            conn.row_factory = sqlite3.Row
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
            conn.close()
            self._send(json.dumps(rows).encode("utf-8"), "application/json")
            return
        html_doc = """<!doctype html><html><head><meta charset="utf-8"><title>OPO 5M Unified Server</title>
        <style>body{font-family:system-ui;background:#061121;color:#eaf2fc;margin:24px}input{padding:8px;background:#0c203b;color:#fff;border:1px solid #244775;border-radius:6px}table{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}td,th{padding:6px 8px;border-bottom:1px solid #1a375e;text-align:left}a{color:#58a6ff}</style></head>
        <body><h1>OPO 5,000,000 Unified HD Sector Browser (89 Families)</h1>
        <input id="q" placeholder="Search tokamak, dam, piano, DNA, volcano, aurora, air bridge..." size="46">
        <input id="f" placeholder="Family (X02, X30, W07, S01...)" size="18">
        <button onclick="go()">Search</button>
        <table id="t"><thead><tr><th>ID</th><th>Fam</th><th>Category</th><th>Product</th><th>Dims</th><th>Standard</th><th>SVG</th></tr></thead><tbody></tbody></table>
        <script>const esc=s=>String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;');async function go(){const r=await fetch(`/api/search?q=${encodeURIComponent(q.value)}&fam=${encodeURIComponent(f.value)}`);const d=await r.json();document.querySelector('#t tbody').innerHTML=d.map(x=>`<tr><td>${esc(x.sector_id)}</td><td>${esc(x.family_id)}</td><td>${esc(x.category)}</td><td>${esc(x.product_name)}</td><td>${esc(x.width)}×${esc(x.depth)}×${esc(x.height)} ${esc(x.unit)}</td><td>${esc(x.standard_code)}</td><td><a target="_blank" href="/svg?id=${encodeURIComponent(x.sector_id)}">Open SVG</a></td></tr>`).join('');}go();</script></body></html>"""
        self._send(html_doc.encode("utf-8"), "text/html; charset=utf-8")

    def _send(self, body: bytes, ctype: str):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8780)
    args = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Serving 5,000,000 sectors on http://127.0.0.1:{args.port}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
