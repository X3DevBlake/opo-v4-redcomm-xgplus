#!/usr/bin/env python3
"""Build self-contained HTML explorer artifact for the 5,000,000-sector OPO Universe HD."""
from __future__ import annotations

import base64
import html
import io
import json
import sqlite3
import sys
import zipfile
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
ROOT = REPO / "media" / "universe_5m"
MASTERS = ROOT / "masters"
DB = ROOT / "sectors_5m.db"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "cad_studio"))
import blueprint_compositor as bc
import wave2_taxonomy as wt2


def b64(p: Path, max_w: int = 440, q: int = 74) -> str:
    im = Image.open(p).convert("RGB")
    if im.width > max_w:
        im = im.resize((max_w, int(im.height * max_w / im.width)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def main():
    out_html = Path(sys.argv[1])
    mf = json.loads((ROOT / "factory_5m_manifest.json").read_text())

    # Rasterize 6 real HD 1920x1200 SVGs extracted directly from packs/X*.zip!
    spot_ids = ["SEC-2500001", "SEC-2600000", "SEC-3200000", "SEC-3900000", "SEC-4820000", "SEC-5000000"]
    sp_dir = ROOT / "_spotcheck"
    sp_dir.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB))
    conn.row_factory = sqlite3.Row
    spots, pairs = [], []
    for sid in spot_ids:
        row = conn.execute("SELECT * FROM sectors WHERE sector_id=?", (sid,)).fetchone()
        if not row:
            continue
        d = dict(row)
        with zipfile.ZipFile(ROOT / d["pack_rel_path"], "r") as zf:
            sb = zf.read(d["svg_member"])
        sp_svg = sp_dir / d["svg_member"]
        sp_svg.write_bytes(sb)
        sp_jpg = sp_dir / f"{sid}.jpg"
        pairs.append((sp_svg, sp_jpg))
        d["jpg"] = str(sp_jpg)
        spots.append(d)

    # 890-row sample (10 per family across ALL 89 families!)
    rows = []
    for prefix, mx in (("S", 25), ("W", 32), ("X", 32)):
        for i in range(1, mx + 1):
            fid = f"{prefix}{i:02d}"
            rows.extend([dict(r) for r in conn.execute(
                "SELECT sector_id,family_id,category,archetype,product_name,width,depth,height,unit,standard_code,dna_hash,data_source FROM sectors WHERE family_id=? LIMIT 10", (fid,)
            ).fetchall()])
    conn.close()

    bc.rasterize_svgs_with_playwright(pairs, w=1920, h=1200)

    max_c = max(mf["category_counts"].values())
    cat_bars = "".join(
        f'<div class="bar-row"><span class="bl">{html.escape(k)}</span><div class="bt"><div class="bf" style="width:{100*v/max_c:.1f}%"></div></div><span class="bv">{v:,}</span></div>'
        for k, v in mf["category_counts"].items()
    )

    cards = []
    for i in range(1, 33):
        fid = f"X{i:02d}"
        info = wt2.WAVE2_FAMILIES[fid]
        cards.append(
            f'<div class="card"><div class="ch"><span class="badge">{fid}</span> <strong>{html.escape(info["label"])}</strong> <span class="cnt">78,125 HD</span></div>'
            f'<div class="pair"><img src="{b64(MASTERS/f"{fid}_C01.jpg", 420, 74)}"><img src="{b64(MASTERS/f"{fid}_BP01.jpg", 420, 74)}"></div>'
            f'<div class="cf">{html.escape(info["std"])} · {html.escape(info["finish"])}</div></div>'
        )

    spot_html = "".join(
        f'<figure><img src="{b64(Path(s["jpg"]), 560, 78)}"><figcaption><span class="badge">{html.escape(s["sector_id"])}</span> <strong>{html.escape(s["family_id"])}</strong> — {html.escape(s["product_name"])} <em>(DNA {html.escape(s["dna_hash"])})</em></figcaption></figure>'
        for s in spots
    )

    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OPO 5M Unified Universe HD — All 5,000,000 Code-CAD Sectors</title>
