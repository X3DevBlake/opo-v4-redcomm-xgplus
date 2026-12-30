#!/usr/bin/env python3
"""Zero-dependency HTTP browser for all 100,000 OPO sectors & Prussian-navy SVG blueprints.

Usage:
  python3 scripts/cad_studio/serve_100k.py [--port 8765]
Opens search API over media/code_cad_studio/all_100k_blueprints/sectors_100k.db and
serves all 100,000 individual blueprints/Sxx/SEC-xxxxx_BP01.svg files directly.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent / "media" / "code_cad_studio" / "all_100k_blueprints"
DB_PATH = ROOT / "sectors_100k.db"

INDEX_HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>OPO 100K Sector Blueprint Server</title>
<style>
  body{margin:0;font-family:system-ui,sans-serif;background:#071528;color:#EAF2FC}
  header{padding:14px 20px;background:#0B2545;border-bottom:1px solid #2A5282;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
  input,select,button{background:#071528;color:#EAF2FC;border:1px solid #356095;border-radius:6px;padding:7px 10px;font-size:13px}
  button{background:#2563EB;border-color:#2563EB;cursor:pointer;font-weight:600}
  main{display:grid;grid-template-columns:360px 1fr;height:calc(100vh - 60px)}
  #list{overflow-y:auto;border-right:1px solid #21436C;padding:8px}
  .row{padding:8px 10px;border-bottom:1px solid #132C4A;cursor:pointer}
  .row:hover,.row.sel{background:#12315A}
  .sid{font-weight:700;color:#7CC4FF;font-size:12px}
  .nm{font-size:12px;color:#DCEEFF}
  .meta{font-size:10.5px;color:#8EB1D6}
  #view{padding:14px;overflow-y:auto}
  .pair{display:grid;grid-template-columns:1fr 1.6fr;gap:12px;margin-top:10px}
  .pair img,.pair object{width:100%;border:1px solid #274B78;border-radius:8px;background:#05101F}
</style></head><body>
<header>
  <strong>OPO 100K Blueprints</strong>
  <input id="q" placeholder="Search SEC-40003, Heat Pump, Drone..." size="28">
  <select id="dom"><option value="">All S01–S25</option></select>
  <select id="src"><option value="">All Sources</option><option value="DRIVE_CATALOG_V01">DRIVE_CATALOG_V01 (50k)</option><option value="QUEUED_SLOT_100K">QUEUED_SLOT_100K (50k)</option></select>
  <button onclick="search()">Search</button>
  <span id="stat" style="font-size:12px;color:#9AB8DB"></span>
</header>
<main><div id="list"></div><div id="view"><p style="color:#9AB8DB">Select any sector from the list to view its C01 3D concept master + unique #0B2545 SVG blueprint.</p></div></main>
<script>
const domSel=document.getElementById('dom');
for(let i=1;i<=25;i++){const s='S'+String(i).padStart(2,'0');domSel.innerHTML+=`<option>${s}</option>`;}
async function search(){
  const q=encodeURIComponent(document.getElementById('q').value);
  const d=encodeURIComponent(domSel.value);
  const s=encodeURIComponent(document.getElementById('src').value);
  const res=await (await fetch(`/api/search?q=${q}&domain=${d}&source=${s}&limit=80`)).json();
  document.getElementById('stat').textContent=`${res.total.toLocaleString()} matches (showing ${res.items.length})`;
  const list=document.getElementById('list'); list.innerHTML='';
  res.items.forEach(it=>{
    const el=document.createElement('div'); el.className='row';
    el.innerHTML=`<div class="sid">${it.sector_id} · ${it.domain_id} · ${it.archetype}</div><div class="nm">${it.product_name}</div><div class="meta">${it.data_source} · ${it.width_mm}×${it.depth_mm}×${it.height_mm} mm</div>`;
    el.onclick=()=>show(it,el); list.appendChild(el);
  });
}
function show(it,el){
  document.querySelectorAll('.row').forEach(r=>r.classList.remove('sel')); el.classList.add('sel');
  document.getElementById('view').innerHTML=`<h3 style="margin:0 0 4px">${it.sector_id} — ${it.product_name}</h3><div class="meta">${it.pillar} | ${it.swarm} | ${it.tier} | ${it.data_source} | <a style="color:#7CC4FF" href="/files/${it.svg_rel_path}" target="_blank">Open raw SVG ↗</a></div><div class="pair"><div><img src="/files/${it.concept_rel_path}"></div><div><img src="/files/${it.svg_rel_path}"></div></div>`;
}
search();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            data = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == "/api/search":
            qs = parse_qs(parsed.query)
            q = (qs.get("q", [""])[0]).strip()
            dom = (qs.get("domain", [""])[0]).strip()
            src = (qs.get("source", [""])[0]).strip()
            lim = min(200, max(1, int(qs.get("limit", ["80"])[0])))
            where, params = [], []
            if q:
                where.append("(sector_id LIKE ? OR product_name LIKE ? OR pillar LIKE ? OR archetype LIKE ?)")
                like = f"%{q}%"
                params.extend([like, like, like, like])
            if dom:
                where.append("domain_id = ?")
                params.append(dom)
            if src:
                where.append("data_source = ?")
                params.append(src)
            wc = ("WHERE " + " AND ".join(where)) if where else ""
            conn = sqlite3.connect(str(DB_PATH))
            conn.row_factory = sqlite3.Row
            total = conn.execute(f"SELECT COUNT(*) FROM sectors {wc}", params).fetchone()[0]
            rows = [dict(r) for r in conn.execute(f"SELECT * FROM sectors {wc} LIMIT ?", params + [lim]).fetchall()]
            conn.close()
            payload = json.dumps({"total": total, "items": rows}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if parsed.path.startswith("/files/"):
            rel = parsed.path[len("/files/"):]
            target = (ROOT / rel).resolve()
            if not str(target).startswith(str(ROOT.resolve())) or not target.is_file():
                self.send_error(404)
                return
            mime = "image/svg+xml" if target.suffix == ".svg" else (mimetypes.guess_type(str(target))[0] or "application/octet-stream")
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_error(404)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    print(f"Serving 100,000 OPO blueprints on http://127.0.0.1:{args.port} (DB: {DB_PATH})")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
