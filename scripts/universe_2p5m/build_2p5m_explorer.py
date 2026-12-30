#!/usr/bin/env python3
"""Build self-contained HTML explorer artifact for the unified 2,500,000-sector OPO Universe.

Embeds:
  - Flagship W00 Living World Diorama (Studio C01 + Prussian-Navy Blueprint BP01)
  - All 32 procedural world families (W01-W32) Studio C01 + Blueprint BP01 (64 images)
  - Spot-check SVGs extracted straight from packs/*.zip and rasterized via Playwright
  - Category & family distribution bars across all 2,500,000 sectors (57 families)
  - Searchable 570-row index sample (10 rows per family across S01-S25 + W01-W32)
"""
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
ROOT = REPO / "media" / "universe_2p5m"
MASTERS = ROOT / "masters"
DB = ROOT / "sectors_2p5m.db"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "cad_studio"))
import blueprint_compositor as bc
import world_taxonomy as wt


def b64(p: Path, max_w: int = 440, q: int = 74) -> str:
    im = Image.open(p).convert("RGB")
    if im.width > max_w:
        im = im.resize((max_w, int(im.height * max_w / im.width)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def main():
    out_html = Path(sys.argv[1])
    manifest = json.loads((ROOT / "factory_2p5m_manifest.json").read_text())

    # Extract 6 spot-check SVGs straight out of the 2.5M ZIP shard archives & rasterize them!
    spot_ids = ["SEC-00001", "SEC-01865", "SEC-0560000", "SEC-0860000", "SEC-2360000", "SEC-2499999"]
    spot_dir = ROOT / "_spotcheck"
    spot_dir.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB))
    conn.row_factory = sqlite3.Row
    spot_meta = []
    pairs = []
    for sid in spot_ids:
        row = conn.execute("SELECT * FROM sectors WHERE sector_id=?", (sid,)).fetchone()
        if not row:
            continue
        d = dict(row)
        with zipfile.ZipFile(ROOT / d["pack_rel_path"], "r") as zf:
            svg_bytes = zf.read(d["svg_member"])
        # Rewrite relative ../_archetypes/ -> _archetypes/ inside spotcheck dir? Better place in ROOT/_spotcheck_svg so ../_archetypes resolves!
        sp_svg = spot_dir / d["svg_member"]
        sp_svg.write_bytes(svg_bytes)
        sp_jpg = spot_dir / f"{sid}.jpg"
        pairs.append((sp_svg, sp_jpg))
        d["jpg"] = str(sp_jpg)
        spot_meta.append(d)

    # Sample 570 rows (10 per family across ALL 57 families)
    sample_rows = []
    for i in range(1, 26):
        fid = f"S{i:02d}"
        sample_rows.extend([dict(r) for r in conn.execute("SELECT sector_id,family_id,category,archetype,product_name,width,depth,height,unit,data_source FROM sectors WHERE family_id=? LIMIT 10", (fid,)).fetchall()])
    for i in range(1, 33):
        fid = f"W{i:02d}"
        sample_rows.extend([dict(r) for r in conn.execute("SELECT sector_id,family_id,category,archetype,product_name,width,depth,height,unit,data_source FROM sectors WHERE family_id=? LIMIT 10", (fid,)).fetchall()])
    conn.close()

    bc.rasterize_svgs_with_playwright(pairs, w=1600, h=1000)

    # Category bars
    max_cat = max(manifest["category_counts"].values())
    cat_bars = "".join(
        f'<div class="bar-row"><span class="bl">{html.escape(k)}</span><div class="bt"><div class="bf" style="width:{100*v/max_cat:.1f}%"></div></div><span class="bv">{v:,}</span></div>'
        for k, v in manifest["category_counts"].items()
    )

    # Family cards (W01-W32)
    fam_cards = []
    for i in range(1, 33):
        fid = f"W{i:02d}"
        info = wt.WORLD_FAMILIES[fid]
        c_p = MASTERS / f"{fid}_C01.jpg"
        b_p = MASTERS / f"{fid}_BP01.jpg"
        fam_cards.append(
            f'<div class="card">'
            f'<div class="ch"><span class="badge">{fid}</span> <strong>{html.escape(info["label"])}</strong> <span class="cnt">75,000 sectors</span></div>'
            f'<div class="pair">'
            f'<img src="{b64(c_p, 420, 74)}" alt="{fid} Studio">'
            f'<img src="{b64(b_p, 420, 74)}" alt="{fid} Blueprint">'
            f'</div>'
            f'<div class="cf">{html.escape(info["category"])} · {info["archetype"]}</div></div>'
        )

    spot_cards = "".join(
        f'<figure><img src="{b64(Path(s["jpg"]), 540, 78)}" alt="{s["sector_id"]}">'
        f'<figcaption><span class="badge">{html.escape(s["sector_id"])}</span> <strong>{html.escape(s["family_id"])}</strong> — {html.escape(s["product_name"])} <em>({html.escape(s["data_source"])})</em></figcaption></figure>'
        for s in spot_meta
    )

    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OPO 2.5M Unified Universe — All 2,500,000 Code-CAD Sectors</title>