<style>
  :root{{--bg:#050E1C;--panel:#0B1E38;--border:#244B7D;--text:#EDF4FD;--muted:#98B8DC;--accent:#58A6FF;--gold:#F5B73B}}
  *{{box-sizing:border-box}} body{{margin:0;font-family:system-ui,-apple-system,sans-serif;background:radial-gradient(circle at 20% 0%,#123462,#050E1C 62%);color:var(--text)}}
  header,main{{max-width:1440px;margin:0 auto;padding:20px 24px}}
  header{{border-bottom:1px solid var(--border)}} h1{{margin:0 0 6px;font-size:1.62rem}}
  .sub{{color:var(--muted);margin:0;font-size:.9rem;line-height:1.45}}
  .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:12px;margin:18px 0 24px}}
  .kpi{{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:12px 14px}}
  .kpi .v{{font-size:1.35rem;font-weight:700;color:#fff}} .kpi .k{{font-size:.72rem;color:var(--muted);text-transform:uppercase}}
  h2{{font-size:1.15rem;border-left:3px solid var(--accent);padding-left:10px;margin:28px 0 12px}}
  .hero{{display:grid;grid-template-columns:1fr 1fr;gap:14px;background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:12px}}
  .hero img{{width:100%;border-radius:8px;cursor:zoom-in;display:block}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:14px}}
  .card,figure{{margin:0;background:var(--panel);border:1px solid var(--border);border-radius:10px;overflow:hidden}}
  .ch{{padding:8px 10px;display:flex;align-items:center;gap:8px;font-size:.82rem;border-bottom:1px solid #163052}}
  .cnt{{margin-left:auto;color:var(--gold);font-size:.71rem;font-weight:700}}
  .pair{{display:grid;grid-template-columns:1fr 1fr;gap:2px;background:#071528}}
  .pair img,figure img{{width:100%;display:block;cursor:zoom-in}}
  .cf,figcaption{{padding:6px 10px;font-size:.74rem;color:var(--muted)}}
  .badge{{background:#184A80;color:#fff;padding:2px 6px;border-radius:4px;font-weight:700;font-size:.69rem}}
  .bars{{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:14px}}
  .bar-row{{display:grid;grid-template-columns:270px 1fr 95px;gap:10px;align-items:center;margin:5px 0;font-size:.81rem}}
  .bt{{background:#081629;height:13px;border-radius:6px;overflow:hidden}} .bf{{background:linear-gradient(90deg,#2563EB,#58A6FF);height:100%}}
  .bv{{text-align:right;color:var(--muted);font-variant-numeric:tabular-nums}}
  input{{background:var(--panel);border:1px solid var(--border);color:var(--text);padding:8px 12px;border-radius:8px;width:100%;max-width:480px;margin-bottom:10px}}
  table{{width:100%;border-collapse:collapse;font-size:.76rem;background:var(--panel);border:1px solid var(--border)}}
  th,td{{padding:6px 8px;border-bottom:1px solid #163052;text-align:left}} th{{color:#A8CFEF;background:#0F2A4A}}
  code{{background:#081629;padding:2px 5px;border-radius:4px;font-size:.78rem}}
  dialog{{border:1px solid var(--border);background:#040B16;border-radius:12px;padding:10px;max-width:95vw}} dialog::backdrop{{background:rgba(2,7,14,.88)}} dialog img{{max-width:90vw;max-height:85vh;display:block}}
  @media(max-width:900px){{.hero{{grid-template-columns:1fr}}}}
</style></head><body>
<header>
  <h1>OPO 5M Unified Universe HD — 5,000,000 Real-Code Sectors</h1>
  <p class="sub">Zero GPU · Zero <code>image_gen</code>. Merged <strong>2,500,000 Wave 1 sectors</strong> (<code>S01–S25</code> + <code>W01–W32</code>) + <strong>2,500,000 NEW high-detail Wave 2 sectors</strong> (<code>X01–X32</code>, 1920×1200 HD SVGs w/ ISO/ASTM, surface finish, temp, mass, LOD &amp; DNA hash) = <strong>{mf['total_sectors']:,} total sectors across {mf['total_families']} 3D families</strong>.</p>
</header>
<main>
  <section class="kpis">
    <div class="kpi"><div class="v">{mf['total_sectors']:,}</div><div class="k">Total unified sectors</div></div>
    <div class="kpi"><div class="v">{mf['total_svg_blueprints_packed']:,}</div><div class="k">Real SVG files packed</div></div>
    <div class="kpi"><div class="v">{mf['total_families']}</div><div class="k">3D Families (25S+32W+32X)</div></div>
    <div class="kpi"><div class="v">{mf['combined_packs_mb']/1024:.1f} GB</div><div class="k">89 ZIP SVG Packs total</div></div>
    <div class="kpi"><div class="v">{mf['sqlite_5m_db_mb']/1024:.2f} GB</div><div class="k">Indexed SQLite 5M DB</div></div>
    <div class="kpi"><div class="v">{mf['total_elapsed_seconds']:.0f}s</div><div class="k">Wave 2 build (4 vCPU)</div></div>
  </section>

  <h2>Flagship Wave 2 High-Detail Showcase (X00 Mega-City — 1280×800 @ 24 spp)</h2>
  <div class="hero">
    <img src="{b64(MASTERS/'X00_C01.jpg', 820, 82)}" alt="X00 Concept">
    <img src="{b64(MASTERS/'X00_BP01.jpg', 820, 82)}" alt="X00 HD Blueprint">
  </div>
  <p class="sub" style="margin-top:6px">Container cargo ship · offshore wind turbine · maglev elevated line · erupting volcano · tokamak fusion ring · patina copper rotunda · skyscrapers · glowing air bridge + eVTOL · aurora borealis ribbons (100% Blender 4.0 Cycles pure code).</p>

  <h2>Category Distribution Across All 5,000,000 Sectors (89 Families)</h2>
  <div class="bars">{cat_bars}</div>

  <h2>All 32 New High-Detail Wave 2 Families (X01–X32 · 1920×1200 HD Blueprints)</h2>
  <div class="grid">{''.join(cards)}</div>

  <h2>1920×1200 HD Spot-Checks Extracted Straight from X*.zip Packs</h2>
  <div class="grid">{spot_html}</div>

  <h2>Sample Searchable Master Catalog (890 Rows · 10 per Family Across ALL 89 Families)</h2>
  <p class="sub" style="margin-bottom:8px">Local clone server: <code>python3 scripts/universe_5m/serve_5m.py --port 8780</code> · Extract any ID: <code>python3 scripts/universe_5m/export_5m_sector.py --id SEC-4820000 --out /tmp/sec</code></p>
  <input id="fq" placeholder="Filter 890 samples (tokamak, dam, piano, DNA, volcano, aurora, reef, SEC-5000000...)">
  <table id="tbl"><thead><tr><th>Sector</th><th>Fam</th><th>Category</th><th>Product Name</th><th>Envelope</th><th>Standard</th><th>DNA</th><th>Source</th></tr></thead><tbody></tbody></table>
</main>
<dialog id="lb"><img id="li"></dialog>
<script>
const ROWS = {json.dumps(rows)};
const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const tb = document.querySelector('#tbl tbody');
function render(q){{
  q = (q||'').toLowerCase();
  const f = ROWS.filter(r => !q || (r.sector_id+r.family_id+r.category+r.archetype+r.product_name+r.standard_code+r.dna_hash+r.data_source).toLowerCase().includes(q));
  tb.innerHTML = f.slice(0,180).map(r => `<tr><td><code>${{esc(r.sector_id)}}</code></td><td>${{esc(r.family_id)}}</td><td>${{esc(r.category)}}</td><td>${{esc(r.product_name)}}</td><td>${{esc(r.width)}}×${{esc(r.depth)}}×${{esc(r.height)}} ${{esc(r.unit)}}</td><td>${{esc(r.standard_code)}}</td><td><code>${{esc(r.dna_hash||'-')}}</code></td><td>${{esc(r.data_source)}}</td></tr>`).join('');
}}
document.getElementById('fq').addEventListener('input', e => render(e.target.value));
render('');
const lb=document.getElementById('lb'), li=document.getElementById('li');
document.querySelectorAll('img').forEach(im => im.onclick = () => {{ li.src = im.src; lb.showModal(); }});
lb.onclick = () => lb.close();
</script></body></html>"""
    out_html.write_text(doc, encoding="utf-8")
    print(f"Wrote 5M HD explorer -> {out_html} ({out_html.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
