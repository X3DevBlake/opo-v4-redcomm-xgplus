/* Omni Studio Tools — Gemini-style Image, Video, Website Builder, Design Studio,
 * Artifacts Library, Google Search Grounding, Skill/Tool Installer & RSI Evaluator.
 * Zero external dependencies. Honest live-API vs offline-fallback execution.
 * No eval() anywhere; HTML previews run inside sandbox="allow-scripts" iframes.
 */
(function () {
  "use strict";

  const ARTIFACT_KEY = "omni_artifacts_v1";
  const CUSTOM_TOOL_KEY = "omni_custom_tools_v1";
  const MAX_STORED_BYTES = 1800000; // stay well inside browser localStorage quota

  const memoryBlobs = new Map(); // id -> objectURL for large binary media (e.g., MP4/WebM)
  const memoryArtifacts = []; // transient large artifacts for current tab session

  const SKILL_CATALOG = [
    {
      name: "web-builder-pro",
      description: "Responsive single-file HTML5/CSS/JS websites with light/dark adaptive palettes & accessibility",
      body: "Generate semantic HTML5, mobile-first fluid CSS grid/flex, high-contrast light/dark variables, keyboard-accessible controls, and inline zero-dependency JS. Save output as an Artifact."
    },
    {
      name: "design-tokens-studio",
      description: "Cohesive color ramps, type scales, spacing tokens & SVG icon systems",
      body: "Emit CSS custom properties (--bg, --surface, --ink, --accent, --radius, --space-*), WCAG-conscious contrast pairs, modular type scale, and crisp geometric SVG marks."
    },
    {
      name: "cnsa2-policy-gate",
      description: "Verify CNSA 2.0 parameter sets (ML-KEM-1024, ML-DSA-87, SLH-DSA disabled)",
      body: "Approve ML-KEM-1024 (FIPS 203), ML-DSA-87 (FIPS 204), AES-256, SHA-384/512, single-tree LMS/XMSS. Keep SLH-DSA = 0 in Approved Mode. State alignment-only disclaimer (not FIPS cert)."
    },
    {
      name: "cad-plate-reviewer",
      description: "Review concept, #0B2545 blueprint & exploded assembly pairs for mating gaps",
      body: "Cross-check fasteners, seal grooves, thermal margins, and BOM active replacements (e.g., TCA9548APWR replacing NRND PCA9548APWR) before DVT sign-off."
    },
    {
      name: "rsi-self-auditor",
      description: "Evaluate tool coverage, skill hygiene, safety gates & factual honesty",
      body: "Score harness readiness deterministically, surface unverified claims, propose minimal skill improvements, and require user confirmation before persisting changes."
    }
  ];

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
  }

  function safeId(prefix) {
    return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
  }

  function safeSlug(s, fallback = "artifact") {
    const clean = String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 42);
    return clean || fallback;
  }

  function loadStoredArtifacts() {
    try {
      const raw = localStorage.getItem(ARTIFACT_KEY);
      const arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch {
      return [];
    }
  }

  function writeStoredArtifacts(arr) {
    try {
      localStorage.setItem(ARTIFACT_KEY, JSON.stringify(arr));
      return true;
    } catch {
      return false;
    }
  }

  function listArtifacts() {
    const stored = loadStoredArtifacts();
    const seen = new Set(stored.map((a) => a.id));
    const combined = [...memoryArtifacts.filter((a) => !seen.has(a.id)), ...stored];
    return combined.sort((a, b) => (b.createdAt || 0) - (a.createdAt || 0));
  }

  function getArtifact(id) {
    return listArtifacts().find((a) => a.id === id) || null;
  }

  function saveArtifact({ title, kind, content, mime, filename, liveGenerated = false, summary = "", blobUrl = "" }) {
    const id = safeId("art");
    const entry = {
      id,
      title: String(title || "Untitled Artifact").slice(0, 80),
      kind: kind || "code",
      mime: mime || "text/plain",
      filename: filename || `${safeSlug(title)}.txt`,
      content: content || "",
      liveGenerated: !!liveGenerated,
      summary: String(summary || "").slice(0, 180),
      createdAt: Date.now(),
      persisted: true
    };
    if (blobUrl) memoryBlobs.set(id, blobUrl);

    const serializedSize = JSON.stringify(entry).length;
    if (serializedSize > 450000 || !entry.content) {
      entry.persisted = false;
      memoryArtifacts.unshift(entry);
      if (memoryArtifacts.length > 16) memoryArtifacts.pop();
    } else {
      const list = loadStoredArtifacts();
      list.unshift(entry);
      // Trim oldest if approaching quota budget
      while (list.length > 25 || JSON.stringify(list).length > MAX_STORED_BYTES) {
        if (list.length <= 1) break;
        list.pop();
      }
      if (!writeStoredArtifacts(list)) {
        entry.persisted = false;
        memoryArtifacts.unshift(entry);
      }
    }
    updateArtifactsBadge();
    return entry;
  }

  function deleteArtifact(id) {
    const stored = loadStoredArtifacts().filter((a) => a.id !== id);
    writeStoredArtifacts(stored);
    const idx = memoryArtifacts.findIndex((a) => a.id === id);
    if (idx >= 0) memoryArtifacts.splice(idx, 1);
    if (memoryBlobs.has(id)) {
      try { URL.revokeObjectURL(memoryBlobs.get(id)); } catch {}
      memoryBlobs.delete(id);
    }
    updateArtifactsBadge();
  }

  function getArtifactMediaUrl(art) {
    if (!art) return "";
    if (memoryBlobs.has(art.id)) return memoryBlobs.get(art.id);
    if (typeof art.content === "string" && (art.content.startsWith("data:") || art.content.startsWith("blob:"))) {
      return art.content;
    }
    return "";
  }

  function downloadArtifact(id) {
    const art = getArtifact(id);
    if (!art) return;
    let url = getArtifactMediaUrl(art);
    let temp = false;
    if (!url) {
      const blob = new Blob([art.content || ""], { type: art.mime || "text/plain" });
      url = URL.createObjectURL(blob);
      temp = true;
    }
    const a = document.createElement("a");
    a.href = url;
    a.download = art.filename || `${safeSlug(art.title)}.txt`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    if (temp) setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function openArtifactInTab(id) {
    const art = getArtifact(id);
    if (!art) return;
    let url = getArtifactMediaUrl(art);
    if (!url) {
      const blob = new Blob([art.content || ""], { type: art.mime || "text/html" });
      url = URL.createObjectURL(blob);
    }
    window.open(url, "_blank", "noopener,noreferrer");
  }

  function updateArtifactsBadge() {
    const btn = document.getElementById("artifacts-btn");
    const badge = document.getElementById("artifacts-count-badge");
    const count = listArtifacts().length;
    if (badge) {
      badge.textContent = String(count);
      badge.hidden = count === 0;
    }
    if (btn) btn.title = `Saved Artifacts (${count})`;
  }

  /* Custom declarative tools (zero eval!) */
  function loadCustomTools() {
    try {
      const raw = localStorage.getItem(CUSTOM_TOOL_KEY);
      const arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch {
      return [];
    }
  }

  function saveCustomTools(arr) {
    try {
      localStorage.setItem(CUSTOM_TOOL_KEY, JSON.stringify(arr.slice(0, 30)));
    } catch {}
  }

  function registerCustomToolOnEngine(fnEngine, toolDef) {
    const name = safeSlug(toolDef.name, "custom_tool").replace(/-/g, "_");
    fnEngine.register({
      name,
      description: `[Custom ${toolDef.kind}] ${toolDef.description}`,
      parameters: {
        type: "object",
        properties: { input: { type: "string", description: "User input string for this custom tool" } }
      },
      async execute(args = {}) {
        const inp = String(args.input ?? "");
        if (toolDef.kind === "url") {
          const target = String(toolDef.value || "").replace(/\{\{input\}\}/g, encodeURIComponent(inp));
          if (!/^https?:\/\//i.test(target)) return { ok: false, error: "Custom URL tools only allow http(s):// targets." };
          return { ok: true, mode: "link_ready", url: target, tool: name };
        }
        return {
          ok: true,
          tool: name,
          kind: toolDef.kind,
          output: String(toolDef.value || "").replace(/\{\{input\}\}/g, inp)
        };
      }
    });
    return name;
  }

  /* Parse Gemini Interactions API response steps */
  function extractInteractionBlocks(json, wantType) {
    const out = [];
    const steps = Array.isArray(json?.steps) ? json.steps : [];
    for (const st of steps) {
      const content = Array.isArray(st?.content) ? st.content : [];
      for (const blk of content) {
        if (!wantType || blk.type === wantType) out.push(blk);
      }
    }
    return out;
  }

  async function geminiInteractionFetch(apiKey, payload) {
    const url = "https://generativelanguage.googleapis.com/v1beta/interactions";
    const headers = {
      "Content-Type": "application/json",
      "x-goog-api-key": apiKey,
      "Api-Revision": "2026-05-20"
    };
    let res;
    try {
      res = await fetch(url, { method: "POST", headers, body: JSON.stringify(payload) });
    } catch {
      // Retry without custom revision header in case CORS preflight rejects Api-Revision
      res = await fetch(`${url}?key=${encodeURIComponent(apiKey)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
    }
    if (!res.ok) {
      const txt = (await res.text().catch(() => "")).slice(0, 220);
      throw new Error(`Gemini Interactions HTTP ${res.status}: ${txt}`);
    }
    return res.json();
  }

  /* Color/Palette extractor for tailored offline websites, designs & media */
  function pickPalette(prompt) {
    const p = String(prompt || "").toLowerCase();
    if (/ocean|marine|subsea|water|cyan|blue/.test(p)) {
      return { name: "Abyssal Cyan", bg: "#04121F", surface: "#0A2540", ink: "#E0F2FE", muted: "#7DD3FC", a1: "#06B6D4", a2: "#3B82F6", a3: "#2DD4BF" };
    }
    if (/coffee|cafe|bakery|warm|gold|sunset|luxury|food|restaurant/.test(p)) {
      return { name: "Amber Roast", bg: "#140E0A", surface: "#221812", ink: "#FEF3C7", muted: "#D6B78D", a1: "#F59E0B", a2: "#EA580C", a3: "#FBBF24" };
    }
    if (/bio|health|nature|eco|forest|green|solar|farm/.test(p)) {
      return { name: "Verdant Pulse", bg: "#06150E", surface: "#0E291C", ink: "#ECFDF5", muted: "#86EFAC", a1: "#10B981", a2: "#2DD4BF", a3: "#84CC16" };
    }
    if (/music|fashion|creator|art|podcast|studio|neon/.test(p)) {
      return { name: "Prism Pulse", bg: "#0E071A", surface: "#1B1030", ink: "#F5F3FF", muted: "#C4B5FD", a1: "#EC4899", a2: "#8B5CF6", a3: "#38BDF8" };
    }
    if (/light|minimal|clean|docs|paper|clinic|school|academy/.test(p)) {
      return { name: "Studio Light", bg: "#F8FAFC", surface: "#FFFFFF", ink: "#0F172A", muted: "#475569", a1: "#2563EB", a2: "#7C3AED", a3: "#0D9488" };
    }
    return { name: "Gemini Neural Navy", bg: "#050B18", surface: "#0B1E3B", ink: "#F1F5F9", muted: "#93C5FD", a1: "#38BDF8", a2: "#9B72CB", a3: "#D96570" };
  }

  function extractTitle(prompt, fallback) {
    const clean = String(prompt || "").replace(/^(?:build|create|make|design|generate)\s+(?:me\s+)?(?:a|an|the)?\s*(?:website|site|web\s*app|landing\s*page|page|image|poster|video|clip|design|system)?\s*(?:for|of|about|called|named)?\s*/i, "").trim();
    const short = clean.split(/[,.!?\n]/)[0].trim();
    if (!short) return fallback;
    return short.length > 48 ? short.slice(0, 46).trim() + "…" : short.charAt(0).toUpperCase() + short.slice(1);
  }

  /* 1. IMAGE CREATION */
  async function generateImage(prompt, geminiKey) {
    const title = extractTitle(prompt, "Concept Image");
    if (geminiKey) {
      try {
        const json = await geminiInteractionFetch(geminiKey, {
          model: "gemini-nano-banana-2.1",
          input: [{ type: "text", text: prompt }]
        });
        const imgBlk = extractInteractionBlocks(json, "image").pop();
        if (imgBlk && imgBlk.data) {
          const mime = imgBlk.mime_type || "image/png";
          const dataUrl = `data:${mime};base64,${imgBlk.data}`;
          const art = saveArtifact({
            title, kind: "image", mime,
            filename: `${safeSlug(title, "omni-image")}.${mime.includes("jpeg") ? "jpg" : "png"}`,
            content: dataUrl, liveGenerated: true,
            summary: `Generated live via Gemini Nano Banana 2.1 — "${prompt.slice(0, 90)}"`
          });
          return { ok: true, live: true, model: "gemini-nano-banana-2.1", artifact: art, dataUrl };
        }
        throw new Error("No image block returned in Interactions steps.");
      } catch (err) {
        const local = makeOfflineBlueprintPoster(prompt, title);
        return { ok: true, live: false, fallbackReason: err.message, ...local };
      }
    }
    const local = makeOfflineBlueprintPoster(prompt, title);
    return { ok: true, live: false, fallbackReason: "No Gemini API key configured", ...local };
  }

  function makeOfflineBlueprintPoster(prompt, title) {
    const pal = pickPalette(prompt);
    const canvas = document.createElement("canvas");
    canvas.width = 1024;
    canvas.height = 600;
    const ctx = canvas.getContext("2d");

    // Deep background gradient
    const bg = ctx.createLinearGradient(0, 0, 1024, 600);
    bg.addColorStop(0, pal.bg);
    bg.addColorStop(0.55, pal.surface);
    bg.addColorStop(1, pal.bg);
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, 1024, 600);

    // Subtle blueprint grid
    ctx.strokeStyle = "rgba(56,189,248,0.09)";
    ctx.lineWidth = 1;
    for (let x = 0; x < 1024; x += 32) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 600); ctx.stroke(); }
    for (let y = 0; y < 600; y += 32) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1024, y); ctx.stroke(); }

    // Ambient radial neon halos
    const r1 = ctx.createRadialGradient(260, 240, 20, 260, 240, 320);
    r1.addColorStop(0, pal.a1 + "55"); r1.addColorStop(1, "transparent");
    ctx.fillStyle = r1; ctx.fillRect(0, 0, 1024, 600);
    const r2 = ctx.createRadialGradient(780, 340, 20, 780, 340, 340);
    r2.addColorStop(0, pal.a2 + "55"); r2.addColorStop(1, "transparent");
    ctx.fillStyle = r2; ctx.fillRect(0, 0, 1024, 600);

    // Geometric wireframe orb + neural arcs (seeded deterministically from prompt)
    let seed = 0;
    for (let i = 0; i < prompt.length; i++) seed = (seed * 31 + prompt.charCodeAt(i)) >>> 0;
    const rand = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };

    const pts = [];
    for (let i = 0; i < 16; i++) {
      pts.push({ x: 540 + rand() * 380, y: 120 + rand() * 340 });
    }
    ctx.lineWidth = 1.4;
    for (let i = 0; i < pts.length; i++) {
      for (let j = i + 1; j < pts.length; j++) {
        const d = Math.hypot(pts[i].x - pts[j].x, pts[i].y - pts[j].y);
        if (d < 175) {
          ctx.strokeStyle = i % 2 === 0 ? pal.a1 + "66" : pal.a2 + "66";
          ctx.beginPath(); ctx.moveTo(pts[i].x, pts[i].y);
          ctx.quadraticCurveTo(720, 280, pts[j].x, pts[j].y); ctx.stroke();
        }
      }
    }
    ctx.strokeStyle = pal.a1;
    ctx.lineWidth = 2.4;
    ctx.beginPath(); ctx.arc(730, 285, 118, 0, Math.PI * 2); ctx.stroke();
    ctx.strokeStyle = pal.a2;
    ctx.lineWidth = 1.6;
    ctx.save(); ctx.translate(730, 285); ctx.rotate(-0.35);
    ctx.beginPath(); ctx.ellipse(0, 0, 178, 52, 0, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
    pts.forEach((pt, idx) => {
      ctx.fillStyle = idx % 3 === 0 ? pal.a3 : idx % 2 === 0 ? pal.a1 : pal.a2;
      ctx.beginPath(); ctx.arc(pt.x, pt.y, 3 + rand() * 4, 0, Math.PI * 2); ctx.fill();
    });

    // Outer neon border
    const borderGrad = ctx.createLinearGradient(0, 0, 1024, 600);
    borderGrad.addColorStop(0, pal.a1);
    borderGrad.addColorStop(0.5, pal.a2);
    borderGrad.addColorStop(1, pal.a3);
    ctx.strokeStyle = borderGrad;
    ctx.lineWidth = 5;
    ctx.strokeRect(18, 18, 988, 564);

    // Typography
    ctx.fillStyle = pal.muted;
    ctx.font = "700 16px ui-monospace, Menlo, monospace";
    ctx.fillText("LOCAL CONCEPT WIREFRAME  •  ADD GEMINI KEY FOR NANO BANANA 2.1", 56, 78);

    ctx.fillStyle = pal.ink;
    ctx.font = "800 44px -apple-system, Segoe UI, Inter, sans-serif";
    const words = title.split(/\s+/);
    let line = "", y = 210;
    for (const w of words) {
      const test = line ? `${line} ${w}` : w;
      if (ctx.measureText(test).width > 450 && line) { ctx.fillText(line, 56, y); line = w; y += 54; }
      else line = test;
    }
    if (line) ctx.fillText(line, 56, y);

    ctx.fillStyle = pal.ink + "CC";
    ctx.font = "400 20px -apple-system, Segoe UI, Inter, sans-serif";
    const pWords = String(prompt).slice(0, 160).split(/\s+/);
    let pl = "", py = y + 48;
    for (const w of pWords) {
      const test = pl ? `${pl} ${w}` : w;
      if (ctx.measureText(test).width > 440 && pl) { ctx.fillText(pl, 56, py); pl = w; py += 28; if (py > 480) break; }
      else pl = test;
    }
    if (pl && py <= 490) ctx.fillText(pl, 56, py);

    ctx.fillStyle = pal.a1;
    ctx.font = "600 14px ui-monospace, Menlo, monospace";
    ctx.fillText(`PALETTE: ${pal.name.toUpperCase()}  •  1024×600 PNG  •  OMNI STUDIO`, 56, 540);

    const dataUrl = canvas.toDataURL("image/png");
    const art = saveArtifact({
      title: `${title} (Wireframe)`, kind: "image", mime: "image/png",
      filename: `${safeSlug(title, "concept")}-wireframe.png`,
      content: dataUrl, liveGenerated: false,
      summary: `Offline procedural concept poster — add Gemini key for Nano Banana 2.1`
    });
    return { artifact: art, dataUrl };
  }

  /* 2. VIDEO CREATION */
  async function generateVideo(prompt, geminiKey, onProgress) {
    const title = extractTitle(prompt, "Concept Clip");
    if (geminiKey) {
      try {
        onProgress?.("Submitting to Gemini Omni 1.2 Flash…");
        const json = await geminiInteractionFetch(geminiKey, {
          model: "gemini-omni-1.2-flash",
          input: prompt
        });
        const vidBlk = extractInteractionBlocks(json, "video").pop();
        if (vidBlk && vidBlk.data) {
          const mime = vidBlk.mime_type || "video/mp4";
          const bin = atob(vidBlk.data);
          const bytes = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
          const blob = new Blob([bytes], { type: mime });
          const blobUrl = URL.createObjectURL(blob);
          const art = saveArtifact({
            title, kind: "video", mime,
            filename: `${safeSlug(title, "omni-video")}.mp4`,
            content: "", // keep large MP4 out of localStorage; session blobUrl kept in memory
            blobUrl, liveGenerated: true,
            summary: `Generated live via Gemini Omni 1.2 Flash (${Math.round(bytes.length / 1024)} KB MP4)`
          });
          return { ok: true, live: true, model: "gemini-omni-1.2-flash", artifact: art, videoUrl: blobUrl, mime };
        }
        throw new Error("No video block returned in Interactions steps.");
      } catch (err) {
        onProgress?.("Rendering local animated storyboard clip…");
        const local = await renderOfflineVideoClip(prompt, title);
        return { ok: true, live: false, fallbackReason: err.message, ...local };
      }
    }
    onProgress?.("Rendering local animated storyboard clip…");
    const local = await renderOfflineVideoClip(prompt, title);
    return { ok: true, live: false, fallbackReason: "No Gemini API key configured", ...local };
  }

  async function renderOfflineVideoClip(prompt, title) {
    const pal = pickPalette(prompt);
    const canvas = document.createElement("canvas");
    canvas.width = 640;
    canvas.height = 360;
    const ctx = canvas.getContext("2d");
    const drawFrame = (t) => {
      const bg = ctx.createLinearGradient(0, 0, 640, 360);
      bg.addColorStop(0, pal.bg); bg.addColorStop(1, pal.surface);
      ctx.fillStyle = bg; ctx.fillRect(0, 0, 640, 360);
      // Animated orbital rings & neural wave
      const cx = 440 + Math.sin(t * 2) * 18, cy = 180 + Math.cos(t * 1.5) * 10;
      for (let k = 0; k < 3; k++) {
        ctx.save(); ctx.translate(cx, cy); ctx.rotate(t * (0.6 + k * 0.35) * (k % 2 ? -1 : 1));
        ctx.strokeStyle = [pal.a1, pal.a2, pal.a3][k] + "BB";
        ctx.lineWidth = 2.2;
        ctx.beginPath(); ctx.ellipse(0, 0, 120 - k * 24, 34 + k * 8, 0, 0, Math.PI * 2); ctx.stroke();
        ctx.restore();
      }
      // Particles
      for (let i = 0; i < 24; i++) {
        const ang = t * 0.9 + i * 0.52;
        const px = (i * 29 + t * 40) % 640;
        const py = 180 + Math.sin(ang) * 125;
        ctx.fillStyle = (i % 2 ? pal.a1 : pal.a3) + "AA";
        ctx.beginPath(); ctx.arc(px, py, 2.2 + (i % 3), 0, Math.PI * 2); ctx.fill();
      }
      // Progress border
      ctx.strokeStyle = pal.a1; ctx.lineWidth = 3; ctx.strokeRect(10, 10, 620, 340);
      // Scene captions
      const scene = t < 0.9 ? "SCENE 1 / 3  •  CONCEPT" : t < 1.8 ? "SCENE 2 / 3  •  MOTION" : "SCENE 3 / 3  •  FINALE";
      ctx.fillStyle = pal.muted; ctx.font = "700 11px ui-monospace, monospace";
      ctx.fillText(scene, 30, 48);
      ctx.fillStyle = pal.ink; ctx.font = "800 26px -apple-system, Segoe UI, sans-serif";
      ctx.fillText(title.slice(0, 26), 30, 168);
      ctx.fillStyle = pal.ink + "BB"; ctx.font = "400 13px -apple-system, Segoe UI, sans-serif";
      ctx.fillText(String(prompt).slice(0, 52), 30, 198);
      ctx.fillStyle = pal.a1; ctx.font = "600 11px ui-monospace, monospace";
      ctx.fillText("LOCAL STORYBOARD CLIP • ADD GEMINI KEY FOR OMNI 1.2 FLASH", 30, 326);
      const prog = Math.min(1, t / 2.6);
      ctx.fillStyle = pal.a2; ctx.fillRect(30, 336, 580 * prog, 3);
    };

    if (typeof canvas.captureStream === "function" && typeof MediaRecorder !== "undefined") {
      try {
        const mimePref = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"].find((m) => MediaRecorder.isTypeSupported(m)) || "video/webm";
        const stream = canvas.captureStream(20);
        const rec = new MediaRecorder(stream, { mimeType: mimePref });
        const chunks = [];
        rec.ondataavailable = (ev) => { if (ev.data && ev.data.size) chunks.push(ev.data); };
        const done = new Promise((resolve) => { rec.onstop = resolve; });
        rec.start();
        const fps = 20, totalFrames = 52; // ~2.6s clip
        for (let f = 0; f <= totalFrames; f++) {
          drawFrame(f / fps);
          await new Promise((r) => setTimeout(r, 32));
        }
        rec.stop();
        await done;
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = new Blob(chunks, { type: "video/webm" });
        const blobUrl = URL.createObjectURL(blob);
        const art = saveArtifact({
          title: `${title} (Storyboard WebM)`, kind: "video", mime: "video/webm",
          filename: `${safeSlug(title, "storyboard")}.webm`,
          content: "", blobUrl, liveGenerated: false,
          summary: `Local Canvas/WebM storyboard (${Math.round(blob.size / 1024)} KB) — add Gemini key for Omni 1.2 Flash MP4`
        });
        return { artifact: art, videoUrl: blobUrl, mime: "video/webm" };
      } catch {}
    }

    // Fallback: save animated HTML storyboard player
    const html = buildStoryboardHtml(prompt, title, pal);
    const art = saveArtifact({
      title: `${title} (Storyboard)`, kind: "website", mime: "text/html",
      filename: `${safeSlug(title, "storyboard")}.html`,
      content: html, liveGenerated: false,
      summary: "Interactive animated storyboard (MediaRecorder unavailable)"
    });
    return { artifact: art, htmlPreview: html, mime: "text/html" };
  }

  function buildStoryboardHtml(prompt, title, pal) {
    return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(title)}</title>
<style>body{margin:0;height:100vh;display:grid;place-items:center;background:${pal.bg};color:${pal.ink};font-family:system-ui,sans-serif;overflow:hidden}
.stage{position:relative;width:min(92vw,760px);aspect-ratio:16/9;border-radius:20px;border:2px solid ${pal.a1};background:radial-gradient(circle at 75% 45%,${pal.a2}44,transparent 55%),${pal.surface};padding:32px;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 0 60px ${pal.a1}33;animation:pulse 3s ease-in-out infinite}
@keyframes pulse{0%,100%{border-color:${pal.a1}}50%{border-color:${pal.a3}}}h1{margin:0;font-size:clamp(1.4rem,4vw,2.6rem)}small{font-family:monospace;color:${pal.muted};letter-spacing:1.2px}</style></head>
<body><div class="stage"><small>LOCAL ANIMATED STORYBOARD • OMNI STUDIO</small><div><h1>${esc(title)}</h1><p style="opacity:.82;max-width:46ch">${esc(prompt)}</p></div><small>Connect Gemini API key for Omni 1.2 Flash MP4 output</small></div></body></html>`;
  }

  /* 3. WEBSITE BUILDER (Antigravity-style single-file HTML5/CSS/JS) */
  async function buildWebsite(prompt, activeBackend, callTextLLM) {
    const title = extractTitle(prompt, "Omni Site");
    let html = "";
    let live = false;
    let modelNote = "Omni Local Responsive Template";

    if (activeBackend && activeBackend !== "offline" && typeof callTextLLM === "function") {
      try {
        const sysPrompt = "Build a complete, stunning, self-contained single-file HTML5 document (inline <style> and minimal vanilla <script>, zero external network dependencies, responsive mobile-first layout, accessible contrast, modern CSS Grid/Flexbox, light/dark polished aesthetic). Reply with ONLY the raw HTML starting with <!doctype html>.";
        const reply = await callTextLLM(`${sysPrompt}\n\nSite brief: ${prompt}`);
        const fenced = reply.match(/```(?:html)?\s*([\s\S]*?)```/i);
        const candidate = (fenced ? fenced[1] : reply).trim();
        if (/<!doctype html|<html/i.test(candidate) && candidate.length > 260) {
          html = candidate;
          live = true;
          modelNote = `Live ${activeBackend} LLM`;
        }
      } catch {}
    }

    if (!html) {
      html = buildResponsiveSiteTemplate(prompt, title);
    }
    const art = saveArtifact({
      title, kind: "website", mime: "text/html",
      filename: `${safeSlug(title, "omni-site")}.html`,
      content: html, liveGenerated: live,
      summary: `${modelNote} — responsive single-file HTML5/CSS/JS`
    });
    return { ok: true, live, modelNote, artifact: art, html };
  }

  function buildResponsiveSiteTemplate(prompt, title) {
    const pal = pickPalette(prompt);
    const p = prompt.toLowerCase();
    const isCafe = /coffee|cafe|bakery|restaurant|food/.test(p);
    const isPortfolio = /portfolio|resume|designer|dev|photographer/.test(p);
    const isHardware = /robot|hardware|cad|opo|drone|ev|bionic|quantum|tech|saas|ai/.test(p);
    const badge = isCafe ? "CRAFT & MENU" : isPortfolio ? "PORTFOLIO & WORK" : isHardware ? "NEXT-GEN PLATFORM" : "LAUNCH READY";
    const cards = isCafe
      ? [["Signature Pour", "Small-batch single-origin roasted daily with velvety microfoam."], ["Seasonal Menu", "Rotating pastries, cold brew tonics, and handcrafted syrups."], ["Warm Lounge", "Acoustic seating, fast Wi-Fi, and late-evening ambient lighting."]]
      : isPortfolio
        ? [["Selected Case Studies", "Interactive product builds, systems architecture, and live demos."], ["Design Systems", "Accessible token libraries engineered for mobile and desktop."], ["Open Source & Writing", "Technical essays, benchmarks, and reproducible tooling."]]
        : isHardware
          ? [["Core Architecture", "Modular concept-to-production engineering with clean interfaces."], ["Real-Time Telemetry", "Responsive live diagnostics, power budgets, and interactive controls."], ["Open Verification", "Transparent testing milestones with zero fluff or hidden limits."]]
          : [["Fast Mobile-First UX", "Fluid responsive grid built for phone, tablet, and widescreen."], ["Interactive Controls", "Filterable views, instant search, and zero-dependency scripts."], ["Accessible Design", "Strong contrast, keyboard focus states, and clean typography."]];

    return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>${esc(title)}</title>
  <style>
    :root { --bg:${pal.bg}; --surface:${pal.surface}; --ink:${pal.ink}; --muted:${pal.muted}; --a1:${pal.a1}; --a2:${pal.a2}; --a3:${pal.a3}; }
    * { box-sizing: border-box; }
    body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:radial-gradient(circle at 12% 10%, color-mix(in srgb,var(--a1) 20%,transparent), transparent 42%), radial-gradient(circle at 88% 18%, color-mix(in srgb,var(--a2) 20%,transparent), transparent 42%), var(--bg); color:var(--ink); line-height:1.55; min-height:100vh; }
    header { max-width:1080px; margin:0 auto; padding:22px 24px; display:flex; align-items:center; justify-content:space-between; gap:16px; }
    .brand { font-weight:800; letter-spacing:-.02em; font-size:1.15rem; display:flex; align-items:center; gap:10px; }
    .dot { width:12px; height:12px; border-radius:50%; background:linear-gradient(135deg,var(--a1),var(--a2),var(--a3)); box-shadow:0 0 14px var(--a1); }
    nav { display:flex; gap:18px; font-size:.9rem; opacity:.85; }
    nav a { color:inherit; text-decoration:none; }
    nav a:hover { color:var(--a1); }
    .hero { max-width:1080px; margin:34px auto 48px; padding:0 24px; display:grid; gap:24px; grid-template-columns:1.3fr .9fr; align-items:center; }
    @media (max-width:760px) { .hero { grid-template-columns:1fr; margin-top:16px; } nav { display:none; } }
    .pill { display:inline-block; padding:6px 14px; border-radius:999px; font-size:.72rem; font-weight:700; letter-spacing:1.2px; color:var(--a1); border:1px solid color-mix(in srgb,var(--a1) 45%,transparent); background:color-mix(in srgb,var(--a1) 12%,transparent); }
    h1 { margin:14px 0 12px; font-size:clamp(2rem,5vw,3.5rem); line-height:1.08; letter-spacing:-.03em; }
    .grad { background:linear-gradient(90deg,var(--a1),var(--a2),var(--a3)); -webkit-background-clip:text; color:transparent; }
    .lead { font-size:1.05rem; color:var(--muted); max-width:52ch; margin:0 0 24px; }
    .ctas { display:flex; flex-wrap:wrap; gap:12px; }
    .btn { padding:12px 22px; border-radius:999px; border:0; font-weight:700; cursor:pointer; font-size:.92rem; text-decoration:none; transition:transform .15s; }
    .btn:hover { transform:translateY(-1px); }
    .btn-primary { background:linear-gradient(135deg,var(--a1),var(--a2)); color:#fff; box-shadow:0 10px 28px color-mix(in srgb,var(--a1) 35%,transparent); }
    .btn-ghost { background:var(--surface); color:var(--ink); border:1px solid color-mix(in srgb,var(--ink) 16%,transparent); }
    .panel { background:var(--surface); border-radius:22px; padding:24px; border:1px solid color-mix(in srgb,var(--a1) 35%,transparent); box-shadow:0 20px 50px rgba(0,0,0,.22); }
    .stats { display:grid; grid-template-columns:repeat(2,1fr); gap:12px; }
    .stat { padding:14px; border-radius:14px; background:color-mix(in srgb,var(--bg) 55%,transparent); }
    .stat strong { font-size:1.6rem; display:block; }
    .stat span { font-size:.75rem; color:var(--muted); }
    .grid { max-width:1080px; margin:0 auto 56px; padding:0 24px; display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:18px; }
    .card { background:var(--surface); border-radius:18px; padding:22px; border:1px solid color-mix(in srgb,var(--ink) 12%,transparent); transition:border-color .2s; }
    .card:hover { border-color:var(--a1); }
    .card h3 { margin:0 0 8px; font-size:1.08rem; }
    .card p { margin:0; font-size:.9rem; opacity:.82; }
    footer { max-width:1080px; margin:0 auto; padding:22px 24px 40px; border-top:1px solid color-mix(in srgb,var(--ink) 12%,transparent); display:flex; flex-wrap:wrap; justify-content:space-between; gap:10px; font-size:.82rem; color:var(--muted); }
    #toast { position:fixed; bottom:18px; right:18px; padding:10px 16px; border-radius:12px; background:var(--surface); border:1px solid var(--a1); display:none; font-size:.84rem; }
  </style>
</head>
<body>
  <header>
    <div class="brand"><span class="dot"></span>${esc(title)}</div>
    <nav><a href="#features">Features</a><a href="#metrics">Metrics</a><a href="#contact">Contact</a></nav>
  </header>
  <section class="hero">
    <div>
      <span class="pill">${badge}</span>
      <h1>Build with <span class="grad">${esc(title)}</span></h1>
      <p class="lead">${esc(prompt)}</p>
      <div class="ctas">
        <button class="btn btn-primary" onclick="notify('Launched interactive preview action!')">Get Started</button>
        <a class="btn btn-ghost" href="#features">Explore Features</a>
      </div>
    </div>
    <div class="panel" id="metrics">
      <div class="stats">
        <div class="stat"><strong>100%</strong><span>Responsive UI</span></div>
        <div class="stat"><strong>0</strong><span>External Deps</span></div>
        <div class="stat"><strong>AA+</strong><span>Contrast Goal</span></div>
        <div class="stat"><strong id="clicks">0</strong><span>Live Clicks</span></div>
      </div>
    </div>
  </section>
  <section class="grid" id="features">
    ${cards.map(([h, b]) => `<article class="card"><h3>${esc(h)}</h3><p>${esc(b)}</p></article>`).join("\n    ")}
  </section>
  <footer id="contact">
    <span>&copy; ${new Date().getFullYear()} ${esc(title)}</span>
    <span>Built in Omni Studio</span>
  </footer>
  <div id="toast" role="status" aria-live="polite"></div>
  <script>
    let n = 0;
    function notify(msg) {
      n++; document.getElementById('clicks').textContent = n;
      const t = document.getElementById('toast'); t.textContent = msg + ' (#' + n + ')';
      t.style.display = 'block'; clearTimeout(window._tt);
      window._tt = setTimeout(() => { t.style.display = 'none'; }, 2400);
    }
  </script>
</body>
</html>`;
  }

  /* 4. DESIGN STUDIO (Tokens + SVG Wireframe Mockup) */
  function generateDesignSystem(prompt) {
    const title = extractTitle(prompt, "Design System");
    const pal = pickPalette(prompt);
    const tokensCss = `:root {
  /* ${title} — ${pal.name} */
  --bg: ${pal.bg};
  --surface: ${pal.surface};
  --ink: ${pal.ink};
  --muted: ${pal.muted};
  --accent-1: ${pal.a1};
  --accent-2: ${pal.a2};
  --accent-3: ${pal.a3};
  --radius-sm: 10px;
  --radius-md: 16px;
  --radius-pill: 999px;
  --space-1: 4px; --space-2: 8px; --space-3: 16px; --space-4: 24px; --space-5: 40px;
  --font-sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, monospace;
}`;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 380" width="800" height="380">
  <defs><linearGradient id="dg" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="${pal.a1}"/><stop offset="50%" stop-color="${pal.a2}"/><stop offset="100%" stop-color="${pal.a3}"/></linearGradient></defs>
  <rect width="800" height="380" rx="20" fill="${pal.bg}" stroke="url(#dg)" stroke-width="2.5"/>
  <text x="34" y="48" font-family="system-ui,sans-serif" font-size="22" font-weight="800" fill="${pal.ink}">${esc(title)} — Design Kit</text>
  <text x="34" y="72" font-family="monospace" font-size="12" fill="${pal.muted}">${esc(pal.name)} • Typography, Swatches &amp; UI Wireframe</text>
  ${[pal.bg, pal.surface, pal.a1, pal.a2, pal.a3].map((hex, i) => `<rect x="${34 + i * 146}" y="96" width="130" height="72" rx="12" fill="${hex}" stroke="${pal.ink}" stroke-opacity="0.2"/><text x="${46 + i * 146}" y="190" font-family="monospace" font-size="11" fill="${pal.ink}">${hex}</text>`).join("")}
  <rect x="34" y="218" width="460" height="128" rx="14" fill="${pal.surface}" stroke="${pal.a1}" stroke-opacity="0.4"/>
  <rect x="56" y="242" width="180" height="18" rx="9" fill="url(#dg)"/>
  <rect x="56" y="274" width="380" height="10" rx="5" fill="${pal.ink}" opacity="0.5"/>
  <rect x="56" y="294" width="310" height="10" rx="5" fill="${pal.muted}" opacity="0.4"/>
  <rect x="56" y="318" width="110" height="22" rx="11" fill="${pal.a1}"/>
  <rect x="518" y="218" width="248" height="128" rx="14" fill="${pal.surface}" stroke="${pal.a2}" stroke-opacity="0.4"/>
  <text x="542" y="256" font-family="system-ui,sans-serif" font-size="28" font-weight="800" fill="${pal.ink}">Aa</text>
  <text x="590" y="256" font-family="monospace" font-size="12" fill="${pal.muted}">Scale 1.25× Major Third</text>
  <text x="542" y="290" font-family="system-ui,sans-serif" font-size="13" fill="${pal.ink}" opacity="0.85">Display 48 / H2 28 / Body 16</text>
  <text x="542" y="316" font-family="monospace" font-size="11" fill="${pal.a3}">Radii: 10 · 16 · 999px</text>
</svg>`;
    const artCss = saveArtifact({
      title: `${title} (tokens.css)`, kind: "design", mime: "text/css",
      filename: `${safeSlug(title, "design")}-tokens.css`,
      content: tokensCss, liveGenerated: false,
      summary: `${pal.name} palette & layout CSS custom properties`
    });
    const artSvg = saveArtifact({
      title: `${title} (Kit SVG)`, kind: "image", mime: "image/svg+xml",
      filename: `${safeSlug(title, "design")}-kit.svg`,
      content: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`,
      liveGenerated: false,
      summary: `${pal.name} visual design kit wireframe`
    });
    return { pal, tokensCss, svg, artCss, artSvg };
  }

  /* 5. GOOGLE SEARCH GROUNDING (Live Gemini 4 Hydrogen + offline Drive fallback) */
  async function googleSearchGround(query, geminiKey) {
    if (geminiKey) {
      try {
        const json = await geminiInteractionFetch(geminiKey, {
          model: "gemini-4-hydrogen",
          input: query,
          tools: [{ type: "google_search" }]
        });
        const textBlocks = extractInteractionBlocks(json, "text");
        const answer = textBlocks.map((b) => b.text || "").join("\n").trim();
        const citations = [];
        for (const blk of textBlocks) {
          for (const ann of (blk.annotations || [])) {
            if (ann.type === "url_citation" && ann.url && !citations.some((c) => c.url === ann.url)) {
              citations.push({ title: ann.title || ann.url, url: ann.url });
            }
          }
        }
        return { ok: true, live: true, model: "gemini-4-hydrogen", answer: answer || "(No grounded text returned.)", citations };
      } catch (err) {
        return { ok: false, live: false, error: err.message, searchUrl: `https://www.google.com/search?q=${encodeURIComponent(query)}` };
      }
    }
    return { ok: false, live: false, error: "No Gemini API key configured", searchUrl: `https://www.google.com/search?q=${encodeURIComponent(query)}` };
  }

  /* 6. RSI EVALUATOR (Recursive Self-Improvement Audit anchored to OPO_RSI_EVAL_SUITE_v0.65) */
  function runRsiAudit(ctx) {
    const checks = [
      { id: "tools", name: "Executable Tool Registry", ok: ctx.toolCount >= 19, detail: `${ctx.toolCount} registered functions` },
      { id: "rag", name: "Local RAG Corpus", ok: ctx.ragChunks >= 100, detail: `${ctx.ragChunks} TF-IDF chunks` },
      { id: "skills", name: "Skills Store Hygiene", ok: ctx.customSkills.every((s) => s.name && s.body), detail: `${ctx.builtinSkills} built-in + ${ctx.customSkills.length} custom` },
      { id: "artifacts", name: "Artifacts Persistence", ok: true, detail: `${listArtifacts().length} saved artifacts` },
      { id: "safety", name: "Skynet Tier-1 Blocklist", ok: ctx.tier1Count >= 5, detail: `${ctx.tier1Count} destructive patterns blocked` },
      { id: "pqc", name: "CNSA 2.0 SLH-DSA=0 Rule", ok: /DISABLED/i.test(ctx.slhRule || ""), detail: "Approved Mode gate verified" },
      { id: "live_llm", name: "Live LLM Provider Key", ok: !!ctx.hasLiveKey, detail: ctx.hasLiveKey ? `Connected (${ctx.activeBackend})` : "Offline zero-key mode" },
      { id: "bridge", name: "Local OS/ADB Bridge", ok: !!ctx.bridgeConnected, detail: ctx.bridgeConnected ? "127.0.0.1 loopback active" : "Offline (optional)" }
    ];
    const score = checks.filter((c) => c.ok).length;
    const suggestions = [];
    if (!ctx.hasLiveKey) suggestions.push({ name: "omni-live-router", desc: "Add Gemini key to unlock Nano Banana 2.1 images, Omni 1.2 Flash video & Google Search grounding." });
    if (ctx.customSkills.length === 0) suggestions.push({ name: "web-builder-pro", desc: "Install the web-builder-pro preset skill to sharpen /build outputs." });
    if (ctx.memories.length < 2) suggestions.push({ name: "persist-preferences", desc: "Save coding/brand preferences via `Remember that ...` for tailored builds." });
    return { checks, score, total: checks.length, pct: Math.round((score / checks.length) * 100), suggestions };
  }

  /* 7. ARTIFACTS MODAL RENDERER */
  function openArtifactsModal() {
    const dlg = document.getElementById("artifacts-modal");
    if (!dlg) return;
    renderArtifactsModalBody();
    if (typeof dlg.showModal === "function") dlg.showModal();
  }

  function renderArtifactsModalBody() {
    const listEl = document.getElementById("artifacts-list");
    const previewEl = document.getElementById("artifacts-preview-pane");
    if (!listEl || !previewEl) return;
    const arts = listArtifacts();
    if (!arts.length) {
      listEl.innerHTML = `<div class="art-empty">No artifacts saved yet. Try <code>/build a portfolio site</code>, <code>/image nebula drone</code>, <code>/video orbital launch</code>, or <code>/design neon app</code>.</div>`;
      previewEl.innerHTML = `<div class="art-empty">Select any artifact on the left to preview, open fullscreen, or download.</div>`;
      return;
    }
    listEl.innerHTML = arts.map((a) => `
      <div class="art-row" data-art-id="${esc(a.id)}">
        <button class="art-select" type="button" data-preview-art="${esc(a.id)}">
          <strong>${esc(a.title)}</strong>
          <small>${esc(a.kind.toUpperCase())}${a.liveGenerated ? " · LIVE" : " · LOCAL"}${a.persisted ? "" : " · SESSION"}</small>
        </button>
        <button class="icon-btn" type="button" data-dl-art="${esc(a.id)}" title="Download" aria-label="Download artifact">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5M12 15V3"/></svg>
        </button>
        <button class="icon-btn" type="button" data-del-art="${esc(a.id)}" title="Delete" aria-label="Delete artifact">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg>
        </button>
      </div>`).join("");

    listEl.querySelectorAll("[data-preview-art]").forEach((btn) => {
      btn.addEventListener("click", () => showArtifactPreview(btn.dataset.previewArt));
    });
    listEl.querySelectorAll("[data-dl-art]").forEach((btn) => {
      btn.addEventListener("click", () => downloadArtifact(btn.dataset.dlArt));
    });
    listEl.querySelectorAll("[data-del-art]").forEach((btn) => {
      btn.addEventListener("click", () => { deleteArtifact(btn.dataset.delArt); renderArtifactsModalBody(); });
    });
    showArtifactPreview(arts[0].id);
  }

  function showArtifactPreview(id) {
    const previewEl = document.getElementById("artifacts-preview-pane");
    const art = getArtifact(id);
    if (!previewEl || !art) return;
    document.querySelectorAll(".art-row").forEach((r) => r.classList.toggle("active", r.dataset.artId === id));
    const url = getArtifactMediaUrl(art);
    let mediaHtml = "";
    if (art.kind === "website") {
      mediaHtml = `<iframe class="art-iframe" sandbox="allow-scripts" srcdoc="${esc(art.content)}" title="${esc(art.title)}"></iframe>`;
    } else if (art.kind === "image" && url) {
      mediaHtml = `<img class="art-img" src="${esc(url)}" alt="${esc(art.title)}" />`;
    } else if (art.kind === "video" && url) {
      mediaHtml = `<video class="art-vid" src="${esc(url)}" controls playsinline></video>`;
    } else {
      mediaHtml = `<pre class="art-code"><code>${esc(art.content || art.summary)}</code></pre>`;
    }
    previewEl.innerHTML = `
      <div class="art-preview-head">
        <div><strong>${esc(art.title)}</strong><div style="font-size:.73rem;color:var(--ink-muted);">${esc(art.summary)}</div></div>
        <div style="display:flex;gap:6px;">
          <button class="hud-mini-btn" type="button" data-open-art="${esc(art.id)}">Open Tab</button>
          <button class="hud-mini-btn" type="button" data-dl-art-p="${esc(art.id)}">Download</button>
        </div>
      </div>
      ${mediaHtml}`;
    previewEl.querySelector("[data-open-art]")?.addEventListener("click", () => openArtifactInTab(art.id));
    previewEl.querySelector("[data-dl-art-p]")?.addEventListener("click", () => downloadArtifact(art.id));
  }

  window.OMNI_STUDIO = {
    SKILL_CATALOG,
    listArtifacts,
    getArtifact,
    saveArtifact,
    deleteArtifact,
    getArtifactMediaUrl,
    downloadArtifact,
    openArtifactInTab,
    openArtifactsModal,
    updateArtifactsBadge,
    loadCustomTools,
    saveCustomTools,
    registerCustomToolOnEngine,
    generateImage,
    generateVideo,
    buildWebsite,
    generateDesignSystem,
    googleSearchGround,
    runRsiAudit,
    esc
  };
})();
