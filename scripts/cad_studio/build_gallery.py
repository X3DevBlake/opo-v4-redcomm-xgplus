#!/usr/bin/env python3
"""Build a self-contained HTML side-by-side gallery artifact for OPO Code-Only CAD Studio."""
from __future__ import annotations

import base64
import html
import io
import json
import sys
from pathlib import Path
from PIL import Image


def b64_thumb(path: Path, max_w: int = 860, quality: int = 82) -> str:
    im = Image.open(path).convert("RGB")
    if im.width > max_w:
        nh = int(im.height * (max_w / im.width))
        im = im.resize((max_w, nh), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def main():
    repo = Path("/home/antigravity/X3DevBlake/opo-v4-redcomm-xgplus")
    out_html = Path(sys.argv[1])

    dt_dir = repo / "media/code_cad_studio/OPO-DT-01_Gen4/plates"
    sec_dir = repo / "media/code_cad_studio/SEC-01865/plates"
    ref_dir = repo / "media/blueprints_gallery"

    dt_rep = json.loads((dt_dir.parent / "benchmark_report.json").read_text())
    sec_rep = json.loads((sec_dir.parent / "benchmark_report.json").read_text())
    dom_dir = repo / "media/code_cad_studio/domains_25"
    dom_rep_p = dom_dir / "domains_benchmark.json"
    dom_rep = json.loads(dom_rep_p.read_text()) if dom_rep_p.exists() else {"items": []}

    # Comparison pairs: Original AI vs Pure Code
    comparisons = [
        ("Hero 3/4 Concept (C01)", ref_dir / "OPO-DT-01_Gen4_NeuralCube_Ti_concept.jpg", dt_dir / "OPO-DT-01_Gen4_C01_Hero_3Q.jpg", "AI Image-Gen (garbled CAD drift risk)", "100% Blender 4.0 Cycles (exact mm)"),
        ("Prussian-Navy Blueprint (BP01)", ref_dir / "OPO-DT-01_Gen4_NeuralCube_Ti_blueprint.jpg", dt_dir / "OPO-DT-01_Gen4_BP01_Hero_3Q.jpg", "AI Image-Gen (typos: KILL-SYENCT, 2.400 x 182.0)", "Blender Freestyle + SVG (zero typos, exact anchors)"),
        ("Exploded Assembly (EXP01)", ref_dir / "OPO-DT-01_Gen4_NeuralCube_Ti_exploded.jpg", dt_dir / "OPO-DT-01_Gen4_EXP01_Exploded_Assembly.jpg", "AI Image-Gen", "100% Blender 4.0 Cycles (9 parametric layers)"),
    ]
    comp_html = []
    for title, orig_p, code_p, cap_a, cap_b in comparisons:
        comp_html.append(f"""
        <div class="comp-row">
          <h3>{html.escape(title)}</h3>
          <div class="comp-grid">
            <figure><img src="{b64_thumb(orig_p, 920)}" alt="{html.escape(title)} original"><figcaption><span class="badge ai">ORIGINAL</span> {html.escape(cap_a)}</figcaption></figure>
            <figure><img src="{b64_thumb(code_p, 920)}" alt="{html.escape(title)} code"><figcaption><span class="badge code">PURE CODE</span> {html.escape(cap_b)}</figcaption></figure>
          </div>
        </div>""")

    # All 25 NeuralCube plates
    dt_cards = []
    for p in sorted(dt_dir.glob("*.jpg")):
        name = p.name
        kind = "bp" if "_BP" in name else ("exp" if "_EXP" in name else "concept")
        lbl = name.replace("OPO-DT-01_Gen4_", "").replace(".jpg", "").replace("_", " ")
        dt_cards.append(f'<figure class="card" data-kind="{kind}"><img loading="lazy" src="{b64_thumb(p, 720, 78)}" alt="{html.escape(lbl)}"><figcaption><span class="badge {kind}">{kind.upper()}</span> {html.escape(lbl)}</figcaption></figure>')

    # All 7 SEC-01865 Excel-driven plates
    sec_cards = []
    for p in sorted(sec_dir.glob("*.jpg")):
        name = p.name
        kind = "bp" if "_BP" in name else ("exp" if "_EXP" in name else "concept")
        lbl = name.replace("SEC-01865_RevA_", "").replace(".jpg", "").replace("_", " ")
        sec_cards.append(f'<figure class="card" data-kind="{kind}"><img loading="lazy" src="{b64_thumb(p, 720, 78)}" alt="{html.escape(lbl)}"><figcaption><span class="badge {kind}">{kind.upper()}</span> {html.escape(lbl)}</figcaption></figure>')

    # All 25 macro-domain representatives (50 plates)
    dom_cards = []
    for it in dom_rep.get("items", []):
        sid = it["sector_id"]
        arch = it["archetype"].replace("_", " ")
        dom_lbl = f"{sid} · {it['domain']} ({arch})"
        dom_cards.append(f'<figure class="card" data-kind="concept"><img loading="lazy" src="{b64_thumb(Path(it["concept"]), 680, 76)}" alt="{html.escape(dom_lbl)} concept"><figcaption><span class="badge concept">C01</span> {html.escape(dom_lbl)}</figcaption></figure>')
        dom_cards.append(f'<figure class="card" data-kind="bp"><img loading="lazy" src="{b64_thumb(Path(it["blueprint"]), 680, 76)}" alt="{html.escape(dom_lbl)} blueprint"><figcaption><span class="badge bp">BP01</span> {html.escape(dom_lbl)}</figcaption></figure>')

    total_imgs = 25 + 7 + len(dom_cards)
    sc_dt = dt_rep["scaling_100k_12_12_1"]
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OPO Code-Only CAD Studio — 12+12+1 &amp; All 25 Domains (S01–S25)</title>
<style>
  :root {{ --bg:#071528; --panel:#0D223D; --border:#274B78; --text:#EAF2FC; --muted:#9AB8DB; --accent:#58A6FF; --gold:#F2B84B; --red:#D94A4A; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:radial-gradient(circle at 30% 0%,#12315A,#071528 60%); color:var(--text); line-height:1.45; }}
  header {{ padding:28px 24px 18px; border-bottom:1px solid var(--border); max-width:1380px; margin:0 auto; }}
  h1 {{ margin:0 0 6px; font-size:1.55rem; letter-spacing:-0.01em; }}
  .sub {{ color:var(--muted); margin:0; font-size:.92rem; }}
  main {{ max-width:1380px; margin:0 auto; padding:22px 24px 60px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(175px,1fr)); gap:12px; margin-bottom:26px; }}
  .kpi {{ background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:12px 14px; }}
  .kpi .v {{ font-size:1.35rem; font-weight:700; color:#fff; }}
  .kpi .k {{ font-size:.76rem; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
  h2 {{ margin:28px 0 12px; font-size:1.18rem; border-left:3px solid var(--accent); padding-left:10px; }}
  .comp-row {{ margin-bottom:22px; }}
  .comp-row h3 {{ margin:0 0 8px; font-size:.96rem; color:#DCEEFF; }}
  .comp-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(275px,1fr)); gap:12px; }}
  figure {{ margin:0; background:var(--panel); border:1px solid var(--border); border-radius:10px; overflow:hidden; cursor:zoom-in; transition:transform .12s,border-color .12s; }}
  figure:hover {{ transform:translateY(-2px); border-color:var(--accent); }}
  figure img {{ display:block; width:100%; height:auto; background:#081629; }}
  figcaption {{ padding:8px 10px; font-size:.78rem; color:var(--muted); display:flex; gap:6px; align-items:center; flex-wrap:wrap; }}
  .badge {{ font-size:.66rem; font-weight:700; padding:2px 6px; border-radius:4px; letter-spacing:.04em; }}
  .badge.code,.badge.concept {{ background:#184A80; color:#E8F4FF; }}
  .badge.bp {{ background:#0B2545; border:1px solid #6DA6E0; color:#CBE6FF; }}
  .badge.exp {{ background:#5B3D12; color:#FFE2A8; }}
  .badge.ai {{ background:#5A2326; color:#FFD2D2; }}
  .filters {{ display:flex; gap:8px; margin:10px 0 14px; flex-wrap:wrap; }}
  button {{ background:var(--panel); border:1px solid var(--border); color:var(--text); border-radius:999px; padding:6px 14px; font-size:.82rem; cursor:pointer; }}
  button.active {{ background:var(--accent); border-color:var(--accent); color:#061426; font-weight:700; }}
  dialog {{ border:1px solid var(--border); background:#061120; border-radius:12px; padding:10px; max-width:95vw; max-height:95vh; }}
  dialog::backdrop {{ background:rgba(3,9,18,.84); }}
  dialog img {{ max-width:90vw; max-height:84vh; display:block; }}
  dialog p {{ color:var(--muted); margin:6px 0 0; font-size:.84rem; text-align:center; }}
  @media (max-width:780px) {{ .comp-grid {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<header>
  <h1>OPO Code-Only CAD Studio — 12+12+1 &amp; All 25 Macro-Domains (S01–S25)</h1>
  <p class="sub">Zero <code>image_gen</code>. Rendered deterministically with headless Blender 4.0 Cycles + Freestyle CAD edges + Playwright SVG Prussian-navy (#0B2545) blueprints.</p>
</header>
<main>
  <section class="kpis">
    <div class="kpi"><div class="v">{total_imgs} plates</div><div class="k">25 NeuralCube + 7 SEC-01865 + {len(dom_cards)} S01–S25</div></div>
    <div class="kpi"><div class="v">24 archetypes</div><div class="k">Distinct 3D Blender models</div></div>
    <div class="kpi"><div class="v">{dom_rep.get('avg_seconds_per_domain_pair','—')}s</div><div class="k">Avg / domain (C01+BP01, 4 vCPU)</div></div>
    <div class="kpi"><div class="v">{sc_dt['est_storage_tb_jpg']} TB</div><div class="k">Est. 2.5M JPGs (100K × 25)</div></div>
    <div class="kpi"><div class="v">~{sc_dt['est_single_gpu_days_per_100k']} d</div><div class="k">Est. 100K full sets on 1 GPU</div></div>
    <div class="kpi"><div class="v">0 typos</div><div class="k">SVG vectors + live mm anchors</div></div>
  </section>

  <h2>Side-by-Side: Original AI Image vs. 100% Pure Code</h2>
  {''.join(comp_html)}

  <h2>OPO-DT-01 Gen 4 NeuralCube Ti — Complete 12+12+1 Suite (25 Plates)</h2>
  <div class="filters" data-target="dt-grid">
    <button class="active" data-f="all">All (25)</button>
    <button data-f="concept">Concepts C01–C12 (12)</button>
    <button data-f="bp">Prussian-Navy Blueprints BP01–BP12 (12)</button>
    <button data-f="exp">Exploded EXP01 (1)</button>
  </div>
  <div class="grid" id="dt-grid">{''.join(dt_cards)}</div>

  <h2>All 25 Macro-Domains (S01–S25) — 100K Sector Archetype Gallery ({len(dom_cards)} Plates)</h2>
  <p class="sub" style="margin-bottom:8px;">Every macro-domain from <code>OPO_100K_Unified_Summary_Rollup_v2</code> mapped to a distinct parametric Blender 4.0 archetype (drone, tri-fold phone, Dual-OLED laptop, headset, smartwatch, cinema rig, EV sedan, transit pod, hydrofoil catamaran, subsea AUV, orbital craft, CNC mill, AMR pallet, and more).</p>
  <div class="filters" data-target="dom-grid">
    <button class="active" data-f="all">All ({len(dom_cards)})</button>
    <button data-f="concept">Concepts C01 ({len(dom_cards)//2})</button>
    <button data-f="bp">Blueprints BP01 ({len(dom_cards)//2})</button>
  </div>
  <div class="grid" id="dom-grid">{''.join(dom_cards)}</div>

  <h2>Spreadsheet-Driven Demo: SEC-01865_RevA_BOM_AVL.xlsx (7 Plates — Full Untruncated CHK Labels)</h2>
  <p class="sub" style="margin-bottom:12px;">Parsed straight from Drive Excel XML (no <code>openpyxl</code>): SiC Bi-Directional Inverter Cabinet with full <code>CHK-01..CHK-04</code> verification descriptions.</p>
  <div class="grid">{''.join(sec_cards)}</div>
</main>
<dialog id="lb"><img id="lb-img" alt=""><p id="lb-cap"></p></dialog>
<script>
  document.querySelectorAll('.filters').forEach(bar => {{
    const grid = document.getElementById(bar.dataset.target);
    const btns = bar.querySelectorAll('button');
    btns.forEach(b => b.addEventListener('click', () => {{
      btns.forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      const f = b.dataset.f;
      grid.querySelectorAll('.card').forEach(c => c.style.display = (f === 'all' || c.dataset.kind === f) ? '' : 'none');
    }}));
  }});
  const lb = document.getElementById('lb'), lbImg = document.getElementById('lb-img'), lbCap = document.getElementById('lb-cap');
  document.querySelectorAll('figure').forEach(fig => fig.addEventListener('click', () => {{
    const img = fig.querySelector('img');
    lbImg.src = img.src;
    lbCap.textContent = fig.querySelector('figcaption').textContent;
    lb.showModal();
  }}));
  lb.addEventListener('click', () => lb.close());
</script>
</body>
</html>"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(doc, encoding="utf-8")
    print(f"Wrote gallery -> {out_html} ({out_html.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
