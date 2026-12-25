/* OPO v4.0 & RedComm XG+ — Interactive 3D Studio, Virtual School Tour, Engineering Labs & Registry */
(function () {
  "use strict";

  const DATA = window.OPO_DATA;
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // Theme toggle
  const metaScheme = document.querySelector('meta[name="color-scheme"]');
  const getSystemScheme = () => (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const getCurrentScheme = () => {
    const c = metaScheme.content;
    return c === "light" || c === "dark" ? c : getSystemScheme();
  };
  document.getElementById("theme-toggle")?.addEventListener("click", () => {
    const target = getCurrentScheme() === "dark" ? "light" : "dark";
    const sys = getSystemScheme();
    try {
      if (target === sys) { localStorage.removeItem("opo-color-scheme"); metaScheme.content = "light dark"; }
      else { localStorage.setItem("opo-color-scheme", target); metaScheme.content = target; }
    } catch { metaScheme.content = target === sys ? "light dark" : target; }
  });

  // Dialog & command fallbacks
  if (!("closedBy" in HTMLDialogElement.prototype)) {
    const outside = (e, d) => {
      const r = d.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    document.querySelectorAll('dialog[closedby="any"]').forEach((d) => {
      let downOut = false;
      d.addEventListener("pointerdown", (e) => { downOut = outside(e, d); });
      d.addEventListener("pointerup", (e) => { if (downOut && outside(e, d)) d.close(); });
    });
  }
  if (!("commandForElement" in HTMLButtonElement.prototype)) {
    document.querySelectorAll("[command][commandfor]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const t = document.getElementById(btn.getAttribute("commandfor"));
        if (!t) return;
        const c = btn.getAttribute("command");
        if (c === "show-modal" && t.showModal) t.showModal();
        if (c === "close" && t.close) t.close();
      });
    });
  }
  const mobileNav = document.getElementById("mobile-nav");
  mobileNav?.querySelectorAll("a").forEach((a) => a.addEventListener("click", () => mobileNav.close()));

  // Lightbox
  const lightbox = document.getElementById("cad-lightbox");
  const lbImg = document.getElementById("lightbox-img");
  const lbTitle = document.getElementById("lightbox-title");
  const lbMeta = document.getElementById("lightbox-meta");
  function openLightbox(src, title, meta, driveUrl) {
    lbImg.src = src;
    lbImg.alt = title || "CAD Plate";
    lbTitle.textContent = title || "CAD Plate";
    lbMeta.textContent = meta || "";
    if (driveUrl) {
      const sep = document.createTextNode("  ");
      const a = document.createElement("a");
      a.href = driveUrl;
      a.target = "_blank";
      a.rel = "noopener";
      a.className = "btn btn-secondary btn-sm";
      a.style.marginLeft = "auto";
      a.textContent = "Open Original in Drive ↗";
      lbMeta.appendChild(sep);
      lbMeta.appendChild(a);
    }
    lightbox.showModal();
  }

  // Preload 3D .glb assets on initial load into instant blob URLs (eliminates dynamic-fetch stalls & proxy 403s)
  const glbBlobCache = new Map();
  (function preloadAllGlbs() {
    const urls = new Set();
    DATA.models3D.forEach((m) => {
      if (m.glb) urls.add(m.glb);
      if (m.exploded) urls.add(m.exploded);
    });
    DATA.campusStops.forEach((s) => { if (s.glb) urls.add(s.glb); });
    urls.forEach((url) => {
      fetch(url).then((r) => (r.ok ? r.blob() : null)).then((b) => {
        if (b) glbBlobCache.set(url, URL.createObjectURL(b));
      }).catch(() => {});
    });
  })();

  function resolveGlb(url) {
    return glbBlobCache.get(url) || url;
  }

  // 1. 3D Model Studio
  let active3DFilter = "all";
  let active3DId = DATA.models3D[0].id;
  let isExploded = false;
  let isRotating = true;

  const studioList = document.getElementById("studio-list");
  const viewer3D = document.getElementById("main-3d-viewer");
  const explodedBtn = document.getElementById("toggle-exploded-btn");
  const rotateBtn = document.getElementById("toggle-rotate-btn");
  const studioPlateBtn = document.getElementById("studio-plate-btn");

  function renderStudioList() {
    const items = DATA.models3D.filter((m) => active3DFilter === "all" || m.cat === active3DFilter);
    if (!items.some((m) => m.id === active3DId) && items.length) {
      active3DId = items[0].id;
      isExploded = false;
    }
    studioList.innerHTML = items.map((m) => `
      <button class="studio-item" type="button" role="tab" aria-selected="${m.id === active3DId}" data-model-id="${m.id}">
        <span class="studio-item-title">${esc(m.name)}</span>
        <span class="studio-item-sub">${esc(m.badge)}${m.exploded ? " · Explodable" : ""}</span>
      </button>`).join("");
    studioList.querySelectorAll("[data-model-id]").forEach((b) => {
      b.addEventListener("click", () => {
        active3DId = b.dataset.modelId;
        isExploded = false;
        renderStudioList();
        sync3DModel();
      });
    });
  }

  function sync3DModel() {
    const m = DATA.models3D.find((x) => x.id === active3DId) || DATA.models3D[0];
    const targetUrl = (isExploded && m.exploded) ? m.exploded : m.glb;
    viewer3D.setAttribute("src", resolveGlb(targetUrl));
    viewer3D.setAttribute("camera-orbit", m.orbit || "45deg 65deg 105%");
    document.getElementById("studio-title").textContent = m.name;
    document.getElementById("studio-badge").textContent = m.badge;
    document.getElementById("studio-specs").textContent = m.specs;
    document.getElementById("studio-plate-img").src = m.plate;
    studioPlateBtn.onclick = () => openLightbox(m.plate, `${m.name} — Matched CAD Plate`, m.badge);

    explodedBtn.disabled = !m.exploded;
    explodedBtn.textContent = !m.exploded ? "Single Assembly" : (isExploded ? "View Assembled 3D" : "View Exploded 3D");
  }

  document.querySelectorAll("[data-3d-filter]").forEach((b) => {
    b.addEventListener("click", () => {
      active3DFilter = b.dataset["3dFilter"];
      document.querySelectorAll("[data-3d-filter]").forEach((x) => x.setAttribute("aria-selected", String(x === b)));
      renderStudioList();
      sync3DModel();
    });
  });

  explodedBtn.addEventListener("click", () => {
    const m = DATA.models3D.find((x) => x.id === active3DId);
    if (!m?.exploded) return;
    isExploded = !isExploded;
    sync3DModel();
  });

  rotateBtn.addEventListener("click", () => {
    isRotating = !isRotating;
    if (isRotating) viewer3D.setAttribute("auto-rotate", "");
    else viewer3D.removeAttribute("auto-rotate");
    rotateBtn.setAttribute("aria-pressed", String(isRotating));
    rotateBtn.textContent = `Auto-Rotate: ${isRotating ? "ON" : "OFF"}`;
  });

  document.querySelectorAll("[data-orbit]").forEach((b) => {
    b.addEventListener("click", () => viewer3D.setAttribute("camera-orbit", b.dataset.orbit));
  });

  renderStudioList();
  sync3DModel();

  // 2. Virtual Campus & Academy Tour (pre-rendered image stack for instant switching)
  let tourIdx = 0;
  let tourViewMode = "cad"; // cad | alt | 3d
  const tourStopsEl = document.getElementById("tour-stops");
  const tourViewport = document.getElementById("tour-viewport");
  const tourGlb = document.getElementById("tour-glb");
  const modeCad = document.getElementById("tour-mode-cad");
  const modeAlt = document.getElementById("tour-mode-alt");
  const mode3D = document.getElementById("tour-mode-3d");

  // Pre-create all tour images in DOM on load so every Campus sheet loads eagerly
  const tourImgNodes = new Map();
  DATA.campusStops.forEach((s, idx) => {
    const mainImg = document.createElement("img");
    mainImg.src = s.img;
    mainImg.alt = s.title;
    mainImg.hidden = idx !== 0;
    mainImg.addEventListener("click", () => openLightbox(s.img, `${s.title} (${s.code})`, s.subtitle));
    tourViewport.insertBefore(mainImg, tourGlb);
    tourImgNodes.set(`${idx}:cad`, mainImg);
    if (s.altImg) {
      const alt = document.createElement("img");
      alt.src = s.altImg;
      alt.alt = `${s.title} — Elevation / Floorplan`;
      alt.hidden = true;
      alt.addEventListener("click", () => openLightbox(s.altImg, `${s.title} (${s.code}) — Alt Sheet`, s.subtitle));
      tourViewport.insertBefore(alt, tourGlb);
      tourImgNodes.set(`${idx}:alt`, alt);
    }
  });
  document.getElementById("tour-img")?.remove();

  function renderTourList() {
    tourStopsEl.innerHTML = DATA.campusStops.map((s, idx) => `
      <button class="tour-stop-btn" type="button" role="tab" aria-selected="${idx === tourIdx}" data-tour-idx="${idx}">
        <span class="tour-stop-zone">${esc(s.zone)} &middot; ${esc(s.code)}</span>
        <span class="tour-stop-name">${esc(s.title)}</span>
      </button>`).join("");
    tourStopsEl.querySelectorAll("[data-tour-idx]").forEach((b) => {
      b.addEventListener("click", () => {
        tourIdx = Number(b.dataset.tourIdx);
        tourViewMode = "cad";
        renderTourList();
        syncTourStage();
      });
    });
  }

  function syncTourStage() {
    const s = DATA.campusStops[tourIdx];
    document.getElementById("tour-zone-badge").textContent = `${s.zone} · ${s.code}`;
    document.getElementById("tour-title").textContent = s.title;
    document.getElementById("tour-subtitle").textContent = s.subtitle;
    document.getElementById("tour-summary").textContent = s.summary;
    document.getElementById("tour-step-counter").textContent = `Stop ${tourIdx + 1} / ${DATA.campusStops.length}`;
    document.getElementById("tour-metrics").innerHTML = s.metrics.map((m) => `<span class="badge badge-blue">${esc(m)}</span>`).join("");

    modeAlt.disabled = !s.altImg;
    mode3D.disabled = !s.glb;
    if (tourViewMode === "alt" && !s.altImg) tourViewMode = "cad";
    if (tourViewMode === "3d" && !s.glb) tourViewMode = "cad";

    modeCad.setAttribute("aria-selected", String(tourViewMode === "cad"));
    modeAlt.setAttribute("aria-selected", String(tourViewMode === "alt"));
    mode3D.setAttribute("aria-selected", String(tourViewMode === "3d"));

    tourImgNodes.forEach((el) => { el.hidden = true; });
    if (tourViewMode === "3d" && s.glb) {
      tourGlb.hidden = false;
      tourGlb.setAttribute("src", resolveGlb(s.glb));
    } else {
      tourGlb.hidden = true;
      const targetKey = `${tourIdx}:${tourViewMode === "alt" && s.altImg ? "alt" : "cad"}`;
      const activeImg = tourImgNodes.get(targetKey);
      if (activeImg) activeImg.hidden = false;
    }
  }

  document.getElementById("tour-prev-btn").addEventListener("click", () => {
    tourIdx = (tourIdx - 1 + DATA.campusStops.length) % DATA.campusStops.length;
    tourViewMode = "cad";
    renderTourList();
    syncTourStage();
  });
  document.getElementById("tour-next-btn").addEventListener("click", () => {
    tourIdx = (tourIdx + 1) % DATA.campusStops.length;
    tourViewMode = "cad";
    renderTourList();
    syncTourStage();
  });
  modeCad.addEventListener("click", () => { tourViewMode = "cad"; syncTourStage(); });
  modeAlt.addEventListener("click", () => { tourViewMode = "alt"; syncTourStage(); });
  mode3D.addEventListener("click", () => { tourViewMode = "3d"; syncTourStage(); });

  renderTourList();
  syncTourStage();

  // Curriculum Cards
  document.getElementById("curriculum-grid").innerHTML = DATA.curriculum.map((c) => `
    <div class="card card-subtle">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
        <span class="card-kicker">${esc(c.track)} &middot; ${esc(c.code)}</span>
        <span class="badge badge-pass">${esc(c.badge)}</span>
      </div>
      <h3>${esc(c.title)}</h3>
      <p>${esc(c.desc)}</p>
    </div>`).join("");

  // 3. Interactive Labs & Robotics Simulations
  const labTabs = document.querySelectorAll("[data-lab-tab]");
  const labPanels = {
    robotics: document.getElementById("lab-robotics"),
    network: document.getElementById("lab-network"),
    subsea: document.getElementById("lab-subsea")
  };
  let activeLab = "robotics";
  labTabs.forEach((b) => {
    b.addEventListener("click", () => {
      activeLab = b.dataset.labTab;
      labTabs.forEach((x) => x.setAttribute("aria-selected", String(x === b)));
      Object.entries(labPanels).forEach(([k, el]) => { el.hidden = k !== activeLab; });
    });
  });

  // Lab 1: Robotics QDD Canvas
  const qddTorque = document.getElementById("qdd-torque");
  const qddSpeed = document.getElementById("qdd-speed");
  const qddImm = document.getElementById("qdd-immersion");
  const rCanvas = document.getElementById("canvas-robotics");
  const rCtx = rCanvas.getContext("2d");
  let qddPhase = 0;

  function updateQddReadouts() {
    const T = Number(qddTorque.value);
    const w = Number(qddSpeed.value);
    const imm = qddImm.checked;
    document.getElementById("qdd-torque-val").textContent = `${T} Nm`;
    document.getElementById("qdd-speed-val").textContent = `${w.toFixed(1)} rad/s`;
    const mech = T * w;
    const loss = mech * 0.052 + (T * T) * 0.04;
    const rth = imm ? 0.32 : 1.18; // 3.7x thermal resistance improvement
    const tj = Math.min(130, 28 + loss * rth);
    document.getElementById("qdd-temp").textContent = `${tj.toFixed(1)} °C`;
    document.getElementById("qdd-power").textContent = `${(mech + loss).toFixed(1)} W`;
    return { T, w, imm, tj };
  }
  qddTorque.addEventListener("input", updateQddReadouts);
  qddSpeed.addEventListener("input", updateQddReadouts);
  qddImm.addEventListener("change", updateQddReadouts);

  // Lab 2: Network Canvas & Calculators
  const netPad = document.getElementById("net-pad");
  const netDist = document.getElementById("net-dist");
  const nCanvas = document.getElementById("canvas-network");
  const nCtx = nCanvas.getContext("2d");
  let failoverPulse = 0;

  function updateNetReadouts() {
    const pad = Number(netPad.value);
    const dist = Number(netDist.value);
    document.getElementById("net-pad-val").textContent = `${pad.toLocaleString()} B`;
    document.getElementById("net-dist-val").textContent = `${dist.toLocaleString()} km`;
    const amp = pad * 3;
    const headroom = amp - 8787;
    document.getElementById("net-amp").textContent = headroom >= 0
      ? `${amp.toLocaleString()} B (+${headroom} B)`
      : `${amp.toLocaleString()} B (STALL ${headroom} B)`;
    const hcfMs = (dist * 3.33) / 1000;
    const savedMs = (dist * 1.57) / 1000;
    document.getElementById("net-hcf").textContent = `${hcfMs.toFixed(2)} ms (saved ${savedMs.toFixed(2)} ms)`;
  }
  netPad.addEventListener("input", updateNetReadouts);
  netDist.addEventListener("input", updateNetReadouts);
  document.getElementById("net-fault-btn").addEventListener("click", () => { failoverPulse = 1.0; });
  updateNetReadouts();

  // Lab 3: Subsea Canvas & Calculators
  const subDepth = document.getElementById("sub-depth");
  const subMw = document.getElementById("sub-mw");
  const sCanvas = document.getElementById("canvas-subsea");
  const sCtx = sCanvas.getContext("2d");

  function updateSubReadouts() {
    const d = Number(subDepth.value);
    const mw = Number(subMw.value);
    document.getElementById("sub-depth-val").textContent = `${d.toLocaleString()} m`;
    document.getElementById("sub-mw-val").textContent = `${mw} MW`;
    const mpa = d * 0.01005525;
    const sf = (64.21 / Math.max(0.5, mpa)).toFixed(2);
    document.getElementById("sub-mpa").textContent = `${mpa.toFixed(2)} MPa (SF ${sf})`;
    const qkdRate = (216.35 * (1 - (d / 2500) * 0.08)).toFixed(2);
    document.getElementById("sub-qkd").textContent = `${qkdRate} kbps · 1,024+`;
    return { d, mw, mpa };
  }
  subDepth.addEventListener("input", updateSubReadouts);
  subMw.addEventListener("input", updateSubReadouts);

  // Unified Animation Loop for visible simulation canvas
  function animateLabs(ts) {
    const t = ts * 0.001;
    if (activeLab === "robotics") {
      const { T, w, imm, tj } = updateQddReadouts();
      qddPhase += w * 0.03;
      const ctx = rCtx, W = rCanvas.width, H = rCanvas.height;
      ctx.clearRect(0, 0, W, H);
      ctx.strokeStyle = "rgba(148,163,184,0.12)";
      for (let x = 40; x < W; x += 40) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
      for (let y = 40; y < H; y += 40) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }

      const cx = 210, cy = 210;
      const heatColor = tj > 85 ? "#F87171" : (imm ? "#2DD4BF" : "#FBBF24");
      // Stator rings
      ctx.beginPath(); ctx.arc(cx, cy, 86, 0, Math.PI * 2);
      ctx.strokeStyle = heatColor; ctx.lineWidth = 4; ctx.stroke();
      ctx.beginPath(); ctx.arc(cx, cy, 56, 0, Math.PI * 2);
      ctx.strokeStyle = "#60A5FA"; ctx.lineWidth = 2; ctx.stroke();

      // Rotor poles
      for (let i = 0; i < 12; i++) {
        const a = qddPhase + (i * Math.PI) / 6;
        ctx.beginPath();
        ctx.arc(cx + Math.cos(a) * 70, cy + Math.sin(a) * 70, 6, 0, Math.PI * 2);
        ctx.fillStyle = "#E2ECF8"; ctx.fill();
      }
      // Robotic link arm
      const armAngle = Math.sin(qddPhase * 0.8) * 0.9 - 0.35;
      const ax = cx + Math.cos(armAngle) * 185;
      const ay = cy + Math.sin(armAngle) * 185;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(ax, ay);
      ctx.strokeStyle = "#E2ECF8"; ctx.lineWidth = 10; ctx.lineCap = "round"; ctx.stroke();
      ctx.beginPath(); ctx.arc(ax, ay, 14, 0, Math.PI * 2);
      ctx.fillStyle = heatColor; ctx.fill();

      ctx.fillStyle = "#CBD5E1"; ctx.font = "13px JetBrains Mono, monospace";
      ctx.fillText(`OPO-MAR-BOT-01 · Axial-Flux QDD`, 350, 56);
      ctx.fillText(`Torque: ${T} Nm | Speed: ${w.toFixed(1)} rad/s`, 350, 82);
      ctx.fillText(`Cooling: ${imm ? "Shell S3 X GTL (3.7x)" : "Air Cooled"}`, 350, 108);
      ctx.fillStyle = heatColor;
      ctx.fillText(`Stator Tj: ${tj.toFixed(1)} C (Limit 85 C)`, 350, 134);
    } else if (activeLab === "network") {
      if (failoverPulse > 0) failoverPulse = Math.max(0, failoverPulse - 0.015);
      const ctx = nCtx, W = nCanvas.width, H = nCanvas.height;
      ctx.clearRect(0, 0, W, H);
      const nodes = [[90, 220, "OPO-GWY-82"], [270, 110, "LEO NTN 600km"], [270, 310, "DNANF HCF"], [530, 220, "OPO-SUB-07"]];
      // Paths
      ctx.lineWidth = 3;
      ctx.strokeStyle = failoverPulse > 0.2 ? "#F87171" : "#2DD4BF";
      ctx.beginPath(); ctx.moveTo(nodes[0][0], nodes[0][1]); ctx.lineTo(nodes[2][0], nodes[2][1]); ctx.lineTo(nodes[3][0], nodes[3][1]); ctx.stroke();
      ctx.strokeStyle = "#60A5FA";
      ctx.beginPath(); ctx.moveTo(nodes[0][0], nodes[0][1]); ctx.lineTo(nodes[1][0], nodes[1][1]); ctx.lineTo(nodes[3][0], nodes[3][1]); ctx.stroke();

      // Moving packets
      const p1 = (t * 0.55) % 1;
      const px = p1 < 0.5 ? nodes[0][0] + (nodes[1][0] - nodes[0][0]) * p1 * 2 : nodes[1][0] + (nodes[3][0] - nodes[1][0]) * (p1 - 0.5) * 2;
      const py = p1 < 0.5 ? nodes[0][1] + (nodes[1][1] - nodes[0][1]) * p1 * 2 : nodes[1][1] + (nodes[3][1] - nodes[1][1]) * (p1 - 0.5) * 2;
      ctx.beginPath(); ctx.arc(px, py, 7, 0, Math.PI * 2); ctx.fillStyle = "#FBBF24"; ctx.fill();

      nodes.forEach(([x, y, lbl]) => {
        ctx.beginPath(); ctx.arc(x, y, 16, 0, Math.PI * 2); ctx.fillStyle = "#0B2545"; ctx.fill();
        ctx.strokeStyle = "#2DD4BF"; ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = "#E2ECF8"; ctx.font = "12px JetBrains Mono, monospace";
        ctx.fillText(lbl, x - 40, y + 32);
      });
      ctx.fillStyle = failoverPulse > 0.2 ? "#FBBF24" : "#2DD4BF";
      ctx.font = "13px JetBrains Mono, monospace";
      ctx.fillText(failoverPulse > 0.2 ? "FAILOVER ACTIVE: SCION+NTN 10.12 ms (0 drops)" : "MPQUIC RFC 10069 Dual-Path Nominal", 24, 34);
    } else if (activeLab === "subsea") {
      const { d, mw, mpa } = updateSubReadouts();
      const ctx = sCtx, W = sCanvas.width, H = sCanvas.height;
      ctx.clearRect(0, 0, W, H);
      const grad = ctx.createLinearGradient(0, 0, 0, H);
      grad.addColorStop(0, "#0E345A"); grad.addColorStop(1, "#040B16");
      ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);
      const yPod = 75 + (d / 2500) * 240;
      ctx.strokeStyle = "#2DD4BF"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(320, 0); ctx.lineTo(320, yPod); ctx.stroke();
      ctx.fillStyle = "#1E3A5F"; ctx.strokeStyle = "#60A5FA"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.roundRect(220, yPod - 24, 200, 48, 22); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#E2ECF8"; ctx.font = "12px JetBrains Mono, monospace";
      ctx.fillText(`OPO-SUB-07 (${mw} MW)`, 252, yPod + 4);
      ctx.fillText(`Depth: ${d} m | ${mpa.toFixed(2)} MPa | PUE 1.037`, 24, 32);
    }
    requestAnimationFrame(animateLabs);
  }
  requestAnimationFrame(animateLabs);

  // 0a. Product Showcase 1080p Video Theatre (40 local MP4s across 38 device families + specials)
  const scGrid = document.getElementById("showcase-grid");
  const scSearch = document.getElementById("sc-search");
  const scCount = document.getElementById("sc-count");
  const scFilterBtns = document.querySelectorAll("[data-sc-filter]");
  const videoModal = document.getElementById("video-modal");
  const videoPlayer = document.getElementById("video-modal-player");
  const videoTitle = document.getElementById("video-modal-title");
  const videoDriveLink = document.getElementById("video-drive-link");
  const videoMeta = document.getElementById("video-modal-meta");

  let showcaseData = [];
  let scFilter = "all";

  videoModal?.addEventListener("close", () => {
    if (videoPlayer) {
      videoPlayer.pause();
      videoPlayer.removeAttribute("src");
      videoPlayer.load();
    }
  });

  function classifyShowcase(item) {
    if (item.kind !== "Product Showcase") return "special";
    const d = (item.device || "").toUpperCase();
    if (/PHN|HDP|WCH|BUD|GLASS/.test(d)) return "mobile";
    if (/LAP|DT|TV|VR|AUG|CAM|CORE/.test(d)) return "compute";
    if (/MAR|MOB|ROB/.test(d)) return "robotics";
    if (/INF|BIO/.test(d)) return "infra";
    return "appliances";
  }

  function openVideoModal(item) {
    if (!videoModal || !videoPlayer || !item) return;
    videoTitle.textContent = `${item.device} — ${item.kind}`;
    videoDriveLink.href = item.driveUrl || "#";
    videoMeta.textContent = `${item.name} · ${item.sizeMB} MB · Audio: ${item.audio} (${item.variants} version${item.variants === 1 ? "" : "s"} in Drive)`;
    videoPlayer.src = encodeURI(item.local);
    if (item.poster) videoPlayer.poster = encodeURI(item.poster);
    else videoPlayer.removeAttribute("poster");
    videoModal.showModal();
    videoPlayer.play().catch(() => {});
  }

  function renderShowcases() {
    if (!scGrid) return;
    const q = (scSearch?.value || "").trim().toLowerCase();
    const matched = showcaseData.filter((it) => {
      if (scFilter !== "all" && it._cat !== scFilter) return false;
      if (!q) return true;
      return (it.device || "").toLowerCase().includes(q)
        || (it.name || "").toLowerCase().includes(q)
        || (it.kind || "").toLowerCase().includes(q)
        || (it.audio || "").toLowerCase().includes(q);
    });
    if (scCount) scCount.textContent = `Showing ${matched.length} of ${showcaseData.length} local 1080p MP4s`;
    if (!matched.length) {
      scGrid.innerHTML = `<div class="card card-subtle" style="grid-column:1/-1; text-align:center; color:var(--ink-muted);">No showcase videos match "${esc(q || scFilter)}".</div>`;
      return;
    }
    scGrid.innerHTML = matched.map((it) => `
      <article class="showcase-card">
        <button class="showcase-poster" type="button" data-sc-id="${esc(it.id)}" aria-label="Play ${esc(it.device)} showcase video">
          ${it.poster ? `<img src="${esc(encodeURI(it.poster))}" alt="${esc(it.device)} poster">` : ""}
          <span class="showcase-play-overlay">
            <span class="showcase-play-circle">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>
            </span>
            <span>PLAY 1080p &middot; ${esc(it.device)}</span>
          </span>
        </button>
        <div class="showcase-card-body">
          <div style="display:flex; flex-wrap:wrap; align-items:center; gap:6px;">
            <span class="badge ${it.kind === "Product Showcase" ? "badge-pass" : "badge-amber"}">${esc(it.kind)}</span>
            <span class="badge badge-blue">${esc(it.audio)}</span>
          </div>
          <h3>${esc(it.device)}</h3>
          <div class="showcase-card-meta">
            <span>${esc(it.sizeMB)} MB &middot; ${it.variants} in Drive</span>
            <a href="${esc(it.driveUrl)}" target="_blank" rel="noopener">Drive &#8599;</a>
          </div>
        </div>
      </article>`).join("");
    scGrid.querySelectorAll("[data-sc-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const it = showcaseData.find((x) => x.id === btn.dataset.scId);
        openVideoModal(it);
      });
    });
  }

  scSearch?.addEventListener("input", renderShowcases);
  scFilterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      scFilter = btn.dataset.scFilter;
      scFilterBtns.forEach((x) => x.setAttribute("aria-selected", String(x === btn)));
      renderShowcases();
    });
  });

  fetch("showcase_manifest.json")
    .then((r) => (r.ok ? r.json() : []))
    .then((list) => {
      showcaseData = (Array.isArray(list) ? list : []).map((it) => ({ ...it, _cat: classifyShowcase(it) }));
      const counts = {};
      showcaseData.forEach((it) => { counts[it._cat] = (counts[it._cat] || 0) + 1; });
      scFilterBtns.forEach((btn) => {
        const f = btn.dataset.scFilter;
        if (f === "all") btn.textContent = `All (${showcaseData.length})`;
        else if (counts[f]) btn.textContent = `${btn.textContent.replace(/\s*\(\d+\)$/, "")} (${counts[f]})`;
      });
      renderShowcases();
    })
    .catch(() => {
      if (scGrid) scGrid.innerHTML = `<div class="card card-subtle" style="grid-column:1/-1; color:var(--ink-muted);">Could not load showcase manifest.</div>`;
    });

  // 0b. New opo cad Gallery (368 curated Hero, Exploded, BP01 & BP12 plates across 102 populated folders)
  const ncGrid = document.getElementById("new-cad-grid");
  const ncSearch = document.getElementById("nc-search");
  const ncCount = document.getElementById("nc-count");
  const ncLoadMore = document.getElementById("nc-load-more");
  const ncFilterBtns = document.querySelectorAll("[data-nc-filter]");
  const ncRoleBtns = document.querySelectorAll("[data-nc-role]");
  let newCadData = [];
  let ncCat = "all";
  let ncRole = "all";
  let ncLimit = 24;

  function renderNewCad() {
    if (!ncGrid) return;
    const q = (ncSearch?.value || "").trim().toLowerCase();
    const matched = newCadData.filter((p) => {
      if (ncCat !== "all" && p.cat !== ncCat) return false;
      if (ncRole !== "all" && p.role !== ncRole) return false;
      if (!q) return true;
      return (p.name || "").toLowerCase().includes(q)
        || (p.folder || "").toLowerCase().includes(q)
        || (p.device || "").toLowerCase().includes(q)
        || (p.role || "").toLowerCase().includes(q)
        || (p.cat || "").toLowerCase().includes(q);
    });
    const slice = matched.slice(0, ncLimit);
    ncGrid.innerHTML = slice.length ? slice.map((p) => `
      <article class="cad-card">
        <button class="cad-thumb" type="button" data-nc-src="${esc(p.thumb)}" data-nc-title="${esc(p.folder)} — ${esc(p.role)}" data-nc-meta="${esc(p.name)}" data-nc-url="${esc(p.url || "")}">
          <img src="${esc(p.thumb)}" alt="${esc(p.folder)} ${esc(p.role)}">
        </button>
        <div class="cad-body">
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <span class="badge badge-pass">${esc(p.role)}</span>
            <span class="badge badge-blue">${esc(p.device)}</span>
          </div>
          <h3>${esc(p.folder.replace(/_/g, " "))}</h3>
          <div class="cad-meta"><span>${esc(p.cat)}</span><span>Inspect</span></div>
        </div>
      </article>`).join("") : `<div class="card card-subtle" style="grid-column:1/-1; text-align:center; color:var(--ink-muted);">No New opo cad plates match "${esc(q || ncCat)}".</div>`;
    if (ncCount) ncCount.textContent = `Showing ${slice.length} of ${matched.length} plates (${newCadData.length} cached from 2,423 total)`;
    if (ncLoadMore) {
      const rem = matched.length - slice.length;
      ncLoadMore.hidden = rem <= 0;
      if (rem > 0) ncLoadMore.textContent = `Load ${Math.min(24, rem)} More Plates (${rem} remaining)`;
    }
    ncGrid.querySelectorAll("[data-nc-src]").forEach((btn) => {
      btn.addEventListener("click", () => openLightbox(btn.dataset.ncSrc, btn.dataset.ncTitle, btn.dataset.ncMeta, btn.dataset.ncUrl));
    });
  }

  ncSearch?.addEventListener("input", () => { ncLimit = 24; renderNewCad(); });
  ncLoadMore?.addEventListener("click", () => { ncLimit += 24; renderNewCad(); });
  ncFilterBtns.forEach((btn) => btn.addEventListener("click", () => {
    ncCat = btn.dataset.ncFilter;
    ncLimit = 24;
    ncFilterBtns.forEach((x) => x.setAttribute("aria-selected", String(x === btn)));
    renderNewCad();
  }));
  ncRoleBtns.forEach((btn) => btn.addEventListener("click", () => {
    ncRole = btn.dataset.ncRole;
    ncLimit = 24;
    ncRoleBtns.forEach((x) => x.setAttribute("aria-selected", String(x === btn)));
    renderNewCad();
  }));

  fetch("new_cad_manifest.json")
    .then((r) => (r.ok ? r.json() : []))
    .then((list) => {
      newCadData = Array.isArray(list) ? list : [];
      const counts = {};
      newCadData.forEach((p) => { counts[p.cat] = (counts[p.cat] || 0) + 1; });
      ncFilterBtns.forEach((btn) => {
        const c = btn.dataset.ncFilter;
        if (c === "all") btn.textContent = `All Plates (${newCadData.length})`;
        else if (counts[c]) btn.textContent = `${btn.textContent.replace(/\s*\(\d+\)$/, "")} (${counts[c]})`;
      });
      renderNewCad();
    })
    .catch(() => {});

  // 0c. OPO-EV-01_Gen1_AeroSedan 1:1 Matched Concept <-> Prussian-Navy #0B2545 CAD Suite (22/25 Live)
  const ev01Grid = document.getElementById("ev01-pair-grid");
  fetch("ev01_suite_manifest.json")
    .then((r) => (r.ok ? r.json() : null))
    .then((suite) => {
      if (!ev01Grid || !suite || !Array.isArray(suite.pairs)) return;
      ev01Grid.innerHTML = suite.pairs.map((p) => `
        <article class="ev01-pair-card">
          <div class="ev01-pair-media">
            <button class="ev01-pair-btn" type="button" data-ev-src="${esc(p.concept)}" data-ev-title="OPO-EV-01 ${esc(p.conceptId)} — ${esc(p.title)}" data-ev-meta="${esc(p.subtitle)} · Studio Concept Render">
              <img src="${esc(p.concept)}" alt="OPO-EV-01 ${esc(p.conceptId)} ${esc(p.title)}">
              <span class="ev01-pair-pill">${esc(p.conceptId)} Concept</span>
            </button>
            <button class="ev01-pair-btn" type="button" data-ev-src="${esc(p.blueprint)}" data-ev-title="OPO-EV-01 ${esc(p.bpId)} — ${esc(p.title)} (CAD)" data-ev-meta="${esc(p.subtitle)} · 1:1 Prussian-Navy #0B2545 Engineering Sheet">
              <img src="${esc(p.blueprint)}" alt="OPO-EV-01 ${esc(p.bpId)} ${esc(p.title)} Blueprint">
              <span class="ev01-pair-pill bp">${esc(p.bpId)} #0B2545 CAD</span>
            </button>
          </div>
          <div class="ev01-pair-foot">
            <h4>${esc(p.conceptId)} &harr; ${esc(p.bpId)}: ${esc(p.title)}</h4>
            <span>${esc(p.subtitle)}</span>
          </div>
        </article>`).join("");
      const queuedHtml = (suite.queuedPlates || []).map((q) => `
        <article class="ev01-pair-card" style="padding:14px 16px; display:flex; flex-direction:column; gap:6px; border-style:dashed;">
          <span class="badge badge-amber" style="align-self:start;">QUEUED &middot; ${esc(q.id)}</span>
          <h4 style="margin:0; font-size:0.94rem; color:var(--navy);">${esc(q.title)}</h4>
          <span style="font-family:var(--font-mono); font-size:0.74rem; color:var(--ink-muted);">${esc(q.reason)}</span>
        </article>`).join("");
      if (queuedHtml) ev01Grid.insertAdjacentHTML("beforeend", queuedHtml);
      ev01Grid.querySelectorAll("[data-ev-src]").forEach((btn) => {
        btn.addEventListener("click", () => openLightbox(btn.dataset.evSrc, btn.dataset.evTitle, btn.dataset.evMeta, ""));
      });
    })
    .catch(() => {});

  // 3b. McGraw-Style Textbook Library (all 217 PDFs local + Level/Edition filter + pagination)
  const bookGrid = document.getElementById("book-grid");
  const tbSearch = document.getElementById("tb-search");
  const tbCount = document.getElementById("tb-count");
  const tbLoadMore = document.getElementById("tb-load-more");
  const tbFilterBtns = document.querySelectorAll("[data-tb-level]");
  const tbEditionBtns = document.querySelectorAll("[data-tb-edition]");
  const pdfModal = document.getElementById("pdf-modal");
  const pdfFrame = document.getElementById("pdf-frame");
  const pdfTitle = document.getElementById("pdf-modal-title");
  const pdfOpenTab = document.getElementById("pdf-open-tab");
  const pdfDriveLink = document.getElementById("pdf-drive-link");

  let textbooksData = [];
  let tbLevel = "all";
  let tbEdition = "all";
  let tbLimit = 24;

  pdfModal?.addEventListener("close", () => {
    if (pdfFrame) pdfFrame.src = "about:blank";
  });

  function openTextbookReader(book) {
    if (!pdfModal || !book) return;
    const localUrl = encodeURI(book.local);
    pdfTitle.textContent = `${book.level} · ${book.title}`;
    pdfOpenTab.href = localUrl;
    pdfDriveLink.href = book.driveUrl || "#";
    pdfFrame.src = localUrl;
    pdfModal.showModal();
  }

  function renderTextbooks() {
    if (!bookGrid) return;
    const q = (tbSearch?.value || "").trim().toLowerCase();
    const matched = textbooksData.filter((b) => {
      if (tbLevel !== "all" && b.level !== tbLevel) return false;
      if (tbEdition !== "all" && b.edition !== tbEdition) return false;
      if (!q) return true;
      return (b.title || "").toLowerCase().includes(q)
        || (b.level || "").toLowerCase().includes(q)
        || (b.edition || "").toLowerCase().includes(q)
        || (b.file || "").toLowerCase().includes(q);
    });
    const slice = matched.slice(0, tbLimit);
    if (tbCount) tbCount.textContent = `Showing ${slice.length} of ${matched.length} PDFs (${textbooksData.length} total local)`;
    if (tbLoadMore) {
      const rem = matched.length - slice.length;
      tbLoadMore.hidden = rem <= 0;
      if (rem > 0) tbLoadMore.textContent = `Load ${Math.min(24, rem)} More Textbooks (${rem} remaining)`;
    }
    if (!slice.length) {
      bookGrid.innerHTML = `<div class="card card-subtle" style="grid-column:1/-1; text-align:center; color:var(--ink-muted);">No textbooks match "${esc(q || tbLevel)}".</div>`;
      return;
    }
    bookGrid.innerHTML = slice.map((b) => {
      const safeLocal = esc(encodeURI(b.local));
      const safeDrive = esc(b.driveUrl || "#");
      return `
      <article class="book-card" data-level="${esc(b.level)}" data-edition="${esc(b.edition)}">
        <div class="book-top">
          <span class="badge badge-blue">${esc(b.level)}</span>
          <span class="badge ${String(b.edition).includes("Teacher") ? "badge-amber" : "badge-pass"}">${esc(b.edition)}</span>
        </div>
        <h4 class="book-title">${esc(b.title)}</h4>
        <div class="book-meta">${esc(b.sizeLabel)} &middot; Local PDF</div>
        <div class="book-actions">
          <button class="btn btn-primary btn-sm" type="button" data-read-book-id="${esc(b.id)}">Read in Browser</button>
          <a class="btn btn-secondary btn-sm" href="${safeLocal}" target="_blank" rel="noopener">Open PDF</a>
          <a class="btn btn-secondary btn-sm" href="${safeDrive}" target="_blank" rel="noopener">Drive &#8599;</a>
        </div>
      </article>`;
    }).join("");
    bookGrid.querySelectorAll("[data-read-book-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const book = textbooksData.find((x) => x.id === btn.dataset.readBookId);
        openTextbookReader(book);
      });
    });
  }

  tbSearch?.addEventListener("input", () => { tbLimit = 24; renderTextbooks(); });
  tbLoadMore?.addEventListener("click", () => { tbLimit += 24; renderTextbooks(); });
  tbFilterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      tbLevel = btn.dataset.tbLevel;
      tbLimit = 24;
      tbFilterBtns.forEach((x) => x.setAttribute("aria-selected", String(x === btn)));
      renderTextbooks();
    });
  });
  tbEditionBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      tbEdition = btn.dataset.tbEdition;
      tbLimit = 24;
      tbEditionBtns.forEach((x) => x.setAttribute("aria-selected", String(x === btn)));
      renderTextbooks();
    });
  });

  fetch("textbooks_manifest.json")
    .then((r) => (r.ok ? r.json() : []))
    .then((list) => {
      textbooksData = Array.isArray(list) ? list : [];
      const counts = {};
      textbooksData.forEach((b) => { counts[b.level] = (counts[b.level] || 0) + 1; });
      tbFilterBtns.forEach((btn) => {
        const lvl = btn.dataset.tbLevel;
        if (lvl === "all") btn.textContent = `All (${textbooksData.length})`;
        else if (counts[lvl]) {
          const short = lvl === "Middle School (6–8)" ? "Middle School" : (lvl === "Grades 3–5 & K–5" ? "Grades 3–5 & K–5" : lvl);
          btn.textContent = `${short} (${counts[lvl]})`;
        }
      });
      renderTextbooks();
    })
    .catch(() => {
      if (bookGrid) bookGrid.innerHTML = `<div class="card card-subtle" style="grid-column:1/-1; color:var(--ink-muted);">Could not load local textbooks manifest.</div>`;
    });

  // 4. DualCAD Plate Gallery (830 local JPEG thumbnails + fallback to DATA.cadPlates)
  const cadGrid = document.getElementById("cad-grid");
  const cadSearch = document.getElementById("cad-search");
  const cadVisibleCount = document.getElementById("cad-visible-count");
  const cadLoadMore = document.getElementById("cad-load-more");
  const cadFilterBtns = document.querySelectorAll("[data-cad-filter]");
  let cadPlatesAll = DATA.cadPlates.map((p) => ({
    src: p.src,
    title: p.title,
    meta: p.meta,
    cat: p.cat,
    badge: p.badge,
    desc: p.desc,
    driveUrl: ""
  }));
  let cadFilter = "all";
  let cadLimit = 24;

  function prettyPlateTitle(name) {
    return String(name || "")
      .replace(/\.(png|jpg|jpeg|webp)$/i, "")
      .replace(/_/g, " ")
      .trim();
  }

  function renderCadPlates() {
    if (!cadGrid) return;
    const q = (cadSearch?.value || "").trim().toLowerCase();
    const matched = cadPlatesAll.filter((p) => {
      if (cadFilter !== "all" && p.cat !== cadFilter) return false;
      if (!q) return true;
      return (p.title || "").toLowerCase().includes(q)
        || (p.meta || "").toLowerCase().includes(q)
        || (p.cat || "").toLowerCase().includes(q)
        || (p.desc || "").toLowerCase().includes(q);
    });
    const slice = matched.slice(0, cadLimit);
    cadGrid.innerHTML = slice.length ? slice.map((p) => `
      <article class="cad-card">
        <button class="cad-thumb" type="button" data-plate-src="${esc(p.src)}" data-plate-title="${esc(p.title)}" data-plate-meta="${esc(p.meta)}" data-plate-url="${esc(p.driveUrl || "")}">
          <img src="${esc(p.src)}" alt="${esc(p.title)}">
        </button>
        <div class="cad-body">
          <span class="badge badge-pass">${esc(p.badge || p.cat)}</span>
          <h3>${esc(p.title)}</h3>
          ${p.desc ? `<p>${esc(p.desc)}</p>` : ""}
          <div class="cad-meta"><span>${esc(p.meta)}</span><span>Inspect</span></div>
        </div>
      </article>`).join("") : `<div class="card card-subtle" style="grid-column:1/-1; text-align:center; color:var(--ink-muted);">No local CAD plates match "${esc(q || cadFilter)}".</div>`;
    if (cadVisibleCount) {
      cadVisibleCount.textContent = `Showing ${slice.length} of ${matched.length} local plates (${cadPlatesAll.length} cached)`;
    }
    if (cadLoadMore) {
      const remaining = matched.length - slice.length;
      cadLoadMore.hidden = remaining <= 0;
      if (remaining > 0) cadLoadMore.textContent = `Load ${Math.min(24, remaining)} More Plates (${remaining} remaining)`;
    }
    cadGrid.querySelectorAll("[data-plate-src]").forEach((b) => {
      b.addEventListener("click", () => openLightbox(b.dataset.plateSrc, b.dataset.plateTitle, b.dataset.plateMeta, b.dataset.plateUrl || ""));
    });
  }

  cadSearch?.addEventListener("input", () => { cadLimit = 24; renderCadPlates(); });
  cadLoadMore?.addEventListener("click", () => { cadLimit += 24; renderCadPlates(); });
  cadFilterBtns.forEach((b) => {
    b.addEventListener("click", () => {
      cadFilter = b.dataset.cadFilter;
      cadLimit = 24;
      cadFilterBtns.forEach((x) => x.setAttribute("aria-selected", String(x === b)));
      renderCadPlates();
    });
  });
  renderCadPlates();

  fetch("cad_thumbs_manifest.json")
    .then((r) => (r.ok ? r.json() : null))
    .then((thumbs) => {
      if (!Array.isArray(thumbs) || !thumbs.length) return;
      cadPlatesAll = thumbs.map((t) => ({
        src: t.thumb,
        title: prettyPlateTitle(t.name),
        meta: t.folder || "Opo cad",
        cat: t.cat || "Other",
        badge: t.cat || "DualCAD",
        desc: "",
        driveUrl: t.url || `https://drive.google.com/file/d/${t.id}/view`
      }));
      const counts = {};
      cadPlatesAll.forEach((p) => { counts[p.cat] = (counts[p.cat] || 0) + 1; });
      cadFilterBtns.forEach((btn) => {
        const c = btn.dataset.cadFilter;
        if (c === "all") btn.textContent = `All Local Plates (${cadPlatesAll.length})`;
        else if (counts[c]) {
          const label = c === "Campus" ? "Campus Sheets" : (c === "Other" ? "Other / Binder" : c);
          btn.textContent = `${label} (${counts[c]})`;
        }
      });
      cadLimit = 24;
      renderCadPlates();
    })
    .catch(() => {});

  // 4b. Complete Recursive Drive Master Index (4,726 images + 134 GLBs + 102 MP4 videos)
  const idxBody = document.getElementById("idx-tbody");
  const idxSearch = document.getElementById("idx-search");
  const idxCount = document.getElementById("idx-count");
  const idxLoadMore = document.getElementById("idx-load-more");
  const idxTypeBtns = document.querySelectorAll("[data-idx-type]");
  let fullDriveIndex = { images: [], glbs: [], videos: [] };
  let idxType = "images";
  let idxLimit = 50;

  function formatKb(kb) {
    const n = Number(kb) || 0;
    return n >= 1024 ? `${(n / 1024).toFixed(1)} MB` : `${n} KB`;
  }

  function renderDriveIndex() {
    if (!idxBody) return;
    const rows = fullDriveIndex[idxType] || [];
    const q = (idxSearch?.value || "").trim().toLowerCase();
    const matched = q
      ? rows.filter((r) => (r[1] || "").toLowerCase().includes(q) || (r[2] || "").toLowerCase().includes(q) || (r[3] || "").toLowerCase().includes(q))
      : rows;
    const slice = matched.slice(0, idxLimit);
    if (!slice.length) {
      idxBody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--ink-muted);padding:18px;">No Drive files match "${esc(q)}".</td></tr>`;
    } else if (idxType === "images" || idxType === "videos") {
      const badgeCls = idxType === "videos" ? "badge-amber" : "badge-blue";
      idxBody.innerHTML = slice.map(([id, name, folder, root, kb]) => `
        <tr>
          <td class="mono" style="word-break:break-word;">${esc(name)}</td>
          <td>${esc(folder)}</td>
          <td><span class="badge ${badgeCls}">${esc(root)}</span></td>
          <td class="mono">${formatKb(kb)}</td>
          <td><a class="btn btn-secondary btn-sm" href="https://drive.google.com/file/d/${esc(id)}/view" target="_blank" rel="noopener">Drive &#8599;</a></td>
        </tr>`).join("");
    } else {
      idxBody.innerHTML = slice.map(([id, name, folder, kb]) => `
        <tr>
          <td class="mono" style="word-break:break-word;">${esc(name)}</td>
          <td>${esc(folder)}</td>
          <td><span class="badge badge-pass">3D .GLB</span></td>
          <td class="mono">${formatKb(kb)}</td>
          <td><a class="btn btn-secondary btn-sm" href="https://drive.google.com/file/d/${esc(id)}/view" target="_blank" rel="noopener">Drive &#8599;</a></td>
        </tr>`).join("");
    }
    const label = idxType === "images" ? "images" : (idxType === "videos" ? "videos" : ".glb models");
    if (idxCount) idxCount.textContent = `Showing ${slice.length} of ${matched.length} ${label}`;
    if (idxLoadMore) {
      const rem = matched.length - slice.length;
      idxLoadMore.hidden = rem <= 0;
      if (rem > 0) idxLoadMore.textContent = `Show ${Math.min(50, rem)} More Results (${rem} remaining)`;
    }
  }

  idxSearch?.addEventListener("input", () => { idxLimit = 50; renderDriveIndex(); });
  idxLoadMore?.addEventListener("click", () => { idxLimit += 50; renderDriveIndex(); });
  idxTypeBtns.forEach((b) => {
    b.addEventListener("click", () => {
      idxType = b.dataset.idxType;
      idxLimit = 50;
      idxTypeBtns.forEach((x) => x.setAttribute("aria-selected", String(x === b)));
      renderDriveIndex();
    });
  });

  fetch("full_drive_index.json")
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (!data) return;
      fullDriveIndex = { images: data.images || [], glbs: data.glbs || [], videos: data.videos || [] };
      idxTypeBtns.forEach((b) => {
        if (b.dataset.idxType === "images") b.textContent = `Images (${fullDriveIndex.images.length.toLocaleString()})`;
        if (b.dataset.idxType === "glbs") b.textContent = `3D .GLBs (${fullDriveIndex.glbs.length})`;
        if (b.dataset.idxType === "videos") b.textContent = `Videos (${fullDriveIndex.videos.length})`;
      });
      renderDriveIndex();
    })
    .catch(() => {});

  // 5. 5-Plane Architecture Switcher
  const PLANES = {
    5: { badge: "Plane 5 · Phase XLV D09", title: "Governance & Formal Verification (5,520 Theorems)", body: "Cumulative 5,520 canonical theorems across 276 batches (T0001–T5520). Phase XLIV closed 20/20 at T5340; Phase XLV Domain 09 verified 20/20 Python/SymPy and zero-dependency Lean 4.37.x static hygiene (0 sorry, admit, or custom axioms).", items: [["Honesty Gate:", "Cloud VM lacks lean/lake/z3/cvc5 binaries; local/CI replay queued (P45 D06 also awaits Python replay)."], ["Legacy ID Separation:", "Canonical T1921–T1940 isolated from legacy alias T1921-L–T1940-L."], ["CNSA 2.0 Countdown:", "7 inclusive days (Dec 25–31, 2026) to Jan 1, 2027 CNSSP 15 NSS gate (design alignment only)."]] },
    4: { badge: "Plane 4 · Active", title: "Deterministic CRDT & Cyber-Physical", body: "OWebSync MST state lattice + Swarm01–10 100K Rollup (Waves 19–22) + BioSim & Aerospace Waves 01–13.", items: [["CM Pilot (DRN-02 Rev A):", "$2,516.44/unit (N=100), 102.2 min hover, 5.48× T/W, 7 PASS / 5 FAIL_FLAG."], ["Consensus:", "Pangolin TEE-DAG-BFT (284 ms) & T1420 quorum (f=3, n=10, q=7)."], ["Robotics:", "Axial-flux QDD immersion actuators (25 Nm/kg, 3.7× thermal gain)."]] },
    3: { badge: "Plane 3 · 7d Gate", title: "SCION Wide-Area Mesh & PQC Trust", body: "Path-aware ISD routing coupled with RFC 10069 Multipath QUIC, Ku-band NTN (OPO-NTN-96), and CNSA 2.0 alignment.", items: [["CNSA 2.0 Handshake:", "10,355 B combined ML-KEM-1024 + ML-DSA-87 transcript; SLH-DSA disabled (=0)."], ["RFC 10069 MPQUIC:", "SCION+NTN p50=10.12 ms, Ku-band 302 kHz Doppler, RACH-less regen HO 4.0 ms RTT."], ["MACsec / QKD:", "XPN64 = 245.5 yr vs PN32 1.80 s @ 1.6T; OPO-QKD-12 10,078 keys/s (Cambridge BB84)."]] },
    2: { badge: "Plane 2 · Dual-Domain", title: "Subsea & Space Optical Transport", body: "DeepBlue Ti-6Al-4V subsea pods paired with DNANF HCF and 100 mm optical inter-satellite links.", items: [["OPO-OIS-103 (100 mm):", "Closes 4,000 km 1550 nm OISL at -33.95 dBm (+1.05 dB margin), 28/28 OCCT PASS."], ["OPO-SUB-07:", "2,000 m depth (20.11 MPa), Grade 5 STA (1,070 MPa), PUE 1.037, 38 W < 40 W budget."], ["DNANF HCF:", "0.091 dB/km @ 1550 nm, 3.33 µs/km delay (1.57 µs/km saved vs SMF)."]] },
    1: { badge: "Plane 1 · HW v0.8.92", title: "Photonic Compute, OPA & Holography", body: "Silicon photonics OPA steering, holography, and Casimir measurement physics anchored by OPO_HW v0.8.92 (145 BOM lines).", items: [["OPO-OPA-104 & HOLO-106:", "1.5 µm pitch (±31.11° half-FOV), 350 µs ANSI Z136.1 interlock, T_case = 52.0–52.6 °C."], ["OPO-CASI-107:", "Casimir d⁻⁴ = -13.00 Pa @ 100 nm vs -0.81 Pa @ 200 nm (16×; zero free-energy claims)."], ["KV-FAB & HW v0.8.92:", "NRND PCA9548APWR replaced with Active TCA9548APWR (53,216 DK); DEF-HW-081 TMP117AIDRVR."]] }
  };
  const planeBtns = document.querySelectorAll(".plane-row");
  const planeDetail = document.getElementById("plane-detail");
  planeBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      planeBtns.forEach((b) => b.setAttribute("aria-selected", String(b === btn)));
      const p = PLANES[btn.dataset.plane];
      if (!p || !planeDetail) return;
      planeDetail.innerHTML = `<span class="badge badge-pass">${p.badge}</span><h3 style="margin-top:10px;">${p.title}</h3><p>${p.body}</p><ul class="spec-list">${p.items.map(([k, v]) => `<li><strong>${k}</strong> ${v}</li>`).join("")}</ul>`;
    });
  });

  // 6. Mating Interfaces Table
  const INTERFACES = [
    ["MI-FAST-01", "Mechanical / Fastener", "M2.5 NPTH PCB Mounting Hole", "3.00", "±0.08", "ISO 273 free fit (+0.50 mm over M2.5 shank)", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-FAST-02", "Mechanical / Fastener", "M2.5 Tapped Boss Bore (Al 6063-T5)", "2.05", "±0.05", "M2.5×0.45 cut/roll tap pilot, starts Z=5.6 mm", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-FAST-03", "Mechanical / Fastener", "M2.5 Corner Boss OD", "6.80", "±0.10", "Min 0.60 mm radial clearance to SMD/connectors", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-FAST-04", "Mechanical / Fastener", "M2.5 CSK Screw Head Recess", "5.10", "±0.10", "CSK depth 1.00 mm flush below bottom plate", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-STDOFF-01", "Mechanical / Support", "Brass Hex Standoff M2.5×4.0", "4.00", "±0.05", "5.2 mm AF hex, Ø2.50 mm thru-bore (PCB Z=4.0–5.6)", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-PCB-01", "ECAD / Courtyard", "FB2 Ferrite Bead Clearance", "72.0, 28.0", "±0.15", ">=1.5 mm clear of J_SFP_OPT SMD courtyard", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-CONN-01", "ECAD / Mechanical", "USB-C PD Front Receptacle", "89.0, 60.5", "±0.15", ">=0.60 mm clear to boss; cutout 10.2×4.2 mm", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-CONN-02", "ECAD / Mechanical", "SFP+ 10G Optical Aperture (SFF-8432)", "14.40 × 9.40", "±0.15", "+0.50 mm W / +0.45 mm H over 13.9×8.95 cage", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-SEAL-01", "Mechanical / Sealing", "Silicone Perimeter Gasket", "1.50 × 0.80", "±0.10", "20–30% compression; fillets R3.4 outer / R2.0 inner", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-FOOT-01", "Mechanical / Base", "Elastomer Rubber Foot", "Ø12.40 × 1.60", "±0.15", "Flush seat, inset 14 mm from outer chassis edge", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-CNC-01", "DFM / Machining", "CNC Internal Cavity Corner Fillet", "1.80", "+0.20/-0.00", "Ø3.0 mm endmill no chatter; min wall 2.50 mm", "VERIFIED_OPO-HUB-08_v2"],
    ["MI-OPT-01", "Optical / Placeholder", "Compact Spectral/Camera Barrel Mount", "TBD (M12 / Ø14)", "±0.02", "Concentricity <=0.05 mm; lock after OPO-CAM-10", "PLACEHOLDER_V1"],
    ["MI-OPT-02", "Optical / Placeholder", "Fiber Ferrule / LC Duplex Mate", "Ø1.25 / Ø2.50", "±0.01", "RL >=50 dB APC / >=35 dB UPC; lock after OPO-QKD-12", "PLACEHOLDER_V1"],
    ["MI-WEAR-01", "Wearable / Placeholder", "Watch/Glass Pogo-Pin Charge Interface", "2.54 pitch, Ø1.20", "±0.05", "0.50 mm spring travel; lock after OPO-WCH-02", "PLACEHOLDER_V1"]
  ];
  const miBody = document.getElementById("mi-tbody");
  const miSearch = document.getElementById("mi-search");
  const miStatusBtns = document.querySelectorAll("[data-mi-status]");
  let miFilter = "all";
  function renderInterfaces() {
    const q = (miSearch?.value || "").trim().toLowerCase();
    const rows = INTERFACES.filter((r) => (miFilter === "all" || r[6].startsWith(miFilter)) && (!q || r.some((c) => c.toLowerCase().includes(q))));
    miBody.innerHTML = rows.length ? rows.map((r) => `<tr><td class="mono"><strong>${r[0]}</strong></td><td>${r[1]}</td><td>${r[2]}</td><td class="mono">${r[3]}</td><td class="mono">${r[4]}</td><td>${r[5]}</td><td><span class="badge ${r[6].startsWith("VERIFIED") ? "badge-pass" : "badge-amber"}">${r[6]}</span></td></tr>`).join("") : `<tr><td colspan="7" style="text-align:center;color:var(--ink-muted);padding:20px;">No mating interfaces match "${esc(q)}".</td></tr>`;
  }
  miSearch?.addEventListener("input", renderInterfaces);
  miStatusBtns.forEach((b) => b.addEventListener("click", () => {
    miFilter = b.dataset.miStatus;
    miStatusBtns.forEach((x) => x.setAttribute("aria-selected", String(x === b)));
    renderInterfaces();
  }));
  renderInterfaces();

  // 7. CLI Preview & 8. CNSA 2.0 Checker
  const CLI_OUTPUTS = {
    status: { ep: "GET /status", out: `{\n  "service": "opo-core-01",\n  "runtime_version": "2.02.0",\n  "hw_baseline": "v0.8.92 (145 BOM lines)",\n  "rsi_baseline": "v0.67",\n  "theorems_cumulative": 5520,\n  "drive_files_indexed": 14969,\n  "cumulative_tests": "721 PASS",\n  "cnsa_2_0": { "transcript_bytes": 10355, "days_to_gate": 7, "slh_dsa_approved_mode": false }\n}` },
    engines: { ep: "GET /engines/summary", out: `{\n  "redcomm_failover": { "p50_ms": 10.12, "p99_ms": 13.0, "drops": 0 },\n  "oisl_103": { "aperture_mm": 100, "rx_4000km_dbm": -33.95, "margin_db": 1.05 },\n  "qkd_hybrid": { "loss_db": 4.43, "key_rate_s": 10078, "pool_reserve": 1024 },\n  "drn02_revA": { "unit_usd": 2516.44, "hover_min": 102.2, "status": "7 PASS / 5 FAIL_FLAG" }\n}` },
    redcomm: { ep: "GET /redcomm/priority/classify?header=u%3D1%2C+i", out: `{\n  "rfc": "RFC 9218", "queue_class": "L4S_ECT1_EXPRESS", "mpquic_rfc": "RFC 10069", "regen_ho_rtt_ms": 4.0\n}` },
    pqc: { ep: "GET /pqc?check=ML-DSA-87", out: `{\n  "algorithm": "ML-DSA-87", "standard": "NIST FIPS 204", "combined_transcript_b": 10355, "status": "APPROVED_DESIGN_ALIGNMENT", "sig_bytes": 4627\n}` },
    mcp: { ep: "RPC skills/list (io.modelcontextprotocol/skills)", out: `{\n  "mcp_spec": "2026-07-28",\n  "parity_roadmap": "v0.62 (7/7 CHECKS PASS)",\n  "rpc_methods": ["skills/list", "skills/get"],\n  "limits": { "max_files": 512, "max_bytes_mib": 16, "sha256_required": true },\n  "router_cliff": { "model": "gpt-6.3-astra", "cliff_input_tokens": 272000, "coding_default": "claude-opus-5-6" }\n}` },
    hdp04: { ep: "opo doctor --hw-v0892 --parity-v062", out: `{\n  "bom_lines": 145,\n  "blocked_nrnd": "PCA9548APWR",\n  "active_replacement": "TCA9548APWR (53,216 DK stock)",\n  "open_defects": ["DEF-HW-081 (TMP117AIDRVR, 26w LT)", "DEF-HW-043 (ADAU1761BCPZ, 52w LT)"]\n}` }
  };
  const cliBtns = document.querySelectorAll(".cli-cmd-btn");
  cliBtns.forEach((b) => b.addEventListener("click", () => {
    cliBtns.forEach((x) => x.setAttribute("aria-selected", String(x === b)));
    const it = CLI_OUTPUTS[b.dataset.cli];
    if (it) { document.getElementById("cli-endpoint").textContent = it.ep; document.getElementById("cli-output").textContent = it.out; }
  }));
  document.getElementById("cli-endpoint").textContent = CLI_OUTPUTS.status.ep;
  document.getElementById("cli-output").textContent = CLI_OUTPUTS.status.out;

  const PQC_MAP = {
    "ML-KEM-1024": { ok: true, std: "NIST FIPS 203", role: "Key Encapsulation (1,568 B pk/ct)" },
    "ML-DSA-87": { ok: true, std: "NIST FIPS 204", role: "Digital Signatures (2,592 B pk, 4,627 B sig)" },
    "AES-256": { ok: true, std: "FIPS 197", role: "Symmetric Payload Encryption" },
    "SHA-384": { ok: true, std: "FIPS 180-4", role: "Digest / Integrity (48 B / 64 B)" },
    "LMS": { ok: true, std: "NIST SP 800-208", role: "Single-tree Stateful Firmware/SW Signing" },
    "XMSS": { ok: true, std: "NIST SP 800-208", role: "Single-tree Stateful Firmware/SW Signing" },
    "SLH-DSA": { ok: "optional", std: "NIST FIPS 205", role: "Optional non-NSS ONLY — DISABLED (=0) in Approved Mode" },
    "ML-KEM-768": { ok: false, std: "Non-CNSA 2.0", role: "Rejected under CNSA 2.0. Upgrade to ML-KEM-1024." },
    "ML-DSA-65": { ok: false, std: "Non-CNSA 2.0", role: "Rejected under CNSA 2.0. Upgrade to ML-DSA-87." },
    "HSS": { ok: false, std: "Multi-tree Disallowed", role: "Rejected by CNSA 2.0 FAQ. Use single-tree LMS." },
    "XMSSMT": { ok: false, std: "Multi-tree Disallowed", role: "Rejected by CNSA 2.0 FAQ. Use single-tree XMSS." }
  };
  const pqcSel = document.getElementById("pqc-select");
  const pqcApp = document.getElementById("pqc-approved-mode");
  const pqcRes = document.getElementById("pqc-result");
  function updatePqc() {
    const alg = pqcSel.value, app = pqcApp.checked, e = PQC_MAP[alg];
    const badge = e.ok === true ? `<span class="badge badge-pass">PASS · APPROVED</span>` : (e.ok === "optional" ? `<span class="badge ${app ? "badge-red" : "badge-amber"}">${app ? "BLOCKED IN APPROVED MODE" : "OPTIONAL NON-NSS"}</span>` : `<span class="badge badge-red">REJECTED</span>`);
    const txt = e.ok === true ? `Mandated (${e.std}). ${e.role}` : (e.ok === "optional" && app ? `SLH-DSA (${e.std}) is disabled (flag = 0) under --approved-mode.` : e.role);
    pqcRes.innerHTML = `<div style="display:flex;gap:10px;align-items:center;margin-bottom:6px;"><strong class="mono">${alg}</strong>${badge}</div><div>${txt}</div><div class="mono" style="font-size:0.74rem;color:var(--ink-faint);margin-top:6px;">Design alignment only — NOT official FIPS 140-3 / CMVP or NIAP certification.</div>`;
  }
  pqcSel.addEventListener("change", updatePqc);
  pqcApp.addEventListener("change", updatePqc);
  updatePqc();
})();