<style>
  :root{{--bg:#061121;--panel:#0C203B;--border:#244775;--text:#EAF2FC;--muted:#99B7DA;--accent:#58A6FF;--gold:#F0B429}}
  *{{box-sizing:border-box}} body{{margin:0;font-family:system-ui,-apple-system,sans-serif;background:radial-gradient(circle at 20% 0%,#12315A,#061121 62%);color:var(--text)}}
  header,main{{max-width:1420px;margin:0 auto;padding:20px 24px}}
  header{{border-bottom:1px solid var(--border)}} h1{{margin:0 0 6px;font-size:1.58rem}}
  .sub{{color:var(--muted);margin:0;font-size:.9rem;line-height:1.45}}
  .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:12px;margin:18px 0 24px}}
  .kpi{{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:12px 14px}}
  .kpi .v{{font-size:1.35rem;font-weight:700;color:#fff}} .kpi .k{{font-size:.73rem;color:var(--muted);text-transform:uppercase}}
  h2{{font-size:1.14rem;border-left:3px solid var(--accent);padding-left:10px;margin:28px 0 12px}}
  .hero{{display:grid;grid-template-columns:1fr 1fr;gap:14px;background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:12px}}
  .hero img{{width:100%;border-radius:8px;cursor:zoom-in;display:block}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:14px}}
  .card,figure{{margin:0;background:var(--panel);border:1px solid var(--border);border-radius:10px;overflow:hidden}}
  .ch{{padding:8px 10px;display:flex;align-items:center;gap:8px;font-size:.83rem;border-bottom:1px solid #163052}}
  .cnt{{margin-left:auto;color:var(--gold);font-size:.72rem;font-weight:600}}
  .pair{{display:grid;grid-template-columns:1fr 1fr;gap:2px;background:#071528}}
  .pair img,figure img{{width:100%;display:block;cursor:zoom-in}}
  .cf,figcaption{{padding:6px 10px;font-size:.75rem;color:var(--muted)}}
  .badge{{background:#184A80;color:#fff;padding:2px 6px;border-radius:4px;font-weight:700;font-size:.69rem}}
  .bars{{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:14px}}
  .bar-row{{display:grid;grid-template-columns:250px 1fr 90px;gap:10px;align-items:center;margin:6px 0;font-size:.82rem}}
  .bt{{background:#081629;height:13px;border-radius:6px;overflow:hidden}} .bf{{background:linear-gradient(90deg,#1D4ED8,#58A6FF);height:100%}}
  .bv{{text-align:right;color:var(--muted);font-variant-numeric:tabular-nums}}
  input{{background:var(--panel);border:1px solid var(--border);color:var(--text);padding:8px 12px;border-radius:8px;width:100%;max-width:460px;margin-bottom:10px}}
  table{{width:100%;border-collapse:collapse;font-size:.77rem;background:var(--panel);border:1px solid var(--border)}}
  th,td{{padding:6px 8px;border-bottom:1px solid #163052;text-align:left}} th{{color:#A8CFEF;background:#0F2A4A}}
  code{{background:#081629;padding:2px 5px;border-radius:4px;font-size:.79rem}}
  dialog{{border:1px solid var(--border);background:#050E1B;border-radius:12px;padding:10px;max-width:95vw}} dialog::backdrop{{background:rgba(3,9,18,.86)}} dialog img{{max-width:90vw;max-height:85vh;display:block}}
  @media(max-width:900px){{.hero{{grid-template-columns:1fr}}}}
</style></head><body>
<header>
  <h1>OPO 2.5M Unified Universe — 2,500,000 Real-Code Sectors</h1>
  <p class="sub">Zero GPU · Zero <code>image_gen</code>. Merged <strong>100,000 existing OPO hardware sectors</strong> (<code>S01–S25</code>, incl. 50K real Drive <code>Vol01–Vol10</code> rows) + <strong>2,400,000 zero-collision procedural world sectors</strong> (<code>W01–W32</code>) into <strong>57 sharded ZIP archives</strong> containing <strong>{manifest['total_svg_blueprints_packed']:,} real individual Prussian-navy <code>#0B2545</code> SVG blueprints</strong> + indexed SQLite DB.</p>
</header>
<main>
  <section class="kpis">
    <div class="kpi"><div class="v">{manifest['total_sectors']:,}</div><div class="k">Total unified sectors</div></div>
    <div class="kpi"><div class="v">{manifest['total_svg_blueprints_packed']:,}</div><div class="k">Real SVG files packed</div></div>
    <div class="kpi"><div class="v">{manifest['total_families']}</div><div class="k">3D Families (25 OPO + 32 World)</div></div>
    <div class="kpi"><div class="v">{manifest['packs_total_mb']:.0f} MB</div><div class="k">57 ZIP SVG Packs total</div></div>
    <div class="kpi"><div class="v">{manifest['sqlite_db_mb']:.0f} MB</div><div class="k">Indexed SQLite 2.5M DB</div></div>
    <div class="kpi"><div class="v">{manifest['total_elapsed_seconds']:.1f}s</div><div class="k">Build time (4 vCPU, no GPU)</div></div>
  </section>

  <h2>Flagship Composite Living World Diorama (W00 — All Systems Together)</h2>
  <div class="hero">
    <img src="{b64(MASTERS / 'W00_C01.jpg', 780, 82)}" alt="W00 Studio Concept">
    <img src="{b64(MASTERS / 'W00_BP01.jpg', 780, 82)}" alt="W00 Prussian-Navy Blueprint">
  </div>
  <p class="sub" style="margin-top:6px">Terrain ridge · river water · road · cable-stayed bridge · elevated cyan-lit air bridge for flying vehicles · eVTOL air taxi · cars · skyscraper · house · trees · fire beacon · storm cloud · forked lightning bolt (100% pure Blender 4.0 Cycles code).</p>

  <h2>Category Distribution Across All 2,500,000 Sectors</h2>
  <div class="bars">{cat_bars}</div>

  <h2>All 32 New World Families — Studio Concept (C01) + Prussian-Navy Blueprint (BP01)</h2>
  <div class="grid">{''.join(fam_cards)}</div>

  <h2>Spot-Checks Extracted Directly from the 2.5M ZIP Archives</h2>
  <div class="grid">{spot_cards}</div>

  <h2>Sample Searchable Catalog (570 Rows · 10 per Family Across All 57 Families)</h2>
  <p class="sub" style="margin-bottom:8px">To search all 2,500,000 rows & stream any SVG live in a local clone: <code>python3 scripts/universe_2p5m/serve_2p5m.py --port 8770</code> · Extract single sector: <code>python3 scripts/universe_2p5m/export_sector.py --id SEC-0860000 --out /tmp/sec</code></p>
  <input id="fq" placeholder="Filter sample rows (air bridge, lightning, quartz, cardboard, SEC-01865, W07...)">
  <table id="tbl"><thead><tr><th>Sector</th><th>Fam</th><th>Category</th><th>Product Name</th><th>Envelope</th><th>Source</th></tr></thead><tbody></tbody></table>
</main>
<dialog id="lb"><img id="li"></dialog>
<script>
const ROWS = {json.dumps(sample_rows)};
const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const tb = document.querySelector('#tbl tbody');
function render(q){{
  q = (q||'').toLowerCase();
  const filt = ROWS.filter(r => !q || (r.sector_id+r.family_id+r.category+r.archetype+r.product_name+r.data_source).toLowerCase().includes(q));
  tb.innerHTML = filt.slice(0,160).map(r => `<tr><td><code>${{esc(r.sector_id)}}</code></td><td>${{esc(r.family_id)}}</td><td>${{esc(r.category)}}</td><td>${{esc(r.product_name)}}</td><td>${{esc(r.width)}}×${{esc(r.depth)}}×${{esc(r.height)}} ${{esc(r.unit)}}</td><td>${{esc(r.data_source)}}</td></tr>`).join('');
}}
document.getElementById('fq').addEventListener('input', e => render(e.target.value));
render('');
const lb=document.getElementById('lb'), li=document.getElementById('li');
document.querySelectorAll('img').forEach(im => im.onclick = () => {{ li.src = im.src; lb.showModal(); }});
lb.onclick = () => lb.close();
</script></body></html>"""
    out_html.write_text(doc, encoding="utf-8")
    print(f"Wrote 2.5M explorer -> {out_html} ({out_html.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
