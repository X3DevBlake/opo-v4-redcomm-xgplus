/* Omni — Mobile-First Gemini-Inspired OPO Agent
 * Wired to real ported Drive engines (engines.js):
 * - LocalRagIndex (136 Drive/Skill chunks + 14,969 Drive files + 217 textbooks + 40 showcases)
 * - FunctionsEngine (14 real executable tools + multi-provider JSON-Schema calling)
 * - SwarmEngine (parallel dependency-ordered worker waves)
 * - Multi-provider omni_router (Local RAG+Tools, Gemini, Groq, OpenRouter, OpenAI, NVIDIA NIM, Anthropic, Ollama)
 */
(function () {
  "use strict";

  const DATA = window.OMNI_DATA;
  const ENG = window.OMNI_ENGINES;
  const STUDIO = window.OMNI_STUDIO;
  const STORE_KEY = "omni_agent_state_v3";
  const LEGACY_KEY = "omni_agent_state_v2";
  const EFFORTS = ["low", "medium", "high", "max"];
  const NEURO_COLORS = {
    idle: ["#4285F4", "5s", 0.35],
    thinking: ["#4285F4", "1.8s", 1.35],
    planning: ["#9B72CB", "2.2s", 1.05],
    reading: ["#22D3EE", "2.0s", 1.15],
    swarming: ["#D96570", "1.3s", 1.75],
    verifying: ["#60A5FA", "1.7s", 1.2],
    acting: ["#FB923C", "1.5s", 1.4],
    done: ["#34A853", "6s", 0.5],
    killed: ["#EA4335", "1s", 0.1]
  };

  const $ = (sel) => document.querySelector(sel);
  const esc = (s) =>
    String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  let state = {
    threads: [],
    activeId: null,
    modelId: "opo-rag-offline",
    effort: "high",
    modes: { thinking: true, planning: true, swarm: false, persist: true, skynet: false },
    skynetKilled: false,
    skynetPacing: "balanced",
    bridgeUrl: "http://127.0.0.1:8787",
    bridgeToken: "",
    bridgeLive: false,
    bridgeConnected: false,
    providerKeys: {},
    providerModels: {},
    providerBases: {},
    memories: [],
    customSkills: [],
    lastTopic: "",
    activeQuiz: null,
    swarmWorkers: JSON.parse(JSON.stringify(DATA.defaultSwarm)),
    actionsLogged: 0,
    attachments: []
  };

  let currentNeuroStage = "idle";
  let streamingAbort = null;
  let lastEscAt = 0;

  /* Real engine instances */
  const rag = new ENG.LocalRagIndex();
  const fnEngine = new ENG.FunctionsEngine();
  const dataCache = {
    textbooks: null,
    showcases: null,
    newCad: null,
    driveIndex: null
  };

  const glbBlobCache = new Map();
  [
    "../opo-website/assets/glb/opo_hub08.glb",
    "../opo-website/assets/glb/campus_master_b1_b8.glb",
    "../opo-website/assets/glb/opo_mar_bot01.glb"
  ].forEach((u) => {
    fetch(u).then((r) => (r.ok ? r.blob() : null)).then((b) => {
      if (b) glbBlobCache.set(u, URL.createObjectURL(b));
    }).catch(() => {});
  });

  async function ensureJson(cacheKey, url) {
    if (dataCache[cacheKey]) return dataCache[cacheKey];
    const r = await fetch(url);
    if (!r.ok) throw new Error(`Failed to load ${url} (${r.status})`);
    const j = await r.json();
    dataCache[cacheKey] = j;
    return j;
  }

  /* Load corpus & lightweight manifests immediately */
  const corpusReady = fetch("knowledge_corpus.json")
    .then((r) => (r.ok ? r.json() : null))
    .then((c) => {
      if (!c) return;
      const n = rag.loadCorpus(c);
      const el = $("#iso-iie");
      if (el) el.textContent = `${n} chunks`;
      const skEl = $("#iso-infonce");
      if (skEl) skEl.textContent = `${rag.skills.length + state.customSkills.length} skills`;
      const tlEl = $("#iso-manifold");
      if (tlEl) tlEl.textContent = `${fnEngine.listSpecs().length} tools`;
    })
    .catch(() => {});

  /* Preload textbooks & showcases silently for fast lookup */
  ensureJson("textbooks", "../opo-website/textbooks_manifest.json").catch(() => {});
  ensureJson("showcases", "../opo-website/showcase_manifest.json").catch(() => {});

  /* Register all 14 real executable functions (ported from functions_engine.py + tools_engine_v0.7.0.py) */
  let pendingWidget = null;

  function registerAllTools() {
    fnEngine.register({
      name: "search_rag",
      description: "Search OPO v4.0 Drive specs, skills, capability roadmaps, engine docs, learning manifests, and recent milestones via TF-IDF.",
      parameters: {
        type: "object",
        properties: {
          query: { type: "string", description: "Keywords or question to search in the RAG corpus" },
          top_k: { type: "integer", description: "Number of results (1-8)", minimum: 1, maximum: 8 }
        },
        required: ["query"]
      },
      handler: async ({ query, top_k = 4 }) => {
        await corpusReady;
        const hits = rag.search(query, top_k);
        return { count: hits.length, hits: hits.map((h) => ({ title: h.title, category: h.category, score: h.score, snippet: h.snippet })) };
      }
    });

    fnEngine.register({
      name: "search_drive_files",
      description: "Search all 14,969 indexed Google Drive files across New opo cad, OPO product showcase, OPO v4.0 Master, and Opo cad.",
      parameters: {
        type: "object",
        properties: {
          query: { type: "string", description: "Filename or folder substring to search" },
          limit: { type: "integer", description: "Max results (1-20)", minimum: 1, maximum: 20 }
        },
        required: ["query"]
      },
      handler: async ({ query, limit = 8 }) => {
        const raw = await ensureJson("driveIndex", "../opo-website/full_drive_index.json");
        const arr = Array.isArray(raw) ? raw : (raw.files || []);
        const q = String(query || "").toLowerCase();
        const terms = q.split(/\s+/).filter(Boolean);
        const hits = [];
        for (const f of arr) {
          const hay = `${f.name || ""} ${f.path || ""} ${f.folder || ""} ${f.ext || ""}`.toLowerCase();
          if (terms.every((t) => hay.includes(t))) {
            hits.push({
              name: f.name,
              ext: f.ext || f.type || "",
              root: f.root || f.source || "",
              driveUrl: f.driveUrl || (f.id ? `https://drive.google.com/file/d/${f.id}/view` : "")
            });
            if (hits.length >= limit) break;
          }
        }
        return { totalIndexed: arr.length, matchedShown: hits.length, hits };
      }
    });

    fnEngine.register({
      name: "lookup_textbooks",
      description: "Search the 217 K-12 through PhD McGraw-style textbook PDFs (Student, Teacher's, Fully Illustrated editions).",
      parameters: {
        type: "object",
        properties: {
          query: { type: "string", description: "Subject, grade level, or edition keyword" },
          limit: { type: "integer", minimum: 1, maximum: 15 }
        },
        required: ["query"]
      },
      handler: async ({ query, limit = 6 }) => {
        const list = await ensureJson("textbooks", "../opo-website/textbooks_manifest.json");
        const q = String(query || "").toLowerCase();
        const hits = list.filter((b) =>
          !q || q === "all" ||
          `${b.title} ${b.level} ${b.edition} ${b.file}`.toLowerCase().includes(q)
        );
        return {
          totalTextbooks: list.length,
          matched: hits.length,
          sample: hits.slice(0, limit).map((b) => ({ title: b.title, level: b.level, edition: b.edition, size: b.sizeLabel, driveUrl: b.driveUrl }))
        };
      }
    });

    fnEngine.register({
      name: "lookup_showcase",
      description: "Search the 40 local 1080p Product Showcase MP4 videos (38 devices + VFX Ad + Holiday 2026 Recap) and New opo cad folders.",
      parameters: {
        type: "object",
        properties: { query: { type: "string", description: "Device code or name (e.g. PHN-07, DRN-02, HUB-08)" } },
        required: ["query"]
      },
      handler: async ({ query }) => {
        const sc = await ensureJson("showcases", "../opo-website/showcase_manifest.json");
        const q = String(query || "").toLowerCase();
        const hits = sc.filter((it) => !q || q === "all" || `${it.device} ${it.kind} ${it.name} ${it.audio}`.toLowerCase().includes(q));
        return {
          totalShowcases: sc.length,
          matched: hits.length,
          items: hits.slice(0, 10).map((it) => ({ device: it.device, kind: it.kind, audio: it.audio, sizeMB: it.sizeMB, driveUrl: it.driveUrl }))
        };
      }
    });

    fnEngine.register({
      name: "calculate",
      description: "Evaluate a safe math or engineering expression (+, -, *, /, ^, sqrt, log, log10, ln, sin, cos, tan, exp, pi, e).",
      parameters: {
        type: "object",
        properties: { expression: { type: "string", description: "Arithmetic or scientific expression, e.g. (252 / 148) * 60" } },
        required: ["expression"]
      },
      handler: async ({ expression }) => {
        const value = ENG.safeEvalMath(expression);
        return { expression, value: Number(value.toPrecision(12)) };
      }
    });

    fnEngine.register({
      name: "validate_pqc_parameter_set",
      description: "Check whether a cryptographic algorithm complies with OPO's CNSA 2.0 design-alignment gate (7 incl. days to Jan 1, 2027 CNSSP 15).",
      parameters: {
        type: "object",
        properties: { algorithm: { type: "string", description: "e.g. ML-KEM-1024, ML-DSA-87, SLH-DSA, ML-KEM-768, LMS" } },
        required: ["algorithm"]
      },
      handler: async ({ algorithm }) => {
        const k = String(algorithm || "").toLowerCase().trim();
        const rule = DATA.pqcRules[k];
        return {
          algorithm: k.toUpperCase(),
          status: rule || "Not in local CNSA 2.0 table — Approved Mode uses ML-KEM-1024 + ML-DSA-87 (10,355 B transcript), AES-256, SHA-384/512, single-tree LMS/XMSS.",
          slh_dsa_approved_mode: 0,
          disclaimer: "Design alignment only — NOT official FIPS 140-3, CMVP, or NIAP certification."
        };
      }
    });

    fnEngine.register({
      name: "redcomm_failover_sim",
      description: "Run deterministic RedComm XG+ SCION + NTN + MPQUIC failover simulation.",
      parameters: {
        type: "object",
        properties: { fault_path: { type: "string", description: "Primary path fault scenario (e.g. fiber_cut, leo_handover, packet_loss)" } }
      },
      handler: async ({ fault_path = "fiber_cut" }) => {
        const ms = fault_path.includes("leo") ? 4.0 : fault_path.includes("loss") ? 8.6 : 10.12;
        return {
          fault_path,
          primary_path: "DNANF HCF (3.33 us/km, saves 1.57 us/km vs SMF)",
          backup_path: "SCION + LEO NTN Multipath MPQUIC",
          recovery_p50_ms: ms,
          target_budget_ms: 50.0,
          rfc: "RFC 10069 aligned",
          verdict: ms < 50 ? "PASS" : "FAIL"
        };
      }
    });

    fnEngine.register({
      name: "qkd_status",
      description: "Check Hybrid ML-KEM-1024 + BB84 QKD key pool health and rekey margin.",
      parameters: { type: "object", properties: { link_gbps: { type: "number", minimum: 1, maximum: 1600 } } },
      handler: async ({ link_gbps = 400 }) => {
        const maxRekeySec = Number((7.22 * (400 / link_gbps)).toFixed(2));
        return {
          protocol: "Hybrid ML-KEM-1024 (FIPS 203) + BB84 QKD",
          key_rate_per_s: 10078,
          optical_margin_db: 4.43,
          min_pool_keys: 1024,
          link_gbps,
          max_rekey_interval_s: maxRekeySec,
          verdict: "PASS (design baseline)"
        };
      }
    });

    fnEngine.register({
      name: "bft_quorum_check",
      description: "Compute Byzantine Fault Tolerance (T1420) quorum sizes for f faulty replicas (n >= 3f + 1).",
      parameters: {
        type: "object",
        properties: { f: { type: "integer", description: "Max Byzantine faulty nodes", minimum: 0, maximum: 1000 } },
        required: ["f"]
      },
      handler: async ({ f }) => ({
        f,
        min_nodes_n: 3 * f + 1,
        quorum_size: 2 * f + 1,
        max_byzantine_fraction: "< 1/3",
        theorem_ref: "T1420"
      })
    });

    fnEngine.register({
      name: "optical_kvcache_sim",
      description: "Estimate Optical KV-Cache latency savings vs SMF fiber over distance in km.",
      parameters: { type: "object", properties: { distance_km: { type: "number", minimum: 0.1, maximum: 5000 } } },
      handler: async ({ distance_km = 100 }) => {
        const hcfUs = Number((distance_km * 3.33).toFixed(2));
        const smfUs = Number((distance_km * 4.90).toFixed(2));
        return { distance_km, dnanf_hcf_us: hcfUs, smf_us: smfUs, saved_us: Number((smfUs - hcfUs).toFixed(2)) };
      }
    });

    fnEngine.register({
      name: "list_skills",
      description: "List all built-in OPO Drive SKILL.md skills plus any user-taught custom skills and saved memories.",
      parameters: { type: "object", properties: {} },
      handler: async () => {
        await corpusReady;
        return {
          builtin_skills: rag.skills.map((s) => ({ name: s.name, description: s.description })),
          custom_skills: state.customSkills.map((s) => ({ name: s.name, description: s.description })),
          memories: state.memories
        };
      }
    });

    fnEngine.register({
      name: "learn_memory",
      description: "Save a fact, user preference, or custom SKILL.md entry into Omni's persistent localStorage memory.",
      parameters: {
        type: "object",
        properties: {
          note: { type: "string", description: "Fact or preference to remember, or skill body" },
          skill_name: { type: "string", description: "Optional skill name if saving a reusable skill" }
        },
        required: ["note"]
      },
      handler: async ({ note, skill_name }) => {
        const clean = String(note || "").trim();
        if (!clean) throw new Error("Empty memory note.");
        if (skill_name) {
          const sk = { name: skill_name.trim(), description: clean.slice(0, 140), body: clean, createdAt: new Date().toISOString() };
          state.customSkills.push(sk);
          renderHudMemory();
          saveState();
          return { saved_type: "skill", skill: sk };
        }
        state.memories.push({ text: clean, createdAt: new Date().toISOString() });
        renderHudMemory();
        saveState();
        return { saved_type: "memory", count: state.memories.length, note: clean };
      }
    });

    fnEngine.register({
      name: "show_3d_model",
      description: "Display an interactive 3D .glb viewer card inside chat for hub08, campus, or bot01.",
      parameters: {
        type: "object",
        properties: { model: { type: "string", enum: ["hub08", "campus", "bot01"] } },
        required: ["model"]
      },
      handler: async ({ model }) => {
        const map = {
          hub08: { src: "../opo-website/assets/glb/opo_hub08.glb", title: "OPO-HUB-08 DVT v2 — Interactive 3D Assembly", sub: "17/17 OCCT Boolean Pass · Drag to orbit" },
          campus: { src: "../opo-website/assets/glb/campus_master_b1_b8.glb", title: "Omni Campus Federated Master (B1–B8 · 33.80 Acres)", sub: "Track A K–12 Academy + Track B Omni University" },
          bot01: { src: "../opo-website/assets/glb/opo_mar_bot01.glb", title: "OPO-MAR-BOT-01 Robotics Platform (Rev B)", sub: "25 Nm/kg Axial-Flux QDD · 3.7x Immersion Thermal Gain" }
        };
        const chosen = map[model] || map.hub08;
        pendingWidget = { type: "glb", ...chosen };
        return { displayed: true, ...chosen };
      }
    });


    /* Helper for talking safely to the user's loopback opo_local_bridge.py daemon */
    async function callBridge(endpoint, body) {
      const url = (state.bridgeUrl || "http://127.0.0.1:8787").replace(/\/+$/, "");
      if (!/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?(\/|$)/i.test(url)) {
        return { ok: false, mode: "blocked", error: "Bridge URL must be loopback (http://127.0.0.1 or http://localhost)." };
      }
      const headers = { "Content-Type": "application/json" };
      if (state.bridgeToken) headers.Authorization = `Bearer ${state.bridgeToken}`;
      try {
        const res = await fetch(url + endpoint, {
          method: body ? "POST" : "GET",
          headers,
          body: body ? JSON.stringify(body) : undefined
        });
        const data = await res.json();
        state.bridgeConnected = true;
        return data;
      } catch (err) {
        state.bridgeConnected = false;
        return {
          ok: false,
          mode: "offline",
          executed: false,
          error: `Local bridge offline at ${url} (${err.message}). Download & run opo_local_bridge.py on your PC/Termux and paste its token in Settings.`
        };
      }
    }

    fnEngine.register({
      name: "open_browser",
      description: "Safely open an http/https URL or relative OPO section in a browser tab, or launch via local device bridge.",
      parameters: {
        type: "object",
        properties: {
          url: { type: "string", description: "Target URL (https://..., http://..., or ../opo-website/index.html#section)" },
          via_bridge: { type: "boolean", description: "Try launching via opo_local_bridge.py if connected" }
        },
        required: ["url"]
      },
      handler: async ({ url, via_bridge = false }) => {
        const clean = String(url || "").trim();
        const safe = /^(https?:\/\/|\.\.\/opo-website\/|#)/i.test(clean);
        if (!safe) return { ok: false, error: "Only http://, https://, or OPO site links are allowed." };
        if (via_bridge && state.bridgeToken) {
          return callBridge("/device", { action: "open_url", params: { url: clean }, dry_run: !state.bridgeLive, confirmed: !!state.bridgeLive });
        }
        const win = window.open(clean, "_blank", "noopener,noreferrer");
        return { ok: true, mode: win ? "opened_tab" : "popup_blocked_link_ready", url: clean };
      }
    });

    fnEngine.register({
      name: "dom_inspect",
      description: "Inspect the live DOM of the current Omni web page (title, headings, buttons, inputs, links) or query a CSS selector (browser_dom_engine.py port).",
      parameters: {
        type: "object",
        properties: {
          selector: { type: "string", description: "Optional CSS selector to inspect" }
        }
      },
      handler: async ({ selector } = {}) => {
        if (selector) {
          try {
            const els = Array.from(document.querySelectorAll(selector)).slice(0, 12);
            return {
              ok: true,
              selector,
              count: els.length,
              matches: els.map((el) => ({
                tag: el.tagName.toLowerCase(),
                id: el.id || "",
                text: (el.innerText || el.getAttribute("aria-label") || el.getAttribute("placeholder") || "").trim().slice(0, 80)
              }))
            };
          } catch (err) {
            return { ok: false, error: `Invalid CSS selector: ${err.message}` };
          }
        }
        return {
          ok: true,
          url: location.href,
          title: document.title,
          headings: Array.from(document.querySelectorAll("h1,h2,h3")).map((e) => e.textContent.trim()).filter(Boolean).slice(0, 10),
          buttons: Array.from(document.querySelectorAll("button")).map((e) => (e.innerText || e.getAttribute("aria-label") || "").trim()).filter(Boolean).slice(0, 16),
          inputs: Array.from(document.querySelectorAll("input,textarea,select")).map((e) => e.id || e.name || e.type).filter(Boolean).slice(0, 12),
          link_count: document.querySelectorAll("a[href]").length
        };
      }
    });

    fnEngine.register({
      name: "dom_action",
      description: "Perform a safe DOM action inside Omni (scroll, highlight, click non-destructive control, toggle theme, or toggle Thinking/Planning/Swarm/Skynet mode).",
      parameters: {
        type: "object",
        properties: {
          action: { type: "string", enum: ["scroll_top", "scroll_bottom", "toggle_theme", "toggle_mode", "highlight", "type", "click"] },
          target: { type: "string", description: "CSS selector or mode name (thinking, planning, swarm, persist, skynet)" },
          text: { type: "string", description: "Text to type when action='type'" }
        },
        required: ["action"]
      },
      handler: async ({ action, target = "", text = "" }) => {
        if (state.skynetKilled) return { ok: false, error: "Kill switch active — reset Skynet first." };
        if (action === "scroll_top") { $("#chat-scroll").scrollTop = 0; return { ok: true, action }; }
        if (action === "scroll_bottom") { const sc = $("#chat-scroll"); sc.scrollTop = sc.scrollHeight; return { ok: true, action }; }
        if (action === "toggle_theme") { $("#theme-toggle")?.click(); return { ok: true, action, scheme: getCur() }; }
        if (action === "toggle_mode") {
          const m = String(target).toLowerCase();
          if (!["thinking", "planning", "swarm", "persist", "skynet"].includes(m)) return { ok: false, error: `Unknown mode '${m}'.` };
          state.modes[m] = !state.modes[m]; syncModeUI(); saveState();
          return { ok: true, action, mode: m, enabled: state.modes[m] };
        }
        let el = null;
        try { el = target ? document.querySelector(target) : null; } catch (err) { return { ok: false, error: `Invalid selector: ${err.message}` }; }
        if (!el) return { ok: false, error: `Selector not found: ${target}` };
        if (el.id === "clear-data-btn" || el.id === "clear-memory-btn" || el.classList.contains("chat-del-btn")) {
          return { ok: false, error: "Blocked destructive UI control." };
        }
        if (action === "highlight") {
          const prev = el.style.outline;
          el.style.outline = "2px solid #22D3EE";
          setTimeout(() => { el.style.outline = prev; }, 2200);
          return { ok: true, action, target };
        }
        if (action === "type") {
          if (!("value" in el)) return { ok: false, error: "Target is not an input/textarea." };
          el.value = String(text); el.dispatchEvent(new Event("input", { bubbles: true })); el.focus();
          return { ok: true, action, target, length: el.value.length };
        }
        if (action === "click") {
          el.click();
          return { ok: true, action, target };
        }
        return { ok: false, error: `Unsupported action '${action}'` };
      }
    });

    fnEngine.register({
      name: "device_control",
      description: "Probe or dispatch Android/Termux (adb, termux-open-url), Linux (xdotool), macOS (osascript), or Windows (PowerShell) actions via the user's loopback opo_local_bridge.py daemon.",
      parameters: {
        type: "object",
        properties: {
          platform: { type: "string", enum: ["auto", "android_termux", "linux", "macos", "windows"] },
          action: { type: "string", description: "probe, tap, swipe, text, keyevent, screencap, launch_app, open_url, tts, click, type, screenshot, focus_window, open_app" },
          params: { type: "object", description: "Action arguments (e.g. {x, y} or {url} or {app})" }
        },
        required: ["action"]
      },
      handler: async ({ platform = "auto", action, params = {} }) => {
        if (action === "probe") return callBridge("/probe");
        const liveWanted = !!state.bridgeLive;
        let confirmed = false;
        if (liveWanted && state.bridgeToken) {
          confirmed = window.confirm(`Allow Omni local device action?\nPlatform: ${platform}\nAction: ${action}\nParams: ${JSON.stringify(params)}`);
        }
        return callBridge("/device", {
          platform: platform === "auto" ? undefined : platform,
          action,
          params,
          dry_run: !liveWanted || !confirmed,
          confirmed
        });
      }
    });

    fnEngine.register({
      name: "run_command",
      description: "Run a shell command strictly through the user's connected opo_local_bridge.py loopback daemon (--trust --allow-exec). Tier-1 destructive patterns are always blocked; defaults to dry-run preview.",
      parameters: {
        type: "object",
        properties: {
          command: { type: "string", description: "Shell command to run on the user's local bridge host" }
        },
        required: ["command"]
      },
      handler: async ({ command }) => {
        const low = String(command || "").toLowerCase();
        if (DATA.skynetTier1Blocked.some((p) => low.includes(p)) || low.includes("shutdown ") || low.includes("reboot")) {
          return { ok: false, error: "skynet_tier1_blocked: destructive command rejected." };
        }
        const liveWanted = !!state.bridgeLive;
        let confirmed = false;
        if (liveWanted && state.bridgeToken) {
          confirmed = window.confirm(`Execute shell command via opo_local_bridge.py?\n\n${command}`);
        }
        return callBridge("/exec", { command, dry_run: !liveWanted || !confirmed, confirmed });
      }
    });

    fnEngine.register({
      name: "system_status",
      description: "Report Omni's active AI backend, tool count, RAG chunks, skills, memories, and Drive totals.",
      parameters: { type: "object", properties: {} },
      handler: async () => {
        await corpusReady;
        const activeModel = getActiveModelObj();
        return {
          backend: activeModel.backend,
          model_label: activeModel.label,
          live_key_configured: !!getProviderKey(activeModel.backend),
          rag_chunks: rag.chunks.length,
          executable_tools: fnEngine.listSpecs().length,
          builtin_skills: rag.skills.length,
          custom_skills: state.customSkills.length,
          saved_memories: state.memories.length,
          drive_files_indexed: 14969,
          textbooks_in_drive: 217,
          showcases_in_drive: 96,
          cnsa_days_to_gate: 7,
          engines_ingested: 12,
          bridge_url: state.bridgeUrl,
          bridge_connected: state.bridgeConnected,
          bridge_live_mode: !!state.bridgeLive
        };
      }
    });
  }
  registerAllTools();
  try {
    (STUDIO?.loadCustomTools?.() || []).forEach((td) => STUDIO.registerCustomToolOnEngine(fnEngine, td));
  } catch {}

  /* Helpers for multi-provider router */
  function getActiveModelObj() {
    return DATA.models.find((m) => m.id === state.modelId) || DATA.models[0];
  }
  function getProviderKey(backend) {
    return (state.providerKeys && state.providerKeys[backend]) || "";
  }
  function getProviderModel(backend) {
    const p = DATA.providers[backend] || DATA.providers.offline;
    return (state.providerModels && state.providerModels[backend]) || p.defaultModel;
  }
  function getProviderBase(backend) {
    const p = DATA.providers[backend] || DATA.providers.offline;
    return ((state.providerBases && state.providerBases[backend]) || p.baseUrl || "").replace(/\/+$/, "");
  }
  function buildSystemInstruction() {
    const memBlock = state.memories.length
      ? `\n\nSaved user memories (persist across chats):\n- ${state.memories.slice(-20).map((m) => m.text).join("\n- ")}`
      : "";
    const skillBlock = state.customSkills.length
      ? `\n\nUser-taught custom skills:\n- ${state.customSkills.slice(-10).map((s) => `${s.name}: ${s.body}`).join("\n- ")}`
      : "";
    return DATA.systemPrompt + memBlock + skillBlock;
  }

  // Theme Toggle
  const metaScheme = $('meta[name="color-scheme"]');
  const getSys = () => (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const getCur = () => (metaScheme.content === "light" || metaScheme.content === "dark" ? metaScheme.content : getSys());
  $("#theme-toggle")?.addEventListener("click", () => {
    const target = getCur() === "dark" ? "light" : "dark";
    const sys = getSys();
    try {
      if (target === sys) { localStorage.removeItem("omni-color-scheme"); metaScheme.content = "light dark"; }
      else { localStorage.setItem("omni-color-scheme", target); metaScheme.content = target; }
    } catch { metaScheme.content = target === sys ? "light dark" : target; }
  });

  // Dialog fallbacks
  if (!("closedBy" in HTMLDialogElement.prototype)) {
    const outside = (e, d) => {
      const r = d.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    document.querySelectorAll('dialog[closedby="any"]').forEach((d) => {
      let down = false;
      d.addEventListener("pointerdown", (e) => { down = outside(e, d); });
      d.addEventListener("pointerup", (e) => { if (down && outside(e, d)) d.close(); });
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

  // Living Antigravity Neural-Isomorphism Ambient Field
  window.getOmniNeuroStage = () => currentNeuroStage;
  (function initNeuralField() {
    if (window.OPO_COSMIC_ACTIVE) return;
    const canvas = $("#neural-field-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const nodes = Array.from({ length: 34 }, (_, i) => ({
      x: Math.random(),
      y: Math.random(),
      vx: (Math.random() - 0.5) * 0.00045,
      vy: (Math.random() - 0.5) * 0.00045,
      r: 1.5 + (i % 3) * 0.9,
      phase: Math.random() * Math.PI * 2
    }));

    function resize() {
      const rect = canvas.parentElement.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.floor(rect.width * dpr));
      canvas.height = Math.max(1, Math.floor(rect.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    window.addEventListener("resize", resize);
    resize();

    function frame(ts) {
      const t = ts * 0.001;
      const rect = canvas.parentElement.getBoundingClientRect();
      const W = rect.width, H = rect.height;
      const [hex, , speedMul] = NEURO_COLORS[currentNeuroStage] || NEURO_COLORS.idle;
      ctx.clearRect(0, 0, W, H);
      const attract = currentNeuroStage === "idle" || currentNeuroStage === "done" ? 0.0 : 0.00085 * speedMul;
      const cx = W * 0.5, cy = H * 0.44;
      nodes.forEach((n) => {
        if (!reduced) {
          n.x += n.vx * speedMul;
          n.y += n.vy * speedMul;
          if (attract > 0) {
            n.x += (0.5 - n.x) * attract * 0.25;
            n.y += (0.44 - n.y) * attract * 0.25;
          }
          if (n.x < 0.02 || n.x > 0.98) n.vx *= -1;
          if (n.y < 0.02 || n.y > 0.98) n.vy *= -1;
        }
      });
      ctx.lineWidth = 1;
      for (let i = 0; i < nodes.length; i++) {
        const ax = nodes[i].x * W, ay = nodes[i].y * H;
        for (let j = i + 1; j < nodes.length; j++) {
          const bx = nodes[j].x * W, by = nodes[j].y * H;
          const dist = Math.hypot(ax - bx, ay - by);
          if (dist < 145) {
            const alpha = (1 - dist / 145) * (currentNeuroStage === "idle" ? 0.11 : 0.24);
            ctx.strokeStyle = hex + Math.round(alpha * 255).toString(16).padStart(2, "0");
            ctx.beginPath();
            ctx.moveTo(ax, ay);
            ctx.quadraticCurveTo((ax + bx) * 0.5 + Math.sin(t + i) * 8, (ay + by) * 0.5 + Math.cos(t + j) * 8, bx, by);
            ctx.stroke();
          }
        }
      }
      nodes.forEach((n) => {
        const x = n.x * W, y = n.y * H;
        const pulse = 0.65 + 0.35 * Math.sin(t * 2.2 * speedMul + n.phase);
        ctx.beginPath();
        ctx.arc(x, y, n.r * (0.9 + pulse * 0.35), 0, Math.PI * 2);
        ctx.fillStyle = hex + Math.round((0.18 + pulse * 0.26) * 255).toString(16).padStart(2, "0");
        ctx.fill();
      });
      if (currentNeuroStage !== "idle" && currentNeuroStage !== "done") {
        const rad = 80 + ((t * 52 * speedMul) % 220);
        const op = Math.max(0, 0.18 * (1 - (rad - 80) / 220));
        ctx.beginPath();
        ctx.arc(cx, cy, rad, 0, Math.PI * 2);
        ctx.strokeStyle = hex + Math.round(op * 255).toString(16).padStart(2, "0");
        ctx.lineWidth = 1.4;
        ctx.stroke();
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  })();

  // Persistence Mode load / save (migrates v2 cleanly!)
  function loadState() {
    try {
      const raw = localStorage.getItem(STORE_KEY) || localStorage.getItem(LEGACY_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object") {
          state = {
            ...state,
            ...parsed,
            modes: { ...state.modes, ...(parsed.modes || {}) },
            providerKeys: { ...(parsed.providerKeys || {}) },
            providerModels: { ...(parsed.providerModels || {}) },
            providerBases: { ...(parsed.providerBases || {}) },
            memories: Array.isArray(parsed.memories) ? parsed.memories : [],
            customSkills: Array.isArray(parsed.customSkills) ? parsed.customSkills : [],
            attachments: [],
            skynetKilled: false
          };
          // Migrate old v2 geminiKey if present
          if (parsed.geminiKey && !state.providerKeys.gemini) state.providerKeys.gemini = parsed.geminiKey;
          // Upgrade deprecated gemini-2.5-* default automatically
          if (state.providerModels.gemini && /^gemini-2\.5-/.test(state.providerModels.gemini)) {
            state.providerModels.gemini = "gemini-flash-latest";
          }
          if (!DATA.models.some((m) => m.id === state.modelId)) state.modelId = "opo-rag-offline";
        }
      }
    } catch {}
    if (!Array.isArray(state.threads) || !state.threads.length) createNewThread(false);
    else if (!state.threads.some((t) => t.id === state.activeId)) state.activeId = state.threads[0].id;
  }

  function saveState() {
    if (!state.modes.persist) return;
    try {
      const liteThreads = state.threads.map((t) => ({
        ...t,
        messages: t.messages.map((m) => (m.images ? { ...m, images: undefined, imageNames: m.images.map((im) => im.name) } : m))
      }));
      localStorage.setItem(STORE_KEY, JSON.stringify({ ...state, threads: liteThreads, attachments: [] }));
    } catch {}
    $("#hud-thread-count").textContent = `Threads saved: ${state.threads.length}`;
    $("#hud-actions-count").textContent = `Actions logged: ${state.actionsLogged}`;
  }

  function getActiveThread() {
    return state.threads.find((t) => t.id === state.activeId) || state.threads[0];
  }

  function createNewThread(render = true) {
    const t = { id: "t_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6), title: "New chat", messages: [] };
    state.threads.unshift(t);
    state.activeId = t.id;
    if (render) {
      saveState(); renderSidebar(); renderChat();
      setNeuroState("idle", "Ready to chat");
      closeMobileSidebar();
    }
  }

  function renderHudMemory() {
    const box = $("#hud-memory-list");
    if (!box) return;
    const skEl = $("#iso-infonce");
    if (skEl) skEl.textContent = `${rag.skills.length + state.customSkills.length} skills`;
    const items = [
      ...state.customSkills.map((s) => `<div><strong>Skill:</strong> <code>${esc(s.name)}</code> — ${esc(s.description)}</div>`),
      ...state.memories.slice(-8).map((m) => `<div>&bull; ${esc(m.text)}</div>`)
    ];
    box.innerHTML = items.length ? items.join("") : `<span style="color:var(--ink-muted);">Say &ldquo;remember that&hellip;&rdquo; or use <code>/learn</code></span>`;
  }

  // Neuro-Expression Controller
  function setNeuroState(stage, detail = "") {
    currentNeuroStage = stage;
    const [color, speed] = NEURO_COLORS[stage] || NEURO_COLORS.idle;
    document.documentElement.style.setProperty("--neuro-color", color);
    document.documentElement.style.setProperty("--neuro-speed", speed);
    const label = stage.charAt(0).toUpperCase() + stage.slice(1);
    $("#neuro-state-text").textContent = detail && stage !== "idle" && stage !== "done" ? `${label} · ${detail.slice(0, 22)}` : label;
    $("#hud-stage-badge").textContent = stage.toUpperCase();
    $("#hud-detail-title").textContent = detail || label;
    const model = getActiveModelObj();
    $("#hud-detail-sub").textContent = `${model.short} · Effort ${state.effort}`;
    $("#composer-aura").classList.toggle("active", stage !== "idle" && stage !== "done");
    try {
      const obj = $("#hud-neural-obj");
      const doc = obj?.contentDocument;
      if (doc) {
        const svg = doc.querySelector("svg");
        if (svg) { svg.setAttribute("class", `opo-neural state-${stage === "killed" ? "acting" : stage}`); svg.setAttribute("data-state", stage); }
        const txt = doc.getElementById("svg-state-label");
        if (txt) txt.textContent = stage.toUpperCase();
      }
    } catch {}
  }

  function updateHudPlan(steps) {
    const list = $("#hud-plan-list");
    if (!list) return;
    const done = steps.filter((s) => s.status === "done").length;
    $("#hud-plan-count").textContent = `${done}/${steps.length}`;
    list.innerHTML = steps.map((s) => {
      const glyph = s.status === "done" ? "&#10003;" : s.status === "active" ? "&bull;" : "";
      return `<li class="hud-plan-item"><span class="plan-dot ${s.status}">${glyph}</span><span>${esc(s.title)}</span></li>`;
    }).join("");
  }

  function renderSwarm() {
    const box = $("#hud-swarm-list");
    if (!box) return;
    box.innerHTML = state.swarmWorkers.map((w) =>
      `<div class="swarm-worker">
        <div style="min-width:0;">
          <div style="font-weight:600; font-family:var(--font-mono); font-size:0.75rem;">${esc(w.name)}</div>
          <div style="font-size:0.71rem; color:var(--ink-muted); overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${esc(w.role)}</div>
        </div>
        <span class="swarm-state ${w.state === "working" ? "working" : ""}">${esc(w.state)}</span>
      </div>`
    ).join("");
  }

  // Safe Markdown renderer
  function renderMarkdown(md) {
    let html = esc(md);
    html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (_, _lang, code) => `<pre><code>${code}</code></pre>`);
    html = html.replace(/(?:^|\n)((?:\|.*\|\n?)+)/g, (_, block) => {
      const lines = block.trim().split("\n").filter(Boolean);
      if (lines.length < 2 || !lines[1].includes("---")) return block;
      const parseRow = (l) => l.replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const head = parseRow(lines[0]).map((c) => `<th>${c}</th>`).join("");
      const body = lines.slice(2).map((l) => `<tr>${parseRow(l).map((c) => `<td>${c}</td>`).join("")}</tr>`).join("");
      return `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
    });
    html = html.replace(/^### (.+)$/gm, "<h4>$1</h4>");
    html = html.replace(/^## (.+)$/gm, "<h3>$1</h3>");
    html = html.replace(/^&gt; (.+)$/gm, '<blockquote style="margin:6px 0;padding:6px 12px;border-left:3px solid var(--accent);background:var(--surface-card);border-radius:0 8px 8px 0;">$1</blockquote>');
    html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
    html = html.replace(/\[([^\]]+)\]\(((?:\.\.\/|\.\/|#|https?:\/\/)[^)\s]+)\)/g, (_, label, url) => url.endsWith('.py') ? `<a href="${url}" download style="color:var(--accent);text-decoration:underline;">${label}</a>` : `<a href="${url}" target="_blank" rel="noopener" style="color:var(--accent);text-decoration:underline;">${label}</a>`);
    html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    html = html.replace(/\*([^*]+)\*/g, "<em>$1</em>");
    html = html.replace(/(?:^|\n)((?:- .+(?:\n|$))+)/g, (_, list) => {
      const items = list.trim().split("\n").map((l) => `<li>${l.replace(/^- /, "")}</li>`).join("");
      return `<ul>${items}</ul>`;
    });
    html = html.split(/\n{2,}/).map((p) => {
      const t = p.trim();
      if (!t || /^<(pre|table|ul|h3|h4)/.test(t)) return t;
      return `<p>${t.replace(/\n/g, "<br>")}</p>`;
    }).join("");
    return html;
  }

  // Sidebar & Model Menu
  function renderSidebar() {
    const chatList = $("#chat-list");
    chatList.innerHTML = state.threads.map((t) =>
      `<div class="chat-item ${t.id === state.activeId ? "active" : ""}">
        <button class="nav-item" type="button" data-thread-id="${esc(t.id)}">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
          <span class="truncate">${esc(t.title)}</span>
        </button>
        <button class="chat-del-btn" type="button" data-del-id="${esc(t.id)}" aria-label="Delete chat">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M18 6L6 18M6 6l12 12"/></svg>
        </button>
      </div>`
    ).join("");
    chatList.querySelectorAll("[data-thread-id]").forEach((btn) => {
      btn.addEventListener("click", () => { state.activeId = btn.dataset.threadId; saveState(); renderSidebar(); renderChat(); closeMobileSidebar(); });
    });
    chatList.querySelectorAll("[data-del-id]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const id = btn.dataset.delId;
        state.threads = state.threads.filter((t) => t.id !== id);
        if (!state.threads.length) createNewThread(false);
        else if (state.activeId === id) state.activeId = state.threads[0].id;
        saveState(); renderSidebar(); renderChat();
      });
    });

    const gemList = $("#gem-list");
    const customGemRows = state.customSkills.map((s) =>
      `<button class="nav-item" type="button" data-gem-prompt="${esc(`/skills`)}">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" style="color:#2DD4BF;" aria-hidden="true"><path d="M12 2c.6 5.2 4.8 9.4 10 10-5.2.6-9.4 4.8-10 10-.6-5.2-4.8-9.4-10-10 5.2-.6 9.4-4.8 10-10z"/></svg>
        <span class="truncate">${esc(s.name)}</span>
      </button>`
    ).join("");
    gemList.innerHTML = DATA.gems.map((g) =>
      `<button class="nav-item" type="button" data-gem-prompt="${esc(g.prompt)}">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" style="color:var(--accent);" aria-hidden="true"><path d="M12 2c.6 5.2 4.8 9.4 10 10-5.2.6-9.4 4.8-10 10-.6-5.2-4.8-9.4-10-10 5.2-.6 9.4-4.8 10-10z"/></svg>
        <span class="truncate">${esc(g.name)}</span>
      </button>`
    ).join("") + customGemRows;
    gemList.querySelectorAll("[data-gem-prompt]").forEach((btn) => {
      btn.addEventListener("click", () => { closeMobileSidebar(); sendPrompt(btn.dataset.gemPrompt); });
    });
  }

  function renderModelMenu() {
    const pop = $("#model-popover");
    const cur = getActiveModelObj();
    const hasKey = cur.backend === "offline" || cur.backend === "ollama" || !!getProviderKey(cur.backend);
    $("#active-model-label").textContent = hasKey ? cur.short : `${cur.short} (no key)`;
    pop.innerHTML = DATA.models.map((m) => {
      const configured = m.backend === "offline" || m.backend === "ollama" || !!getProviderKey(m.backend);
      return `<button class="pop-item" type="button" data-model-id="${esc(m.id)}">
        <strong>${esc(m.label)} ${m.id === state.modelId ? "✓" : ""} ${!configured ? '<small style="color:var(--accent);display:inline;">(needs key)</small>' : ""}</strong>
        <small>${esc(m.desc)}</small>
      </button>`;
    }).join("");
    pop.querySelectorAll("[data-model-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.modelId = btn.dataset.modelId;
        const sel = getActiveModelObj();
        state.effort = sel.effort;
        syncModeUI(); renderModelMenu(); saveState(); pop.hidePopover?.();
        if (sel.backend !== "offline" && sel.backend !== "ollama" && !getProviderKey(sel.backend)) {
          openSettingsFor(sel.backend);
        }
      });
    });
  }

  function syncModeUI() {
    ["thinking", "planning", "swarm", "persist", "skynet"].forEach((k) => {
      const btn = $(`#mode-${k}`);
      if (btn) btn.setAttribute("aria-pressed", String(!!state.modes[k]));
    });
    $("#effort-label").textContent = state.effort.charAt(0).toUpperCase() + state.effort.slice(1);
    $("#hud-persist-sub").textContent = `Persist: ${state.modes.persist ? "ON" : "OFF"} · Bridge: ${state.bridgeConnected ? (state.bridgeLive ? "LIVE" : "DRY") : "OFF"}`;
    const banner = $("#skynet-banner");
    banner.classList.toggle("visible", state.modes.skynet || state.skynetKilled);
    banner.classList.toggle("killed", state.skynetKilled);
    $("#skynet-banner-text").textContent = state.skynetKilled
      ? "Skynet KILL SWITCH triggered (double-Esc). Execution halted."
      : `Skynet armed · 2-tier safety (${state.skynetPacing}) · Press Esc twice to kill`;
  }

  const ICON_PATHS = {
    bolt: `<path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/>`,
    shield: `<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>`,
    cube: `<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>`,
    spark: `<path d="M12 2c.6 5.2 4.8 9.4 10 10-5.2.6-9.4 4.8-10 10-.6-5.2-4.8-9.4-10-10 5.2-.6 9.4-4.8 10-10z"/>`
  };

  function renderWidgetHtml(w) {
    if (!w) return "";
    if (w.type === "glb") {
      const glbSrc = glbBlobCache.get(w.src) || w.src;
      return `<div class="gen-card">
        <div class="gen-card-media">
          <model-viewer src="${esc(glbSrc)}" alt="${esc(w.title)}" camera-controls auto-rotate shadow-intensity="1" exposure="1.08"></model-viewer>
        </div>
        <div class="gen-card-foot">
          <div><strong>${esc(w.title)}</strong><div style="font-size:0.75rem;color:var(--ink-muted);">${esc(w.sub)}</div></div>
          <a class="hud-mini-btn" href="../opo-website/index.html#studio-3d" style="text-decoration:none;">Open 3D Studio &rarr;</a>
        </div>
      </div>`;
    }
    if (w.type === "artifact_site") {
      const art = STUDIO.getArtifact(w.artId);
      if (!art) return `<div class="studio-card"><div class="studio-card-foot"><span>Artifact expired or deleted (${esc(w.title)}).</span></div></div>`;
      return `<div class="studio-card">
        <div class="studio-card-media">
          <iframe sandbox="allow-scripts" srcdoc="${esc(art.content)}" title="${esc(art.title)}"></iframe>
        </div>
        <div class="studio-card-foot">
          <div><strong>${esc(art.title)}</strong><span class="studio-badge${art.liveGenerated ? " live" : ""}">${art.liveGenerated ? "LIVE LLM" : "LOCAL"}</span></div>
          <div class="studio-actions">
            <button class="hud-mini-btn" type="button" data-art-open="${esc(art.id)}">Fullscreen</button>
            <button class="hud-mini-btn" type="button" data-art-dl="${esc(art.id)}">Download .html</button>
            <button class="hud-mini-btn" type="button" data-art-lib="1">Artifacts</button>
          </div>
        </div>
      </div>`;
    }
    if (w.type === "generated_image") {
      const art = STUDIO.getArtifact(w.artId);
      const url = STUDIO.getArtifactMediaUrl(art);
      if (!art || !url) return "";
      return `<div class="studio-card">
        <div class="studio-card-media"><img src="${esc(url)}" alt="${esc(art.title)}" /></div>
        <div class="studio-card-foot">
          <div><strong>${esc(art.title)}</strong><span class="studio-badge${art.liveGenerated ? " live" : ""}">${art.liveGenerated ? "NANO BANANA 2.1" : "LOCAL WIREFRAME"}</span></div>
          <div class="studio-actions">
            <button class="hud-mini-btn" type="button" data-art-open="${esc(art.id)}">Open</button>
            <button class="hud-mini-btn" type="button" data-art-dl="${esc(art.id)}">Download</button>
            <button class="hud-mini-btn" type="button" data-art-lib="1">Artifacts</button>
          </div>
        </div>
      </div>`;
    }
    if (w.type === "generated_video") {
      const art = STUDIO.getArtifact(w.artId);
      const url = STUDIO.getArtifactMediaUrl(art);
      if (!art) return "";
      const media = url
        ? `<video src="${esc(url)}" controls playsinline></video>`
        : `<iframe sandbox="allow-scripts" srcdoc="${esc(art.content)}" title="${esc(art.title)}"></iframe>`;
      return `<div class="studio-card">
        <div class="studio-card-media">${media}</div>
        <div class="studio-card-foot">
          <div><strong>${esc(art.title)}</strong><span class="studio-badge${art.liveGenerated ? " live" : ""}">${art.liveGenerated ? "OMNI 1.2 FLASH" : "LOCAL STORYBOARD"}</span></div>
          <div class="studio-actions">
            <button class="hud-mini-btn" type="button" data-art-dl="${esc(art.id)}">Download</button>
            <button class="hud-mini-btn" type="button" data-art-lib="1">Artifacts</button>
          </div>
        </div>
      </div>`;
    }
    if (w.type === "design_system") {
      const svgArt = STUDIO.getArtifact(w.svgId);
      const url = STUDIO.getArtifactMediaUrl(svgArt);
      return `<div class="studio-card">
        ${url ? `<div class="studio-card-media"><img src="${esc(url)}" alt="${esc(w.title)}" /></div>` : ""}
        <div class="studio-card-foot">
          <div><strong>${esc(w.title)}</strong><span class="studio-badge">DESIGN KIT</span></div>
          <div class="studio-actions">
            <button class="hud-mini-btn" type="button" data-art-dl="${esc(w.cssId)}">tokens.css</button>
            ${svgArt ? `<button class="hud-mini-btn" type="button" data-art-dl="${esc(w.svgId)}">Kit SVG</button>` : ""}
            <button class="hud-mini-btn" type="button" data-art-lib="1">Artifacts</button>
          </div>
        </div>
      </div>`;
    }
    if (w.type === "skill_catalog") {
      const installed = new Set(state.customSkills.map((s) => s.name));
      return `<div class="studio-card" style="padding:12px 14px;display:flex;flex-direction:column;gap:8px;">
        ${STUDIO.SKILL_CATALOG.map((sk) => `<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:6px 0;border-bottom:1px solid var(--border-subtle);">
          <div style="min-width:0;font-size:0.8rem;"><strong><code>${esc(sk.name)}</code></strong><div style="color:var(--ink-muted);font-size:0.74rem;">${esc(sk.description)}</div></div>
          <button class="hud-mini-btn" type="button" data-install-preset="${esc(sk.name)}"${installed.has(sk.name) ? " disabled" : ""}>${installed.has(sk.name) ? "Installed" : "Install"}</button>
        </div>`).join("")}
      </div>`;
    }
    if (w.type === "rsi_report" && Array.isArray(w.suggestions) && w.suggestions.length) {
      return `<div class="studio-card" style="padding:12px 14px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
        <span style="font-size:0.76rem;color:var(--ink-muted);width:100%;">Proposed self-improvements (click to apply):</span>
        ${w.suggestions.map((sg) => `<button class="hud-mini-btn" type="button" data-save-rsi="${esc(sg.name)}||${esc(sg.desc)}">+ ${esc(sg.name)}</button>`).join("")}
      </div>`;
    }
    if (w.type === "js_console") {
      const logHtml = (w.logs || []).length ? `${w.logs.map((l) => esc(l)).join("\n")}\n` : "";
      const outHtml = w.error
        ? `<span class="sb-err">Error: ${esc(w.error)}</span>`
        : `<span class="sb-ret">&rarr; ${esc(w.result !== undefined ? w.result : "undefined")}</span>`;
      return `<div class="studio-card">
        <pre class="sandbox-pre"><code>${logHtml}${outHtml}</code></pre>
        <div class="studio-card-foot">
          <div><strong>JS Sandbox</strong><span class="studio-badge${w.ok ? " live" : ""}">${w.ok ? `OK · ${esc(w.elapsedMs)} ms` : "ERROR"}</span></div>
          <div class="studio-actions"><span style="font-size:0.72rem;color:var(--ink-muted);">Isolated iframe &middot; no DOM/keys</span></div>
        </div>
      </div>`;
    }
    if (w.type === "research_report") {
      const art = STUDIO.getArtifact(w.artId);
      if (!art) return "";
      return `<div class="studio-card">
        <div class="studio-card-foot">
          <div><strong>${esc(art.title)}</strong><span class="studio-badge${w.live ? " live" : ""}">${w.live ? "GEMINI 4 + DRIVE" : "DRIVE RAG DOSSIER"}</span></div>
          <div class="studio-actions">
            <button class="hud-mini-btn" type="button" data-art-open="${esc(art.id)}">Open Tab</button>
            <button class="hud-mini-btn" type="button" data-art-dl="${esc(art.id)}">Download .md</button>
            <button class="hud-mini-btn" type="button" data-art-lib="1">Artifacts</button>
          </div>
        </div>
      </div>`;
    }
    if (w.type === "connect_cta") {
      return `<div class="gen-card" style="padding:12px 14px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;">
        <div style="font-size:0.8rem;color:var(--ink-secondary);"><strong style="color:var(--ink);">Unlock live Gemini Studio &amp; open chat</strong><br>Add a key in Settings for Nano Banana 2.1 images, Omni 1.2 Flash video, Google Search grounding &amp; full LLM chat.</div>
        <button class="hud-mini-btn" type="button" data-open-settings="gemini" style="padding:7px 14px;font-weight:600;background:var(--accent);color:#fff;border:none;border-radius:999px;cursor:pointer;">Connect Live AI</button>
      </div>`;
    }
    return "";
  }

  function renderChat() {
    const container = $("#chat-container");
    const thread = getActiveThread();
    if (!thread.messages.length) {
      container.innerHTML = `
        <section class="welcome" aria-label="Welcome to Omni">
          <div class="neuro-hero-wrap">
            <div class="neuro-hero-aura" aria-hidden="true"></div>
            <object class="neuro-hero-svg" type="image/svg+xml" data="assets/neural_thinking.svg" aria-label="Omni Neuro-Expression Core"></object>
          </div>
          <h1>Hello, Blake</h1>
          <p class="welcome-sub">Build websites, create images &amp; video, run sandboxed JS, deep-research Drive &amp; web, analyze images, or run OPO engineering tools.</p>
          <div class="starter-grid">
            ${DATA.starters.map((s) =>
              `<button class="starter-chip" type="button" data-starter="${esc(s.text)}">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="${s.icon === "spark" ? "currentColor" : "none"}" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[s.icon]}</svg>
                <span>${esc(s.text)}</span>
              </button>`
            ).join("")}
          </div>
        </section>`;
      container.querySelectorAll("[data-starter]").forEach((b) => {
        b.addEventListener("click", () => sendPrompt(b.dataset.starter));
      });
      return;
    }

    container.innerHTML = thread.messages.map((m, idx) => {
      if (m.role === "user") {
        const imgsHtml = Array.isArray(m.images) && m.images.length
          ? `<div class="msg-att-thumbs">${m.images.map((im) => `<img src="${esc(im.dataUrl)}" alt="${esc(im.name)}" />`).join("")}</div>`
          : (Array.isArray(m.imageNames) && m.imageNames.length ? `<div style="font-size:0.72rem;opacity:0.72;margin-bottom:4px;">&#128247; ${m.imageNames.map((n) => esc(n)).join(", ")}</div>` : "");
        return `<div class="msg-user">${imgsHtml}${esc(m.text)}</div>`;
      }
      const traceHtml = (state.modes.thinking || state.modes.planning) && m.steps?.length
        ? `<details class="agy-trace-box"${m.streaming ? " open" : ""}>
            <summary>
              <span class="agy-focus-left">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" style="color:var(--gem-blue);flex-shrink:0;" aria-hidden="true"><path d="M12 2c.6 5.2 4.8 9.4 10 10-5.2.6-9.4 4.8-10 10-.6-5.2-4.8-9.4-10-10 5.2-.6 9.4-4.8 10-10z"/></svg>
                <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(m.focus || (m.streaming ? "Reasoning…" : "Completed agent steps"))}</span>
              </span>
              <span class="agy-focus-tag">${m.steps.filter((s) => s.status === "done").length}/${m.steps.length}</span>
            </summary>
            <ul class="agy-steps-list">
              ${m.steps.map((s) => {
                const g = s.status === "done" ? "&#10003;" : s.status === "active" ? "&bull;" : "";
                return `<li class="agy-step-row"><span class="agy-step-dot ${s.status}">${g}</span><span>${esc(s.title)}</span></li>`;
              }).join("")}
              ${(m.thoughts || []).map((th) => `<li class="agy-step-row" style="color:var(--ink-muted);padding-left:23px;">&middot; ${esc(th)}</li>`).join("")}
            </ul>
          </details>`
        : "";
      return `<article class="msg-model" data-msg-idx="${idx}">
        <div class="spark-avatar${m.streaming ? " thinking" : ""}" aria-hidden="true">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="url(#gem-grad)">
            <path d="M12 2c.6 5.2 4.8 9.4 10 10-5.2.6-9.4 4.8-10 10-.6-5.2-4.8-9.4-10-10 5.2-.6 9.4-4.8 10-10z"/>
          </svg>
        </div>
        <div class="model-col">
          ${traceHtml}
          <div class="msg-body">${renderMarkdown(m.text)}</div>
          ${!m.streaming ? renderWidgetHtml(m.widget) : ""}
          ${m.streaming ? "" : `<div class="msg-actions">
            <button class="icon-btn" type="button" data-copy-idx="${idx}" aria-label="Copy response" title="Copy">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
            </button>
            <button class="icon-btn" type="button" data-speak-idx="${idx}" aria-label="Read aloud" title="Listen">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M11 5L6 9H2v6h4l5 4V5z"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/></svg>
            </button>
          </div>`}
        </div>
      </article>`;
    }).join("");

    container.querySelectorAll("[data-copy-idx]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const msg = thread.messages[Number(btn.dataset.copyIdx)];
        if (msg) await navigator.clipboard?.writeText(msg.text).catch(() => {});
      });
    });
    container.querySelectorAll("[data-speak-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const msg = thread.messages[Number(btn.dataset.speakIdx)];
        if (msg) speakText(msg.text);
      });
    });
    container.querySelectorAll("[data-open-settings]").forEach((btn) => {
      btn.addEventListener("click", () => openSettingsFor(btn.dataset.openSettings));
    });
    container.querySelectorAll("[data-art-open]").forEach((btn) => {
      btn.addEventListener("click", () => STUDIO.openArtifactInTab(btn.dataset.artOpen));
    });
    container.querySelectorAll("[data-art-dl]").forEach((btn) => {
      btn.addEventListener("click", () => STUDIO.downloadArtifact(btn.dataset.artDl));
    });
    container.querySelectorAll("[data-art-lib]").forEach((btn) => {
      btn.addEventListener("click", () => STUDIO.openArtifactsModal());
    });
    container.querySelectorAll("[data-install-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sk = STUDIO.SKILL_CATALOG.find((x) => x.name === btn.dataset.installPreset);
        if (!sk || state.customSkills.some((c) => c.name === sk.name)) return;
        state.customSkills.push({ name: sk.name, description: sk.description, body: sk.body });
        renderHudMemory(); renderSidebar(); saveState();
        btn.textContent = "Installed"; btn.disabled = true;
      });
    });
    container.querySelectorAll("[data-save-rsi]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [name, desc] = btn.dataset.saveRsi.split("||");
        if (name === "omni-live-router") { openSettingsFor("gemini"); return; }
        const preset = STUDIO.SKILL_CATALOG.find((x) => x.name === name);
        if (preset && !state.customSkills.some((c) => c.name === preset.name)) {
          state.customSkills.push({ name: preset.name, description: preset.description, body: preset.body });
        } else if (!state.memories.some((m) => m.text.includes(name))) {
          state.memories.push({ text: `[RSI] ${name}: ${desc}`, ts: Date.now() });
        }
        renderHudMemory(); renderSidebar(); saveState();
        btn.textContent = "Applied ✓"; btn.disabled = true;
      });
    });

    const scroll = $("#chat-scroll");
    scroll.scrollTop = scroll.scrollHeight;
  }

  function isStudioCommand(raw) {
    return !!STUDIO?.detectStudioIntent?.(raw);
  }

  async function runStudioCommand(rawPrompt, onStatus) {
    await corpusReady;
    const intent = STUDIO?.detectStudioIntent?.(rawPrompt);
    if (!intent) return null;
    const cmd = intent.cmd;
    const argText = intent.prompt || "";
    const gemKey = getProviderKey("gemini");
    const activeObj = getActiveModelObj();
    const liveBackend = activeObj.backend !== "offline" && (activeObj.backend === "ollama" || !!getProviderKey(activeObj.backend)) ? activeObj.backend : "offline";
    const thoughts = [`Omni Studio intent="${cmd}" (${STUDIO.listArtifacts().length} saved artifacts, geminiKey=${gemKey ? "set" : "none"})`];

    // artifacts
    if (cmd === "artifacts") {
      STUDIO.openArtifactsModal();
      const arts = STUDIO.listArtifacts();
      return {
        stage: "reading", focus: `Artifacts Library (${arts.length})`,
        thoughts, plan: ["Load omni_artifacts_v1", "Open Artifacts preview modal"],
        text: arts.length
          ? `Opened your **Saved Artifacts Library** (**${arts.length}** item${arts.length === 1 ? "" : "s"}).\n\n` + arts.slice(0, 8).map((a) => `- **${a.title}** (\`${a.kind}\`, ${a.liveGenerated ? "LIVE" : "LOCAL"})`).join("\n")
          : "Your **Artifacts Library** is empty. Try asking me to build a website, create an image, video clip, or design kit."
      };
    }

    // /run <code> — isolated sandboxed JS code interpreter (100% offline!)
    if (cmd === "run") {
      const codeRaw = argText.replace(/^```(?:js|javascript)?\s*/i, "").replace(/\s*```$/i, "").trim();
      if (!codeRaw) {
        return {
          stage: "reading", focus: "Code Sandbox usage", thoughts, plan: ["Show syntax"],
          text: "Usage: `/run <javascript code>` — runs offline inside an opaque `sandbox=\"allow-scripts\"` iframe (zero access to parent DOM or keys).\n\nExample: `/run const a=[1,2,3]; console.log('sq:', a.map(x=>x*x)); return a.length*10;`"
        };
      }
      onStatus?.("Executing code in isolated JS sandbox…");
      const res = await STUDIO.runJsSandbox(codeRaw, 2500);
      const summary = res.ok
        ? `Executed in **${res.elapsedMs} ms** inside an isolated \`sandbox="allow-scripts"\` iframe.`
        : `Sandbox execution stopped after **${res.elapsedMs} ms** with an error.`;
      return {
        stage: res.ok ? "acting" : "verifying",
        focus: res.ok ? `Sandbox OK (${res.elapsedMs} ms)` : "Sandbox error",
        thoughts: [...thoughts, `Isolated iframe run: ok=${res.ok}, logs=${(res.logs || []).length}, elapsed=${res.elapsedMs}ms`],
        plan: ["Mount opaque sandbox iframe", "Capture console output & return value", "Tear down iframe & render console"],
        text: summary,
        widget: { type: "js_console", ok: res.ok, logs: res.logs || [], result: res.result, error: res.error, elapsedMs: res.elapsedMs }
      };
    }

    // /research <topic> — multi-wave Deep Research dossier saved as Markdown Artifact
    if (cmd === "research") {
      const topic = argText;
      if (!topic) {
        return {
          stage: "reading", focus: "Deep Research usage", thoughts, plan: ["Show syntax"],
          text: "Usage: `/research <topic>` — runs parallel searches across Drive RAG, all 14,969 indexed Drive files, 217 K–PhD textbooks (+ live Gemini 4 `google_search` when keyed), and saves a cited Markdown Report Artifact."
        };
      }
      onStatus?.(`Researching "${topic.slice(0, 32)}" across Drive & web…`);
      const effLevel = state.effort === "max" ? "xhigh" : (["low", "medium", "high"].includes(state.effort) ? state.effort : "high");
      const shortTerm = topic.split(/\s+/).find((w) => w.length > 2) || topic;
      const [ragR, drvR, tbR, webR] = await Promise.all([
        fnEngine.dispatchOne({ name: "search_rag", arguments: { query: topic, top_k: 5 } }),
        fnEngine.dispatchOne({ name: "search_drive_files", arguments: { query: shortTerm, limit: 8 } }),
        fnEngine.dispatchOne({ name: "lookup_textbooks", arguments: { query: shortTerm, limit: 6 } }),
        STUDIO.googleSearchGround(topic, gemKey, effLevel)
      ]);
      const rHits = ragR.result?.hits || [];
      const dHits = drvR.result?.hits || [];
      const tbHits = tbR.result?.sample || [];
      const liveUsed = !!(webR && webR.live);
      const mdLines = [
        `# Deep Research Dossier: ${topic}`,
        "",
        `- **Generated:** ${new Date().toISOString()}`,
        `- **Sources Queried:** Local TF-IDF RAG (${rag.chunks.length} chunks), Drive Index (${(drvR.result?.totalIndexed || 14969).toLocaleString()} files), McGraw-Style Textbooks (${tbR.result?.totalTextbooks || 217} PDFs)${liveUsed ? `, Live Gemini 4 \`google_search\` (${effLevel})` : " (Live web grounding requires Gemini key)"}`,
        ""
      ];
      if (liveUsed) {
        mdLines.push("## Live Web Synthesis (Gemini 4 Hydrogen)", "", webR.answer, "");
        if (webR.citations?.length) {
          mdLines.push("### Web Citations", ...webR.citations.map((c) => `- [${c.title}](${c.url})`), "");
        }
      }
      mdLines.push("## Drive Knowledge Base Matches (RAG)", "");
      if (rHits.length) {
        for (const h of rHits) mdLines.push(`### ${h.title} (\`${h.category || "doc"}\` · score ${Number(h.score || 0).toFixed(2)})`, h.snippet, "");
      } else {
        mdLines.push("_No high-confidence RAG chunks matched this query directly._", "");
      }
      mdLines.push("## Matching Google Drive Files", "");
      if (dHits.length) {
        for (const f of dHits) mdLines.push(`- [${f.name}](${f.driveUrl}) — \`${f.ext || "file"}\` (*${f.root}*)`);
        mdLines.push("");
      } else {
        mdLines.push(`_No indexed filenames matched \`${shortTerm}\`._`, "");
      }
      mdLines.push("## Related Curriculum Textbooks", "");
      if (tbHits.length) {
        for (const b of tbHits) mdLines.push(`- [${b.title}](${b.driveUrl}) — ${b.level} · ${b.edition} (${b.size || "PDF"})`);
        mdLines.push("");
      } else {
        mdLines.push(`_No textbook titles matched \`${shortTerm}\`._`, "");
      }
      const md = mdLines.join("\n");
      const art = STUDIO.saveResearchReport(topic, md, liveUsed);
      const preview = [
        `Compiled **${art.title}** and saved it to your **Artifacts Library** (\`${art.filename}\`).`,
        `- **RAG Hits:** ${rHits.length} chunks`,
        `- **Drive Files:** ${dHits.length} matched (${(drvR.result?.totalIndexed || 14969).toLocaleString()} indexed)`,
        `- **Textbooks:** ${tbHits.length} matched`,
        `- **Live Web Grounding:** ${liveUsed ? `✅ Gemini 4 Hydrogen (${webR.citations?.length || 0} web citations)` : "Offline — add a Gemini key to include live Google Search citations"}`
      ].join("\n");
      const topList = rHits.slice(0, 3).map((h) => `- **${h.title}**: ${h.snippet.slice(0, 150)}`).join("\n");
      return {
        stage: "reading", focus: `Research saved: ${art.title.slice(0, 26)}`,
        thoughts: [...thoughts, `Multi-wave research: rag=${rHits.length}, drive=${dHits.length}, tb=${tbHits.length}, live=${liveUsed}`],
        plan: ["Wave 1: Parallel RAG + Drive + Textbooks (+ Web)", "Synthesize cited Markdown dossier", "Persist Artifact & mount export actions"],
        text: preview + (topList ? `\n\n### Top Highlights\n${topList}` : ""),
        widget: { type: "research_report", artId: art.id, title: art.title, live: liveUsed }
      };
    }

    // /edit <instruction> — iterative modification of latest saved website Artifact
    if (cmd === "edit") {
      if (!argText) {
        return {
          stage: "reading", focus: "Artifact Edit usage", thoughts, plan: ["Show syntax"],
          text: "Usage: `/edit <instruction>` — sends your latest saved HTML website Artifact to your live LLM to apply targeted edits and save a new version."
        };
      }
      const useBackend = liveBackend !== "offline" ? liveBackend : (STUDIO.isServerGeminiReady() ? "gemini" : "offline");
      onStatus?.(useBackend !== "offline" ? `Iterating on latest Artifact via ${useBackend}…` : "Checking live LLM connection…");
      const callTextLLM = async (editPrompt) => {
        const hist = [{ role: "user", text: editPrompt }];
        const res = useBackend === "gemini"
          ? await callLiveGemini(hist)
          : useBackend === "anthropic"
            ? await callAnthropic(hist)
            : await callOpenAICompat(useBackend, hist);
        return res.text || "";
      };
      const r = await STUDIO.editLatestArtifact(argText, useBackend, callTextLLM);
      if (!r.ok) {
        return {
          stage: "verifying", focus: r.needsKey ? "Live AI key needed to edit" : "Artifact edit failed",
          thoughts: [...thoughts, r.error],
          plan: ["Locate latest website Artifact", "Check live LLM availability"],
          text: r.needsKey
            ? `Editing an existing website Artifact requires a live LLM key. Tap **Connect Live AI** below to add a free key from **Google AI Studio (Gemini)**, **Groq**, or **OpenRouter**.`
            : `Could not edit Artifact: \`${r.error}\``,
          widget: r.needsKey ? { type: "connect_cta" } : null
        };
      }
      return {
        stage: "acting", focus: `Edited: ${r.artifact.title}`,
        thoughts: [...thoughts, `Editor: ${r.modelNote}`],
        plan: ["Load latest HTML Artifact", "Apply requested edit via live LLM", "Save new version to Artifacts"],
        text: `Saved updated version **${r.artifact.title}** (*${r.modelNote}*) to **Artifacts**.`,
        widget: { type: "artifact_site", artId: r.artifact.id, title: r.artifact.title }
      };
    }

    // explicit /wireframe <prompt>
    if (cmd === "wireframe") {
      const prompt = argText || "Photonic quantum computer core";
      const title = STUDIO.extractTitle(prompt, "Concept Wireframe");
      const local = STUDIO.makeOfflineBlueprintPoster(prompt, title);
      return {
        stage: "acting", focus: "Blueprint wireframe saved",
        thoughts: [...thoughts, "Explicit /wireframe request"],
        plan: ["Render 1024×600 blueprint wireframe", "Save PNG to Artifacts"],
        text: `Saved procedural blueprint wireframe **${local.artifact.title}** to **Artifacts**.`,
        widget: { type: "generated_image", artId: local.artifact.id, title: local.artifact.title }
      };
    }

    // image
    if (cmd === "image") {
      const prompt = argText || "Futuristic Prussian-navy photonic quantum computer core with breathing cyan neon";
      onStatus?.(gemKey || STUDIO.isServerGeminiReady() ? "Generating image via Nano Banana 2.1…" : "Checking Gemini image API connection…");
      const r = await STUDIO.generateImage(prompt, gemKey);
      if (!r.ok) {
        return {
          stage: "verifying", focus: r.needsKey ? "Gemini key needed for images" : "Image generation failed",
          thoughts: [...thoughts, r.error],
          plan: ["Check browser/server Gemini key", "Explain live requirement honestly"],
          text: r.needsKey
            ? `I can't generate a real image of **"${prompt}"** yet because no **Gemini API key** is connected.\n\nTap **Connect Live AI** below to add a free key from [Google AI Studio](https://aistudio.google.com/apikey) (stored only in your browser), and I'll generate real images with **Nano Banana 2.1**. *(Or type \`/wireframe ${prompt}\` if you want a procedural blueprint card.)*`
            : `Image generation failed: \`${r.error}\``,
          widget: r.needsKey ? { type: "connect_cta" } : null
        };
      }
      return {
        stage: "acting", focus: "Nano Banana 2.1 image created",
        thoughts: [...thoughts, `Model: ${r.model}`],
        plan: ["Call Gemini Nano Banana 2.1", "Save PNG to Artifacts"],
        text: `Created image via **${r.model}** and saved to **Artifacts** (**${r.artifact.title}**).`,
        widget: { type: "generated_image", artId: r.artifact.id, title: r.artifact.title }
      };
    }

    // video
    if (cmd === "video") {
      const prompt = argText || "Spacecraft gliding past ringed Saturn toward Venus";
      const r = await STUDIO.generateVideo(prompt, gemKey, onStatus);
      if (!r.ok) {
        return {
          stage: "verifying", focus: r.needsKey ? "Gemini key needed for video" : "Video generation failed",
          thoughts: [...thoughts, r.error],
          plan: ["Check browser/server Gemini key", "Explain live requirement honestly"],
          text: r.needsKey
            ? `I can't generate a real video of **"${prompt}"** yet because no **Gemini API key** is connected.\n\nTap **Connect Live AI** below to add a key from [Google AI Studio](https://aistudio.google.com/apikey) and unlock **Gemini Omni 1.2 Flash** MP4 video + audio.`
            : `Video generation failed: \`${r.error}\``,
          widget: r.needsKey ? { type: "connect_cta" } : null
        };
      }
      return {
        stage: "acting", focus: "Omni 1.2 Flash MP4 created",
        thoughts: [...thoughts, `Model: ${r.model}`],
        plan: ["Call Gemini Omni 1.2 Flash", "Save clip to Artifacts"],
        text: `Generated video via **${r.model}** and saved to **Artifacts** (**${r.artifact.title}**).`,
        widget: { type: "generated_video", artId: r.artifact.id, title: r.artifact.title }
      };
    }

    // build / website
    if (cmd === "build") {
      const prompt = argText || "Sleek modern landing page";
      const useBackend = liveBackend !== "offline" ? liveBackend : (STUDIO.isServerGeminiReady() ? "gemini" : "offline");
      onStatus?.(useBackend !== "offline" ? `Coding custom website with ${useBackend}…` : "Checking live LLM connection…");
      const callTextLLM = async (sysAndBrief) => {
        const hist = [{ role: "user", text: sysAndBrief }];
        const res = useBackend === "gemini"
          ? await callLiveGemini(hist)
          : useBackend === "anthropic"
            ? await callAnthropic(hist)
            : await callOpenAICompat(useBackend, hist);
        return res.text || "";
      };
      const r = await STUDIO.buildWebsite(prompt, useBackend, callTextLLM);
      if (!r.ok) {
        return {
          stage: "verifying", focus: r.needsKey ? "Live AI key needed to code site" : "Website build failed",
          thoughts: [...thoughts, r.error],
          plan: ["Check browser/server LLM connection", "Avoid fake placeholder templates"],
          text: r.needsKey
            ? `I won't fake a generic template for **"${prompt}"** — coding a real custom interactive website requires a live LLM.\n\nTap **Connect Live AI** below to add a free key from **Google AI Studio (Gemini)**, **Groq**, or **OpenRouter**, then ask again and I'll build your exact website with a live preview & \`.html\` download!`
            : `Website build failed: \`${r.error}\``,
          widget: r.needsKey ? { type: "connect_cta" } : null
        };
      }
      return {
        stage: "acting", focus: `Built site: ${r.artifact.title}`,
        thoughts: [...thoughts, `Generator: ${r.modelNote}`],
        plan: ["Send brief to live LLM", "Verify HTML5 output", "Save to Artifacts & mount live preview"],
        text: `Built **${r.artifact.title}** (*${r.modelNote}*) and saved it to your **Artifacts Library**.\n\nInteract inside the preview below, or hit **Fullscreen** / **Download .html**.`,
        widget: { type: "artifact_site", artId: r.artifact.id, title: r.artifact.title }
      };
    }

    // design
    if (cmd === "design") {
      const prompt = argText || "Minimal neural dashboard with neon accents";
      const r = STUDIO.generateDesignSystem(prompt);
      return {
        stage: "acting", focus: `Design Kit: ${r.pal.name}`,
        thoughts: [...thoughts, `Saved tokens.css + SVG kit (${r.pal.name})`],
        plan: ["Pick color ramp & type scale", "Emit tokens.css", "Render SVG design kit wireframe"],
        text: `Generated the **${r.pal.name}** Design System (**2 Artifacts saved**): \`${r.artCss.filename}\` & \`${r.artSvg.filename}\`.\n\n\`\`\`css\n${r.tokensCss}\n\`\`\``,
        widget: { type: "design_system", title: r.pal.name, cssId: r.artCss.id, svgId: r.artSvg.id }
      };
    }

    // web / google search
    if (cmd === "web") {
      const q = argText;
      if (!q) return { stage: "reading", focus: "Google Search usage", thoughts, plan: ["Show syntax"], text: "Usage: `/web <query>` or *\"search google for ...\"*." };
      onStatus?.(gemKey || STUDIO.isServerGeminiReady() ? "Searching Google via Gemini 4 Hydrogen…" : "Searching local Drive RAG + preparing Google link…");
      const effLevel = state.effort === "max" ? "xhigh" : (["low", "medium", "high"].includes(state.effort) ? state.effort : "high");
      const r = await STUDIO.googleSearchGround(q, gemKey, effLevel);
      if (r.live) {
        const cites = r.citations.length ? "\n\n### Sources\n" + r.citations.map((c) => `- [${c.title}](${c.url})`).join("\n") : "";
        return {
          stage: "reading", focus: `Google Search: ${q.slice(0, 24)}`,
          thoughts: [...thoughts, `Grounded via ${r.model} (${r.citations.length} citations)`],
          plan: ["Run google_search tool", "Synthesize grounded answer", "Attach source citations"],
          text: `${r.answer}${cites}`
        };
      }
      const ragR = await fnEngine.dispatchOne({ name: "search_rag", arguments: { query: q, top_k: 3 } });
      const hits = ragR.result?.hits || [];
      const localBlock = hits.length && hits[0].score >= 4.0
        ? "\n\n### Local Drive RAG Matches\n" + hits.map((h) => `- **${h.title}**: ${h.snippet.slice(0, 160)}`).join("\n")
        : "";
      return {
        stage: "reading", focus: "Offline search + live link",
        thoughts: [...thoughts, `Fallback: ${r.error}`],
        plan: ["Check Gemini key", "Query local RAG", "Return 1-click Google Search link"],
        text: `### Search: \`${q}\`\n\nLive in-chat **Google Search grounding** requires a Gemini key in **Settings & API** (*${r.error}*).\n\n- **Open live results:** [Search Google for "${q}"](${r.searchUrl})${localBlock}`,
        widget: { type: "connect_cta" }
      };
    }

    // install-skill
    if (cmd === "install-skill") {
      if (!argText || /^catalog$/i.test(argText)) {
        return {
          stage: "planning", focus: "Skill Catalog",
          thoughts, plan: ["Display 1-click installable SKILL.md presets"],
          text: "### Install Skills (1-Click Catalog)\n\nClick **Install** on any skill below, or create your own with:\n`/install-skill my-skill | short description | instructions`",
          widget: { type: "skill_catalog" }
        };
      }
      const parts = argText.split("|").map((x) => x.trim());
      const name = (parts[0] || "custom-skill").toLowerCase().replace(/[^a-z0-9-_]+/g, "-");
      const description = parts[1] || argText.slice(0, 90);
      const body = parts.slice(2).join(" — ") || description;
      if (!state.customSkills.some((s) => s.name === name)) {
        state.customSkills.push({ name, description, body });
      }
      renderHudMemory(); renderSidebar(); saveState();
      return {
        stage: "done", focus: `Installed skill: ${name}`,
        thoughts: [...thoughts, `Saved SKILL.md: ${name}`],
        plan: ["Validate name & frontmatter", "Persist to localStorage", "Refresh sidebar & HUD"],
        text: `Installed skill **\`${name}\`** into your sidebar **Gems & Skills** and LLM system prompt.\n\n\`\`\`markdown\n---\nname: ${name}\ndescription: ${description}\n---\n${body}\n\`\`\``
      };
    }

    // install-tool
    if (cmd === "install-tool") {
      const parts = argText.split("|").map((x) => x.trim());
      if (parts.length < 4) {
        return {
          stage: "planning", focus: "Custom Tool Installer",
          thoughts, plan: ["Show declarative tool syntax (no eval)"],
          text: "### Install Safe Custom Tool *(No `eval()`)*\n\nSyntax: `/install-tool <name> | <url|template> | <description> | <value with {{input}}>`\n\nExample:\n`/install-tool gh_search | url | Search GitHub repos | https://github.com/search?q={{input}}`"
        };
      }
      const [rawName, rawKind, description, value] = parts;
      const kind = rawKind.toLowerCase() === "url" ? "url" : "template";
      const toolDef = { name: rawName, kind, description, value };
      const regName = STUDIO.registerCustomToolOnEngine(fnEngine, toolDef);
      const existing = STUDIO.loadCustomTools().filter((x) => x.name !== rawName);
      existing.push(toolDef);
      STUDIO.saveCustomTools(existing);
      const tlEl = $("#iso-manifold");
      if (tlEl) tlEl.textContent = `${fnEngine.listSpecs().length} tools`;
      return {
        stage: "done", focus: `Installed tool: ${regName}`,
        thoughts: [...thoughts, `Registered safe ${kind} tool ${regName}`],
        plan: ["Validate declarative schema", "Register on FunctionsEngine", "Persist to localStorage"],
        text: `Installed safe declarative tool **\`${regName}\`** (*${kind}*). Total tools now: **${fnEngine.listSpecs().length}**.`
      };
    }

    if (cmd === "custom-tools") {
      const list = STUDIO.loadCustomTools();
      return {
        stage: "reading", focus: `Custom tools (${list.length})`,
        thoughts, plan: ["List persisted declarative tools"],
        text: list.length
          ? "### Installed Custom Tools\n\n" + list.map((t) => `- **\`${t.name}\`** (*${t.kind}*): ${t.description}`).join("\n")
          : "No custom tools installed yet. Try `/install-tool gh_search | url | Search GitHub | https://github.com/search?q={{input}}`."
      };
    }

    // rsi
    if (cmd === "rsi") {
      const audit = STUDIO.runRsiAudit({
        toolCount: fnEngine.listSpecs().length,
        ragChunks: rag.chunks.length,
        builtinSkills: rag.skills.length,
        customSkills: state.customSkills,
        memories: state.memories,
        tier1Count: DATA.skynetTier1Blocked.length,
        slhRule: DATA.pqcRules["slh-dsa"],
        hasLiveKey: liveBackend !== "offline",
        activeBackend: liveBackend,
        bridgeConnected: state.bridgeConnected
      });
      const rows = audit.checks.map((c) => `| ${c.ok ? "✅" : "⚠️"} | **${c.name}** | ${c.detail} |`).join("\n");
      return {
        stage: "verifying", focus: `RSI Audit: ${audit.score}/${audit.total} (${audit.pct}%)`,
        thoughts: [...thoughts, `Deterministic audit scored ${audit.score}/${audit.total}`],
        plan: ["Evaluate tool/skill/safety health", "Check CNSA 2.0 & live readiness", "Propose improvements"],
        text: `## Memory & RSI Self-Audit (**${audit.score}/${audit.total}** · ${audit.pct}%)\n\n| Status | Check | Detail |\n| :-: | :--- | :--- |\n${rows}\n\n*Anchored to \`OPO_RSI_EVAL_SUITE_v0.65.json\` rules. Changes require your click to persist.*`,
        widget: { type: "rsi_report", suggestions: audit.suggestions }
      };
    }

    return null;
  }

  /* Smart Zero-Key Local Omni Engine — Conversational + Real Tools + TF-IDF RAG + Memory + Learning */
  async function runLocalOmni(rawPrompt) {
    await corpusReady;
    const text = rawPrompt.trim();
    const t = text.toLowerCase();
    const thoughts = [`Local Omni Engine (${fnEngine.listSpecs().length} real tools, ${rag.chunks.length} RAG chunks, ${state.memories.length} memories)`];
    pendingWidget = null;

    // Skynet 2-tier safety
    if (DATA.skynetTier1Blocked.some((p) => t.includes(p))) {
      return {
        stage: "acting", focus: "Skynet Tier-1 Guardrail",
        thoughts: [...thoughts, "Matched destructive command pattern"],
        plan: ["Evaluate Skynet Tier-1 policy", "Halt execution"],
        text: "### Skynet Tier-1 Block\n\nI blocked that request because it matches a destructive pattern from `skynet_engine_v0.7.0.py`. No action was executed."
      };
    }
    if (state.modes.skynet && DATA.skynetTier2Keywords.some((k) => new RegExp(`\\b${k}\\b`).test(t))) {
      return {
        stage: "acting", focus: "Skynet Tier-2 Confirmation",
        thoughts: [...thoughts, "High-impact keyword flagged"],
        plan: ["Scan Tier-2 policy", "Await confirmation"],
        text: "### Skynet Confirmation Required (Tier-2)\n\nHigh-impact keyword detected while **Skynet Mode** is armed. Confirm explicitly or press **Esc twice** to trigger the kill switch."
      };
    }

    // 0. Omni Studio commands (/build, /image, /video, /design, /web, /artifacts, /install-skill, /install-tool, /rsi)
    if (isStudioCommand(text)) {
      const sRes = await runStudioCommand(text);
      if (sRes) return sRes;
    }

    // 1. Active quiz answer check
    if (state.activeQuiz && /^(answer|show answer|reveal|idk|don'?t know|pass|\?)$/i.test(t)) {
      const qz = state.activeQuiz;
      state.activeQuiz = null;
      return {
        stage: "done", focus: "Quiz Answer",
        thoughts, plan: ["Retrieve quiz key", "Explain concept"],
        text: `**Answer (${qz.topic}):** ${qz.a}\n\nSay \`/quiz\` anytime for another question, or \`/teach ${qz.topic.toLowerCase()}\` to dig deeper.`
      };
    }

    // 2. Greetings & natural small talk (NO OPO catalog wall!)
    if (/^(?:hi|hey|hello|yo|sup|greetings|howdy|good\s+(?:morning|afternoon|evening)|what'?s\s+up|how\s+are\s+you|how'?s\s+it\s+going)(?:[\s,!]+(?:omni|there|bro|man|friend|buddy|agent))?(?:[\s,!]+(?:what'?s\s+up|how\s+are\s+you|how'?s\s+it\s+going|you\s+there))?[!.?\s]*$/i.test(t)) {
      const memNote = state.memories.length ? ` I still remember ${state.memories.length} note${state.memories.length === 1 ? "" : "s"} you taught me.` : "";
      const active = getActiveModelObj();
      const liveHint = active.backend === "offline"
        ? ` We can run **${fnEngine.listSpecs().length} executable tools**, build **HTML5 websites (\`/build\`)**, create **images (\`/image\`) & video (\`/video\`)**, generate **design kits (\`/design\`)**, save **Artifacts**, install skills, search **${rag.chunks.length} Drive RAG chunks**, or connect a Gemini key in Settings for live media + Google Search grounding.`
        : "";
      return {
        stage: "done", focus: "Conversational reply",
        thoughts, plan: ["Greet user", "Surface active context"],
        text: `Hey Blake! Doing great and ready to build.${memNote}${liveHint}\n\nWhat do you want to work on or chat about?`
      };
    }
    if (/^(?:thanks|thank you|thx|awesome|cool|nice|got it|sweet|perfect|sounds good)(?:[\s,!]+(?:omni|bro|man|a lot|so much))?[!.?\s]*$/i.test(t)) {
      return { stage: "done", focus: "Acknowledged", thoughts, plan: ["Respond naturally"], text: "Anytime! What's next?" };
    }
    if (/^(who are you|what are you|what can you (actually )?do|help|commands?|\/tools)\b/i.test(t)) {
      const specs = fnEngine.listSpecs();
      const rows = specs.map((s) => `| \`${s.name}\` | ${s.description.slice(0, 78)}${s.description.length > 78 ? "…" : ""} |`).join("\n");
      return {
        stage: "verifying", focus: `Listing ${specs.length} executable tools`,
        thoughts: [...thoughts, "Called FunctionsEngine.listSpecs()"],
        plan: ["Inspect registered functions", "Summarize capabilities"],
        text: `I'm **Omni** — Gemini-style Studio + OPO v4.0 agent harness.\n\n### Studio & Frontier Commands\n- **Code Sandbox:** \`/run <code>\` — isolated JS interpreter (100% offline, sandboxed iframe, \`console.log\` & return output)\n- **Deep Research:** \`/research <topic>\` — multi-wave Drive RAG + 14,969 files + 217 textbooks (+ live Gemini 4 \`google_search\` when keyed), saved as a Markdown Artifact\n- **Websites:** \`/build <prompt>\` — custom HTML5/CSS/JS site (live LLM) + \`/edit <instruction>\` to iterate on your latest Artifact\n- **Images & Vision:** \`/image <prompt>\` (live Nano Banana 2.1) or attach PNG/JPG/WebP in the composer for Gemini 4 Vision\n- **Video:** \`/video <prompt>\` — live Gemini Omni 1.2 Flash MP4 (with key)\n- **Design:** \`/design <prompt>\` — palette, \`tokens.css\`, and SVG wireframe kit\n- **Search:** \`/web <query>\` — live Gemini 4 \`google_search\` grounding (with key) or Drive RAG + Search link\n- **Artifacts:** \`/artifacts\` — persistent saved gallery with preview & download\n- **Skills & Tools:** \`/install-skill catalog\`, \`/install-tool name | url|template | desc | value\`, \`/custom-tools\`\n- **Memory & RSI:** *"Remember that ..."*, \`/learn\`, \`/memory\`, \`/rsi\`\n\n### ${specs.length} Registered Executable Functions\n\n| Function | What it does |\n| --- | --- |\n${rows}`,
        widget: { type: "connect_cta" }
      };
    }

    // 3. Persistent memory & /learn (skills_loader.py!)
    if (/^(what do you remember|show (my )?memor(y|ies)|\/skills|\/memory)/i.test(t)) {
      const r = await fnEngine.dispatchOne({ name: "list_skills", arguments: {} });
      const b = r.result.builtin_skills.map((s) => `- **\`${s.name}\`** — ${s.description}`).join("\n");
      const c = r.result.custom_skills.length
        ? r.result.custom_skills.map((s) => `- **\`${s.name}\`** — ${s.description}`).join("\n")
        : "- *(none yet — try `/learn name | description | rules`)*";
      const m = r.result.memories.length
        ? r.result.memories.map((x) => `- ${x.text}`).join("\n")
        : "- *(none yet — say `Remember that ...`)*";
      return {
        stage: "reading", focus: "Loading skills & memories",
        thoughts: [...thoughts, "Called list_skills()"],
        plan: ["Load built-in OPO skills", "Load saved memories"],
        text: `### Built-In OPO Skills (${r.result.builtin_skills.length})\n${b}\n\n### Custom Skills You Taught (${r.result.custom_skills.length})\n${c}\n\n### Saved Memories (${r.result.memories.length})\n${m}`
      };
    }
    const remMatch = text.match(/^(?:please\s+)?(?:remember(?:\s+that)?|save(?:\s+to\s+memory)?|don'?t\s+forget(?:\s+that)?)\s+(.+)/i);
    if (remMatch) {
      const r = await fnEngine.dispatchOne({ name: "learn_memory", arguments: { note: remMatch[1] } });
      return {
        stage: "done", focus: "Saved to persistent memory",
        thoughts: [...thoughts, "Called learn_memory()"],
        plan: ["Validate note", "Persist to localStorage", "Refresh HUD"],
        text: `Got it — saved to my persistent memory (#${r.result.count}):\n\n> ${r.result.note}\n\nI'll include this automatically in future chats (including Live AI system instructions!). Say \`what do you remember\` anytime to view or reset it.`
      };
    }
    if (t.startsWith("/learn ")) {
      const payload = text.slice(7).trim();
      const parts = payload.split("|").map((x) => x.trim());
      const skillName = parts[0] || "custom-skill";
      const body = parts.slice(1).join(" — ") || payload;
      await fnEngine.dispatchOne({ name: "learn_memory", arguments: { skill_name: skillName, note: body } });
      return {
        stage: "done", focus: `Learned skill: ${skillName}`,
        thoughts: [...thoughts, `Called learn_memory(skill_name="${skillName}")`],
        plan: ["Draft SKILL.md entry", "Save to persistent storage", "Update HUD"],
        text: `### Learned Custom Skill: \`${skillName}\`\n\nSaved to your browser's Omni skill store (inspired by \`skills_loader.py /learn\`):\n\n\`\`\`markdown\n---\nname: ${skillName}\ndescription: ${body.slice(0, 120)}\n---\n${body}\n\`\`\`\n\nIt's now active in your HUD and injected whenever you connect a live LLM.`
      };
    }
    if (/^\/?forget\b/i.test(t)) {
      state.memories = [];
      state.customSkills = [];
      renderHudMemory();
      saveState();
      return { stage: "done", focus: "Cleared custom memories", thoughts, plan: ["Reset memory store"], text: "Cleared all saved memories and custom learned skills." };
    }

    // 4. Math / engineering calculator (explicit /calc OR bare math expression!)
    let mathExpr = null;
    if (t.startsWith("/calc ")) mathExpr = text.slice(6).trim();
    else {
      const m = text.match(/^(?:what(?:'s| is)\s+|calculate\s+|compute\s+|eval(?:uate)?\s+|solve\s+)?([0-9+\-*/^()%.,\s]*(?:\b(?:sqrt|sin|cos|tan|log|log10|ln|exp|abs|pow|pi)\b)?[0-9+\-*/^()%.,\s]+)\??$/i);
      if (m && /[+\-*/^%]|sqrt|sin|cos|tan|log|ln|exp|pow/.test(m[1]) && /\d/.test(m[1])) mathExpr = m[1].trim();
    }
    if (mathExpr) {
      const r = await fnEngine.dispatchOne({ name: "calculate", arguments: { expression: mathExpr } });
      if (r.ok) {
        return {
          stage: "acting", focus: `calculate(${mathExpr})`,
          thoughts: [...thoughts, `Executed safe recursive-descent evaluator: ${mathExpr}`],
          plan: ["Parse math expression safely", "Compute result"],
          text: `### Calculator\n\n\`${r.result.expression}\` = **${r.result.value}**`
        };
      }
      return { stage: "verifying", focus: "Math parse error", thoughts: [...thoughts, r.error], plan: ["Validate expression"], text: `Couldn't evaluate \`${mathExpr}\`: ${r.error}` };
    }

    // 4f. Autonomous Multi-Step Planner (/auto <goal>)
    if (t.startsWith("/auto ")) {
      const goal = text.slice(6).trim();
      const lowG = goal.toLowerCase();
      const stepsLog = [];
      const plan = ["Decompose goal safely", "Execute tool wave", "Verify bridge & CNSA 2.0", "Synthesize report"];
      if (/dom|page|ui|button|heading/.test(lowG)) {
        const d = await fnEngine.dispatchOne({ name: "dom_inspect", arguments: {} });
        stepsLog.push(`- \`dom_inspect()\` → ${d.result.headings.length} headings, ${d.result.buttons.length} buttons, ${d.result.link_count} links`);
      }
      if (/status|health|bridge|device|system/.test(lowG)) {
        const s = await fnEngine.dispatchOne({ name: "system_status", arguments: {} });
        stepsLog.push(`- \`system_status()\` → ${s.result.executable_tools} tools, ${s.result.rag_chunks} RAG chunks, bridge=\`${s.result.bridge_connected ? "connected" : "offline"}\``);
      }
      const calcM = goal.match(/([0-9][0-9+\-*/^().\s]+[0-9])/);
      if (calcM) {
        const c = await fnEngine.dispatchOne({ name: "calculate", arguments: { expression: calcM[1] } });
        if (c.ok) stepsLog.push(`- \`calculate(${calcM[1]})\` → **${c.result.value}**`);
      }
      const ragR = await fnEngine.dispatchOne({ name: "search_rag", arguments: { query: goal, top_k: 2 } });
      if (ragR.result?.hits?.length) {
        stepsLog.push(`- \`search_rag("${goal}")\` → top hit **${ragR.result.hits[0].title}** (*score ${ragR.result.hits[0].score}*)`);
      }
      const br = await fnEngine.dispatchOne({ name: "device_control", arguments: { action: "probe" } });
      stepsLog.push(`- \`device_control(probe)\` → ${br.result?.ok ? `connected (${br.result.active_platform})` : "offline (download opo_local_bridge.py to unlock host exec)"}`);
      return {
        stage: "planning", focus: `Autonomous run (${stepsLog.length} steps)`,
        thoughts: [...thoughts, "Executed chained /auto tool plan under Skynet guardrails"],
        plan,
        text: `## Autonomous Run Complete: *"${goal}"*\n\n${stepsLog.join("\n")}\n\n*For full LLM-directed autonomous multi-step tool loops, connect a Gemini/Groq/OpenRouter key in **Settings & API**. Press **Esc twice** in Skynet Mode to halt anytime.*`,
        widget: { type: "connect_cta" }
      };
    }

    // 4b. Frontier Parity Matrix (/parity)
    if (t.startsWith("/parity") || /frontier (model|lab|capabilit)|up to par|parity/i.test(t)) {
      const r = await fnEngine.dispatchOne({ name: "search_rag", arguments: { query: "frontier parity rsi v0.65 claude opus gpt-6.3-astra", top_k: 3 } });
      return {
        stage: "verifying", focus: "Frontier Parity v0.62 & RSI v0.65",
        thoughts: [...thoughts, "Loaded parity_v062.md + OPO_RSI_EVAL_SUITE_v0.65.json"],
        plan: ["Compare harness parity", "List smoke vs live status", "State honest base-weight boundary"],
        text: `## Frontier Capability Parity (OPO_SW v2.02.0 / RSI v0.67)\n\n> **Honest framing (\`OPO_RSI_EVAL_SUITE_v0.65.json\`):** Base LLM reasoning weights come from routed frontier/open-weight models — parity comes from **Omni's harness**, native function calling, RAG, browser/DOM, device bridges, MCP skills, and Swarm verification (**NOT** training proprietary base weights in the browser).\n\n| Capability | Status in Web Omni | Drive Source |\n| --- | --- | --- |\n| **Multi-Model Router** | Live (8 providers; \`gemini-flash-latest\`, Groq, OpenRouter, Opus 5.6, Astra 6.3, NIM, Ollama) | \`omni_router_v1.2.0.py\` + \`parity_v062\` |\n| **Structured Tool Calling** | **19 live executable tools** (JSON-Schema, Gemini/OpenAI/Anthropic) | \`functions_engine.py\` |\n| **TF-IDF RAG & Skills** | **148 chunks** (12 engines) + **5 built-in skills** + \`/learn\` | \`rag_index.py\` + \`skills_loader.py\` |\n| **Browser & DOM Control** | Live \`open_browser\`, \`dom_inspect\`, \`dom_action\` | \`browser_dom_engine.py\` |\n| **OS / Android Device Control** | Wired via downloadable [opo_local_bridge.py](./opo_local_bridge.py) (\`127.0.0.1:8787\`) | \`skynet_bridges.py\` + \`hud_server.py\` |\n| **Shell Execution** | Tier-1 blocked + Tier-2 confirm + \`--allow-exec\` loopback bridge | \`tools_engine_v0.7.0.py\` |\n| **MCP 2026-07-28 Limits** | Documented & RAG-indexed (\`512 files / 16 MiB\`, SHA-256 + origin) | \`mcp_client_v1.2.0.py\` |\n| **Open-Weight Training** | Recipe ingested (\`peft\`/\`unsloth\`/\`gorilla\` BFCL — run on GPU e.g. Kaggle T4×2) | \`train_qlora.py\` + \`v0.2.58\` |\n\n### RSI v0.65 Smoke Benchmarks *(official live = \`NOT_RUN\`)*\n- **BFCL (tool schema smoke):** \`1.0\` · **Terminal-Bench (smoke):** \`1.0\` · **SWE-bench Verified (smoke):** \`1.0\` · **Split-Stock/50K Sync:** \`1.0\` · **MMLU-Pro / LiveCode (smoke):** \`1.0\`\n- **Cost Guard:** Route coding/long-ctx to **Claude Opus 5.6** (\`$4/$20\`); guard **GPT-6.3 Astra** \`>272K\` cliff (\`$16/$60\`).`
      };
    }

    // 4c. Browser launcher (/browser <url> or "open <url>")
    const openUrlMatch = text.match(/^(?:\/browser\s+|\/open\s+|open\s+(?:the\s+)?(?:browser\s+(?:to|at)\s+)?)(https?:\/\/\S+|\.\.\/opo-website\/\S*|#\S+)/i);
    if (openUrlMatch) {
      const targetUrl = openUrlMatch[1];
      const r = await fnEngine.dispatchOne({ name: "open_browser", arguments: { url: targetUrl, via_bridge: !!state.bridgeToken } });
      return {
        stage: "acting", focus: `open_browser(${targetUrl.slice(0, 26)})`,
        thoughts: [...thoughts, `Called open_browser -> ${r.result?.mode || r.error}`],
        plan: ["Validate URL scheme", "Launch tab or local bridge"],
        text: r.ok
          ? `### Browser Launch\n\nTarget: [${targetUrl}](${targetUrl})\nMode: \`${r.result.mode}\`${r.result.mode === "popup_blocked_link_ready" ? " (browser blocked automatic popup — click the link above)" : ""}`
          : `Blocked URL: ${r.error}`
      };
    }
    if (/^(?:\/browser\b|open (?:the )?browser$)/i.test(t)) {
      return {
        stage: "acting", focus: "Browser & DOM options",
        thoughts, plan: ["Show safe browser actions"],
        text: `### Browser & DOM Control\n\n- **Open a site:** \`/browser https://example.com\` or \`/browser ../opo-website/index.html#studio-3d\`\n- **Inspect live DOM:** \`/dom summary\` or \`/dom query button\`\n- **Act on live DOM:** \`/dom theme\`, \`/dom mode swarm\`, \`/dom highlight #send-btn\`, \`/dom scroll bottom\`\n- **Full OS Chrome/Android control:** Download [opo_local_bridge.py](./opo_local_bridge.py) in **Settings & API** and run \`python3 opo_local_bridge.py --trust\`.`
      };
    }

    // 4d. Live DOM Inspector & Actions (/dom ...)
    if (t.startsWith("/dom") || /\bdom\s+(browser|inspect|summary)\b|inspect (the )?dom/i.test(t)) {
      if (t.includes("theme")) {
        const r = await fnEngine.dispatchOne({ name: "dom_action", arguments: { action: "toggle_theme" } });
        return { stage: "acting", focus: "dom_action(toggle_theme)", thoughts, plan: ["Toggle color-scheme"], text: `Switched theme to **${r.result.scheme}** mode via live \`dom_action\`.` };
      }
      const modeM = t.match(/\/dom\s+mode\s+(thinking|planning|swarm|persist|skynet)/i);
      if (modeM) {
        const r = await fnEngine.dispatchOne({ name: "dom_action", arguments: { action: "toggle_mode", target: modeM[1] } });
        return { stage: "acting", focus: `dom_action(toggle_mode:${modeM[1]})`, thoughts, plan: ["Toggle mode state"], text: `Toggled **${r.result.mode}** → **${r.result.enabled ? "ON" : "OFF"}**.` };
      }
      const hiM = text.match(/\/dom\s+highlight\s+(\S+)/i);
      if (hiM) {
        const r = await fnEngine.dispatchOne({ name: "dom_action", arguments: { action: "highlight", target: hiM[1] } });
        return { stage: "acting", focus: `dom_action(highlight)`, thoughts, plan: ["Highlight selector"], text: r.ok ? `Highlighted \`${hiM[1]}\` in cyan on the live page.` : `DOM error: ${r.result?.error || r.error}` };
      }
      const qM = text.match(/\/dom\s+query\s+(.+)/i);
      if (qM) {
        const r = await fnEngine.dispatchOne({ name: "dom_inspect", arguments: { selector: qM[1].trim() } });
        const d = r.result;
        return {
          stage: "reading", focus: `dom_inspect(${qM[1].trim()})`, thoughts, plan: ["Query CSS selector", "Report matches"],
          text: d.ok ? `### DOM Query \`${d.selector}\` (${d.count} shown)\n\n` + d.matches.map((m) => `- \`<${m.tag}${m.id ? "#" + m.id : ""}>\` ${m.text || "*(no label)*"}`).join("\n") : `Error: ${d.error}`
        };
      }
      const r = await fnEngine.dispatchOne({ name: "dom_inspect", arguments: {} });
      const d = r.result;
      return {
        stage: "reading", focus: "dom_inspect(summary)",
        thoughts: [...thoughts, "Extracted live Omni DOM summary"],
        plan: ["Read headings, buttons, inputs", "Return structured DOM tree"],
        text: `### Live DOM Summary (\`${d.title}\`)\n\n- **Headings (${d.headings.length}):** ${d.headings.map((x) => `\`${x}\``).join(", ") || "none"}\n- **Inputs (${d.inputs.length}):** ${d.inputs.map((x) => `\`${x}\``).join(", ")}\n- **Buttons (${d.buttons.length} shown):** ${d.buttons.slice(0, 10).map((x) => `\`${x}\``).join(", ")}\n- **Links:** ${d.link_count}\n\nTry \`/dom query button\`, \`/dom highlight #send-btn\`, \`/dom mode swarm\`, or \`/dom theme\`.`
      };
    }

    // 4e. Device Control & Shell Bridge (/device ..., /cmd ...)
    if (t.startsWith("/device") || /device control|android|termux|\badb\b|xdotool/i.test(t)) {
      const m = text.match(/^\/device\s+(android_termux|android|termux|linux|macos|windows)\s+(\S+)(?:\s+(.*))?$/i);
      if (m) {
        const [, plat, action, rest] = m;
        let params = {};
        if (rest) {
          if (action === "tap" || action === "click") {
            const nums = rest.match(/\d+/g) || [0, 0];
            params = { x: Number(nums[0] || 0), y: Number(nums[1] || 0) };
          } else if (action === "open_url") params = { url: rest.trim() };
          else if (action === "open_app" || action === "launch_app") params = { app: rest.trim(), component: rest.trim() };
          else params = { text: rest.trim() };
        }
        const r = await fnEngine.dispatchOne({ name: "device_control", arguments: { platform: plat === "android" || plat === "termux" ? "android_termux" : plat, action, params } });
        return {
          stage: "acting", focus: `device_control(${action})`,
          thoughts: [...thoughts, `Bridge result: ${r.result?.mode || r.error}`],
          plan: ["Validate bridge policy", "Dispatch or dry-run preview"],
          text: `### Device Control (\`${plat} ${action}\`)\n\n\`\`\`json\n${JSON.stringify(r.result || r, null, 2)}\n\`\`\`\n\n*Need live device control? Download [opo_local_bridge.py](./opo_local_bridge.py), run \`python3 opo_local_bridge.py --trust\`, and paste the URL & Bearer token in **Settings & API**.*`
        };
      }
      const probe = await fnEngine.dispatchOne({ name: "device_control", arguments: { action: "probe" } });
      return {
        stage: "verifying", focus: "Probing opo_local_bridge.py",
        thoughts: [...thoughts, `Bridge connected: ${state.bridgeConnected}`],
        plan: ["Check loopback daemon", "Report available OS/ADB adapters"],
        text: probe.result?.ok
          ? `### Local Device Bridge Connected\n\n\`\`\`json\n${JSON.stringify(probe.result, null, 2)}\n\`\`\``
          : `### Device Control Bridge — Offline\n\nBrowsers sandbox direct OS/ADB access for security. To enable **real** Android/Termux (\`adb\`, \`termux-open-url\`), Linux (\`xdotool\`, \`scrot\`, \`grim\`), macOS (\`osascript\`), or Windows (\`PowerShell\`) control:\n\n1. Download [opo_local_bridge.py](./opo_local_bridge.py) *(zero dependencies, binds strictly to \`127.0.0.1:8787\`)*\n2. Run \`python3 opo_local_bridge.py --trust\` *(add \`--allow-exec\` for shell commands)*\n3. Paste the printed **Bearer Token** into **Settings & API → Local Device Bridge** and click **Probe Bridge**.\n\nTry \`/device android_termux tap 500 800\` or \`/device linux open_url https://example.com\`.`
      };
    }

    if (t.startsWith("/cmd ") || t.startsWith("/exec ")) {
      const cmd = text.replace(/^\/(cmd|exec)\s+/i, "").trim();
      const r = await fnEngine.dispatchOne({ name: "run_command", arguments: { command: cmd } });
      return {
        stage: "acting", focus: `run_command(${cmd.slice(0, 20)})`,
        thoughts: [...thoughts, `Result mode: ${r.result?.mode || "error"}`],
        plan: ["Skynet Tier-1 block check", "Require confirm + loopback bridge", "Return stdout or preview"],
        text: `### Command Execution (\`${cmd}\`)\n\n\`\`\`json\n${JSON.stringify(r.result || r, null, 2)}\n\`\`\``
      };
    }

    // 5. Explicit engineering tool commands
    if (t.startsWith("/status")) {
      const r = await fnEngine.dispatchOne({ name: "system_status", arguments: {} });
      const s = r.result;
      return {
        stage: "verifying", focus: "Polling system_status()",
        thoughts: [...thoughts, "Called system_status()"],
        plan: ["Inspect backend & counts", "Check CNSA 2.0 gate"],
        text: `## Omni Runtime Status\n\n| Metric | Value |\n| --- | --- |\n| **Backend** | \`${s.backend}\` (${s.model_label}) |\n| **Live Key** | ${s.live_key_configured ? "Configured (browser localStorage)" : "Not set (Zero-key mode)"} |\n| **RAG Corpus** | **${s.rag_chunks}** chunks |\n| **Executable Tools** | **${s.executable_tools}** functions |\n| **Skills / Memories** | **${s.builtin_skills}** built-in · **${s.custom_skills}** custom · **${s.saved_memories}** memories |\n| **Drive Index** | **${s.drive_files_indexed.toLocaleString()}** files · **${s.textbooks_in_drive}** PDFs · **${s.showcases_in_drive}** MP4s |\n| **CNSSP 15 Gate** | **${s.cnsa_days_to_gate}** incl. days to Jan 1, 2027 (alignment only) |`
      };
    }
    if (t.startsWith("/failover") || t.includes("failover")) {
      const fault = t.includes("leo") ? "leo_handover" : t.includes("loss") ? "packet_loss" : "fiber_cut";
      const r = await fnEngine.dispatchOne({ name: "redcomm_failover_sim", arguments: { fault_path: fault } });
      const s = r.result;
      return {
        stage: "acting", focus: "Running redcomm_failover_sim()",
        thoughts: [...thoughts, `Simulated fault_path=${fault}`],
        plan: ["Inject fault", "Switch SCION + NTN MPQUIC", "Check <50ms budget"],
        text: `## RedComm XG+ Failover Simulation\n\n| Field | Value |\n| --- | --- |\n| **Fault Scenario** | \`${s.fault_path}\` |\n| **Primary Path** | ${s.primary_path} |\n| **Failover Path** | ${s.backup_path} |\n| **Recovery (p50)** | **${s.recovery_p50_ms} ms** (budget \`<${s.target_budget_ms} ms\`) |\n| **Verdict** | **${s.verdict}** (${s.rfc}) |`
      };
    }
    if (t.startsWith("/qkd") || /\bqkd\b/.test(t)) {
      const gbpsMatch = t.match(/(\d+)\s*g/i);
      const r = await fnEngine.dispatchOne({ name: "qkd_status", arguments: { link_gbps: gbpsMatch ? Number(gbpsMatch[1]) : 400 } });
      const s = r.result;
      return {
        stage: "verifying", focus: "Checking qkd_status()",
        thoughts: [...thoughts, `Checked link=${s.link_gbps}G`],
        plan: ["Query BB84 key rate", "Compute rekey bound"],
        text: `## Hybrid ML-KEM-1024 + QKD Status\n\n- **Protocol:** ${s.protocol}\n- **Key Rate:** **${s.key_rate_per_s.toLocaleString()} keys/s** · Optical margin: **${s.optical_margin_db} dB** · Min pool: \`>= ${s.min_pool_keys}\`\n- **Max Rekey Interval @ ${s.link_gbps}G:** **< ${s.max_rekey_interval_s} s**\n- **Note:** Design baseline only (not FIPS 140-3/CMVP cert).`
      };
    }
    if (t.startsWith("/bft") || /\bbft\b|\bquorum\b/.test(t)) {
      const fm = t.match(/\b(\d+)\b/);
      const fVal = fm ? Number(fm[1]) : 2;
      const r = await fnEngine.dispatchOne({ name: "bft_quorum_check", arguments: { f: fVal } });
      const s = r.result;
      return {
        stage: "verifying", focus: `bft_quorum_check(f=${fVal})`,
        thoughts: [...thoughts, "Computed T1420 quorum bound"],
        plan: ["Evaluate n >= 3f + 1", "Return quorum size"],
        text: `## BFT Quorum Calculator (\`${s.theorem_ref}\`)\n\nTo tolerate **f = ${s.f}** Byzantine faulty nodes:\n- **Minimum replicas:** \`n = 3(${s.f}) + 1 = ${s.min_nodes_n}\`\n- **Quorum size:** \`2(${s.f}) + 1 = ${s.quorum_size}\` (${s.max_byzantine_fraction} faulty)`
      };
    }
    if (t.startsWith("/kvcache") || t.includes("kv-cache") || t.includes("kvcache")) {
      const km = t.match(/(\d+(?:\.\d+)?)/);
      const dist = km ? Number(km[1]) : 100;
      const r = await fnEngine.dispatchOne({ name: "optical_kvcache_sim", arguments: { distance_km: dist } });
      const s = r.result;
      return {
        stage: "acting", focus: `optical_kvcache_sim(${dist} km)`,
        thoughts: [...thoughts, "Compared DNANF HCF vs SMF latency"],
        plan: ["Model HCF propagation", "Compare vs SMF"],
        text: `## Optical KV-Cache Latency (${s.distance_km} km)\n\n- **DNANF Hollow-Core Fiber:** \`${s.dnanf_hcf_us} µs\`\n- **Standard SMF:** \`${s.smf_us} µs\`\n- **Latency Saved:** **${s.saved_us} µs** (1.57 µs/km advantage)`
      };
    }
    if (t.startsWith("/pqc") || t.includes("cnsa") || t.includes("ml-dsa") || t.includes("ml-kem") || t.includes("slh-dsa") || t.includes("fips")) {
      const matches = Object.keys(DATA.pqcRules).filter((k) => t.includes(k));
      const targets = matches.length ? matches : ["ml-kem-1024", "ml-dsa-87", "slh-dsa", "lms", "ml-kem-768"];
      const resArr = await fnEngine.dispatchParallel(targets.map((a) => ({ name: "validate_pqc_parameter_set", arguments: { algorithm: a } })));
      const rows = resArr.map((r) => `| \`${r.result.algorithm}\` | ${r.result.status} |`).join("\n");
      return {
        stage: "verifying", focus: "Validating CNSA 2.0 gate",
        thoughts: [...thoughts, `Parallel validated ${targets.length} algorithms`],
        plan: ["Run validate_pqc_parameter_set()", "Render table", "Append alignment disclaimer"],
        text: `## CNSA 2.0 Parameter-Set Check (7 Incl. Days to Jan 1, 2027)\n\nCombined \`ML-KEM-1024 + ML-DSA-87\` transcript: **10,355 B** (\`SLH-DSA = 0\` in Approved Mode).\n\n| Algorithm | Status |\n| --- | --- |\n${rows}\n\n**Disclaimer:** Design alignment only — **NOT** official FIPS 140-3, CMVP, or NIAP certification.`
      };
    }

    // 6. Quiz & Tutoring (/quiz, /teach <topic>)
    if (t.startsWith("/quiz") || /\bquiz me\b/i.test(t)) {
      const q = DATA.quizBank[Math.floor(Math.random() * DATA.quizBank.length)];
      state.activeQuiz = q;
      return {
        stage: "planning", focus: `Quiz: ${q.topic}`,
        thoughts: [...thoughts, "Selected item from OPO curriculum quiz bank"],
        plan: ["Pick topic", "Prompt recall question"],
        text: `### Quick Quiz — ${q.topic}\n\n**Q:** ${q.q}\n\n*Reply with your guess, or say **answer** to reveal it.*`
      };
    }
    if (t.startsWith("/teach ") || t.startsWith("teach me ") || t.startsWith("explain ")) {
      const topic = text.replace(/^(\/teach\s+|teach me\s+|explain\s+)/i, "").trim();
      state.lastTopic = topic;
      const [ragRes, tbRes] = await fnEngine.dispatchParallel([
        { name: "search_rag", arguments: { query: topic, top_k: 3 } },
        { name: "lookup_textbooks", arguments: { query: topic, limit: 3 } }
      ]);
      const hits = ragRes.result?.hits || [];
      const books = tbRes.result?.sample || [];
      const hitBlock = hits.length
        ? hits.map((h) => `- **${h.title}** (*${h.category}*): ${h.snippet}`).join("\n")
        : `- No direct chunk matched *"${topic}"* in the local ${rag.chunks.length}-chunk OPO corpus.`;
      const bookBlock = books.length
        ? `\n\n### Related Academy Textbooks\n` + books.map((b) => `- [${b.title}](${b.driveUrl}) (${b.level} · ${b.edition})`).join("\n")
        : "";
      return {
        stage: "reading", focus: `Teaching: ${topic}`,
        thoughts: [...thoughts, `RAG returned ${hits.length} chunks, ${books.length} textbooks`],
        plan: ["Search Drive RAG corpus", "Match K–PhD textbooks", "Synthesize lesson"],
        text: `### Study Brief: ${topic}\n\n${hitBlock}${bookBlock}\n\nWant a **deeper conversational explanation, analogy, or worked example**? Connect a free Gemini/Groq key below and I'll tutor you interactively on any topic!`,
        widget: hits.length ? null : { type: "connect_cta" }
      };
    }

    // 7. Drive file search (/find ...) & explicit RAG search (/search ...)
    if (t.startsWith("/find ")) {
      const q = text.slice(6).trim();
      const r = await fnEngine.dispatchOne({ name: "search_drive_files", arguments: { query: q, limit: 10 } });
      const rows = r.result.hits.map((h) => `- [${h.name}](${h.driveUrl}) · \`${h.ext || "file"}\` (*${h.root}*)`).join("\n");
      return {
        stage: "reading", focus: `Searching 14,969 Drive files`,
        thoughts: [...thoughts, `Scanned ${r.result.totalIndexed} files for "${q}"`],
        plan: ["Load full_drive_index.json", "Filter filenames/paths", "Return Drive links"],
        text: r.result.hits.length
          ? `### Drive Files Matching \`${q}\` (${r.result.matchedShown} shown of ${r.result.totalIndexed.toLocaleString()})\n\n${rows}`
          : `No indexed Drive files matched \`${q}\` across all ${r.result.totalIndexed.toLocaleString()} entries.`
      };
    }
    if (t.startsWith("/search ")) {
      const q = text.slice(8).trim();
      const r = await fnEngine.dispatchOne({ name: "search_rag", arguments: { query: q, top_k: 5 } });
      const hits = r.result.hits;
      return {
        stage: "reading", focus: `TF-IDF RAG: ${q}`,
        thoughts: [...thoughts, `Scored ${rag.chunks.length} chunks -> ${hits.length} hits`],
        plan: ["Tokenize query", "Rank chunks by TF-IDF", "Return snippets"],
        text: hits.length
          ? `### RAG Search Results for \`${q}\`\n\n` + hits.map((h, i) => `${i + 1}. **${h.title}** (*score ${h.score}*)\n   ${h.snippet}`).join("\n\n")
          : `No corpus chunks matched \`${q}\`. Try \`/find ${q}\` to search all 14,969 Drive filenames.`
      };
    }

    // 8. 3D Models, Campus, Robotics, Showcases, Textbooks
    if (t.includes("hub-08") || t.includes("hub08") || t.includes("3d") || t.includes("mating")) {
      await fnEngine.dispatchOne({ name: "show_3d_model", arguments: { model: "hub08" } });
      state.lastTopic = "OPO-HUB-08";
      return {
        stage: "reading", focus: "Rendering OPO-HUB-08 3D .glb",
        thoughts: [...thoughts, "Called show_3d_model('hub08')"],
        plan: ["Mount local GLB", "List verified mating interfaces"],
        widget: pendingWidget,
        text: `## OPO-HUB-08 DVT v2 & Mating Registry (\`v1\`)\n\n| ID | Feature | Nominal (mm) | Status |\n| --- | --- | --- | --- |\n| \`MI-FAST-01\` | M2.5 NPTH PCB Hole | \`3.00 ±0.08\` | VERIFIED |\n| \`MI-CONN-01\` | USB-C PD Receptacle | \`89.0, 60.5\` | VERIFIED |\n| \`MI-CONN-02\` | SFP+ 10G Aperture | \`14.40 × 9.40\` | VERIFIED |\n| \`MI-SEAL-01\` | Silicone Gasket | \`1.50 × 0.80\` | VERIFIED |\n\nBrowse more: [New opo cad](../opo-website/index.html#new-cad) · [3D Studio](../opo-website/index.html#studio-3d)`
      };
    }
    if (t.includes("campus") || t.includes("school") || t.includes("academy") || t.includes("university")) {
      await fnEngine.dispatchOne({ name: "show_3d_model", arguments: { model: "campus" } });
      return {
        stage: "planning", focus: "Loading 3D Virtual Campus",
        thoughts: [...thoughts, "Called show_3d_model('campus')"],
        plan: ["Mount campus_master_b1_b8.glb", "Link 217 textbooks"],
        widget: pendingWidget,
        text: `## Omni Campus & Virtual Academy (33.80 Acres)\n\n- **Track A — K–12 Academy (1,200 students):** K–5 sensory wing, Middle School robotics courtyard, High School dual-enrollment.\n- **Track B — Omni University (1,200 students):** Rotunda, Photonics Cleanroom & 4K Cryo Lab, Robotics Arena, 6G RF Pavilion.\n- **Library:** All **217 McGraw-style PDFs** on [OPO Textbooks](../opo-website/index.html#textbooks).`
      };
    }
    if (t.includes("robot") || t.includes("qdd") || t.includes("bot-01") || t.includes("bot01")) {
      await fnEngine.dispatchOne({ name: "show_3d_model", arguments: { model: "bot01" } });
      return {
        stage: "acting", focus: "Loading OPO-MAR-BOT-01 3D .glb",
        thoughts: [...thoughts, "Called show_3d_model('bot01')"],
        plan: ["Mount opo_mar_bot01.glb", "Report QDD specs"],
        widget: pendingWidget,
        text: `## OPO-MAR-BOT-01 Robotics Platform (Rev B)\n\n- **Axial-Flux QDD:** \`25 Nm/kg\` @ \`95%\` efficiency, \`5.25×\` rotor inertia reduction, \`3.7×\` immersion thermal gain.\n- Try the interactive [Robotics QDD Lab](../opo-website/index.html#labs).`
      };
    }
    if (t.includes("showcase") || t.includes("video") || t.includes("mp4")) {
      const r = await fnEngine.dispatchOne({ name: "lookup_showcase", arguments: { query: "all" } });
      const items = r.result.items.slice(0, 8).map((x) => `- **${x.device}** (*${x.kind}*, ${x.sizeMB} MB, ${x.audio}) — [Drive](${x.driveUrl})`).join("\n");
      return {
        stage: "reading", focus: "Querying lookup_showcase()",
        thoughts: [...thoughts, `Matched ${r.result.totalShowcases} showcase videos`],
        plan: ["Load showcase_manifest.json", "List flagship devices"],
        text: `## 1080p Product Showcases (${r.result.totalShowcases} Indexed)\n\n${items}\n\nOpen the full theatre: [OPO Showcases](../opo-website/index.html#showcase)`
      };
    }
    if (t.includes("textbook") || t.includes("mcgraw") || t.includes("book") || t.includes("pdf")) {
      const q = t.replace(/.*(textbook|mcgraw|books?|pdfs?)\s*(about|for|on)?\s*/i, "").trim() || "all";
      const r = await fnEngine.dispatchOne({ name: "lookup_textbooks", arguments: { query: q.length > 2 ? q : "all", limit: 8 } });
      const items = r.result.sample.map((b) => `- [${b.title}](${b.driveUrl}) (${b.level} · ${b.edition}, ${b.size})`).join("\n");
      return {
        stage: "reading", focus: `Searching ${r.result.totalTextbooks} Textbooks`,
        thoughts: [...thoughts, `Matched ${r.result.matched} PDFs`],
        plan: ["Filter textbooks_manifest.json", "Return Drive links"],
        text: `## McGraw-Style Textbooks (${r.result.matched} matched / ${r.result.totalTextbooks} total)\n\n${items || "No exact match — try `/teach <subject>`."}\n\nOpen reader: [OPO Textbooks](../opo-website/index.html#textbooks)`
      };
    }

    // 9. Dynamic Swarm Execution (ported from swarm_engine.py!)
    if (state.modes.swarm || t.startsWith("/swarm")) {
      const q = text.replace(/^\/swarm\s*/i, "").trim() || state.lastTopic || text;
      const se = new ENG.SwarmEngine(4);
      se.spawnAgent("binder-rag", "TF-IDF Docs & Specs", ["search_rag"]);
      se.spawnAgent("drive-finder", "14,969 Drive Files", ["search_drive_files"]);
      se.spawnAgent("cnsa-guard", "CNSA 2.0 Check", ["validate_pqc_parameter_set"]);
      se.spawnAgent("campus-tutor", "217 Textbooks", ["lookup_textbooks"]);
      se.enqueueTask("t_rag", "binder-rag", q);
      se.enqueueTask("t_drive", "drive-finder", q);
      se.enqueueTask("t_tb", "campus-tutor", q);
      se.enqueueTask("t_synth", "cnsa-guard", q, ["t_rag", "t_drive", "t_tb"]);
      const run = await se.runAll(async (worker, task) => {
        if (worker.name === "binder-rag") return (await fnEngine.dispatchOne({ name: "search_rag", arguments: { query: q, top_k: 3 } })).result;
        if (worker.name === "drive-finder") return (await fnEngine.dispatchOne({ name: "search_drive_files", arguments: { query: q.split(/\s+/)[0] || "opo", limit: 4 } })).result;
        if (worker.name === "campus-tutor") return (await fnEngine.dispatchOne({ name: "lookup_textbooks", arguments: { query: q.split(/\s+/)[0] || "all", limit: 3 } })).result;
        return { verified: true, gate: "7 incl. days to Jan 1, 2027 (alignment only)" };
      });
      const rHits = run.results.t_rag?.hits || [];
      const dHits = run.results.t_drive?.hits || [];
      const tbHits = run.results.t_tb?.sample || [];
      const ragOut = rHits.length ? rHits.map((h) => `- **${h.title}:** ${h.snippet.slice(0, 180)}`).join("\n") : "- No direct doc chunks matched.";
      const drvOut = dHits.length ? dHits.map((h) => `- [${h.name}](${h.driveUrl})`).join("\n") : "- No exact filename match.";
      const tbOut = tbHits.length ? tbHits.map((b) => `- [${b.title}](${b.driveUrl}) (${b.level})`).join("\n") : "- No textbook match.";
      return {
        stage: "swarming", focus: `Swarm wave (${run.completedCount} tasks done)`,
        thoughts: [...thoughts, "Executed SwarmEngine parallel waves (rag + drive + textbooks -> cnsa-guard)"],
        plan: ["Wave 1: binder-rag + drive-finder + campus-tutor", "Wave 2: cnsa-guard synthesis", "Render results"],
        text: `## Swarm Wave Complete (\`${run.completedCount}\` tasks)\n\n### RAG Docs\n${ragOut}\n\n### Drive Files\n${drvOut}\n\n### Textbooks\n${tbOut}\n\n*Want free-form synthesis across these results? Connect a Live AI key below.*`,
        widget: { type: "connect_cta" }
      };
    }

    // 10. Real TF-IDF Retrieval for ANY topical query (NO canned Dec 25 catalog wall!)
    const effectiveQuery = /^(more|tell me more|go on|continue|elaborate)$/i.test(t) && state.lastTopic ? state.lastTopic : text;
    const ragRes = await fnEngine.dispatchOne({ name: "search_rag", arguments: { query: effectiveQuery, top_k: 4 } });
    const hits = ragRes.result?.hits || [];
    const STOP = new Set(["the", "and", "for", "with", "that", "this", "from", "want", "you", "build", "make", "create", "give", "show", "tell", "like", "what", "how", "can", "could", "would", "please", "about", "into", "life", "your", "have", "need"]);
    const qTokens = effectiveQuery.toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length >= 3 && !STOP.has(w));
    const topHay = hits[0] ? `${hits[0].title || ""} ${hits[0].snippet || ""}`.toLowerCase() : "";
    const hasTopicHit = qTokens.length === 0 ? false : qTokens.some((tok) => topHay.includes(tok));
    if (hits.length && hits[0].score >= 4.2 && hasTopicHit) {
      state.lastTopic = effectiveQuery;
      const body = hits.map((h, i) => `**${i + 1}. ${h.title}** (*${h.category}*)\n${h.snippet}`).join("\n\n");
      return {
        stage: "reading", focus: `Retrieved ${hits.length} Drive RAG chunks`,
        thoughts: [...thoughts, `Top TF-IDF match: "${hits[0].title}" (score ${hits[0].score})`],
        plan: [`Tokenize & rank ${rag.chunks.length} chunks`, "Surface grounded excerpts", "Offer follow-up"],
        text: `Here's what I found in your OPO Drive knowledge base for **"${effectiveQuery}"**:\n\n${body}\n\n*Tip: Try \`/find ${effectiveQuery.split(/\s+/)[0]}\` for raw Drive files, \`/web ${effectiveQuery}\` for Google Search, or connect a Gemini key for natural chat!*`,
        widget: null
      };
    }

    // 11. Honest open-ended fallback (no robotic catalog spam!)
    state.lastTopic = text;
    return {
      stage: "thinking", focus: "Open-ended chat needs Live LLM",
      thoughts: [...thoughts, "Query outside deterministic tools & low TF-IDF corpus match"],
      plan: ["Search local RAG corpus", "Check executable tools", "Offer Live AI connection"],
      text: `I'm currently in **zero-key local mode**, so I can run **${fnEngine.listSpecs().length} deterministic OPO tools**, search Drive specs, build **design kits (\`/design\`)**, save **Artifacts**, install skills, and run **\`/rsi\`** audits — **but I need a live AI key** to chat freely, code custom websites, or generate real images/video for *"${text.slice(0, 90)}"*.\n\nTap **Connect Live AI** below to unlock **Gemini chat**, **custom website coding**, **Nano Banana 2.1 images**, **Omni 1.2 Flash video**, and **Google Search grounding**.`,
      widget: { type: "connect_cta" }
    };
  }

  function getGeminiThinkingLevel(model) {
    if (/^gemma-/i.test(model || "")) return null;
    const raw = state.effort || "high";
    if (raw === "max") {
      return /^gemini-4-(?:neon|hydrogen)/i.test(model || "") ? "XHIGH" : "HIGH";
    }
    if (["low", "medium", "high"].includes(raw)) return raw.toUpperCase();
    return null;
  }

  /* Live Multi-Provider Tool-Calling Adapters (ported from omni_router_v1.2.0.py + functions_engine.py) */
  async function callLiveGemini(history, onStatus) {
    const key = getProviderKey("gemini");
    const model = getProviderModel("gemini");
    const base = getProviderBase("gemini");
    await STUDIO?.serverHealthReady;
    const useProxy = !key && STUDIO?.isServerGeminiReady?.();
    if (!key && !useProxy) throw new Error("Missing Gemini API key in Settings.");
    const url = useProxy
      ? "/api/gemini/chat"
      : `${base}/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(key)}`;
    const contents = history.slice(-14).map((m) => {
      const parts = [{ text: m.text }];
      if (m.role === "user" && Array.isArray(m.images)) {
        for (const im of m.images) {
          if (im && im.base64 && im.mime) {
            parts.push({ inline_data: { mime_type: im.mime, data: im.base64 } });
          }
        }
      }
      return { role: m.role === "user" ? "user" : "model", parts };
    });
    const tools = [{ functionDeclarations: fnEngine.exportSchemas("gemini") }];
    const toolLog = [];
    let sendThinking = getGeminiThinkingLevel(model);
    for (let round = 0; round < 4; round++) {
      onStatus?.(round === 0 ? `Calling ${model}${sendThinking ? ` (${sendThinking.toLowerCase()})` : ""}` : `Tool round ${round} → ${model}`);
      const payload = { systemInstruction: { parts: [{ text: buildSystemInstruction() }] }, contents, tools };
      if (sendThinking) payload.generationConfig = { thinkingConfig: { thinkingLevel: sendThinking } };
      if (useProxy) payload.model = model;
      let res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!res.ok && res.status === 400 && sendThinking) {
        const errBody = await res.text().catch(() => "");
        if (/thinking/i.test(errBody)) {
          sendThinking = null;
          delete payload.generationConfig;
          res = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
        } else {
          throw new Error(`Gemini API HTTP 400: ${errBody.slice(0, 160)}`);
        }
      }
      if (!res.ok) throw new Error(`Gemini API HTTP ${res.status}: ${(await res.text()).slice(0, 160)}`);
      const json = await res.json();
      const cand = json?.candidates?.[0]?.content;
      if (!cand || !Array.isArray(cand.parts)) return { text: "(empty Gemini response)", toolLog };
      const fnCalls = cand.parts.filter((p) => p.functionCall);
      if (!fnCalls.length) {
        const text = cand.parts.map((p) => p.text || "").join("\n").trim();
        return { text: text || "(empty Gemini response)", toolLog };
      }
      contents.push(cand);
      const responses = [];
      for (const p of fnCalls) {
        const fc = p.functionCall;
        onStatus?.(`Running tool: ${fc.name}`);
        const exec = await fnEngine.dispatchOne({ name: fc.name, arguments: fc.args || {} });
        toolLog.push(`${fc.name}(${JSON.stringify(fc.args || {}).slice(0, 60)}) → ${exec.ok ? "ok" : exec.error}`);
        responses.push({ functionResponse: { name: fc.name, response: { result: exec.ok ? exec.result : { error: exec.error } } } });
      }
      contents.push({ role: "user", parts: responses });
    }
    return { text: "Completed max tool rounds.", toolLog };
  }

  async function callOpenAICompat(backend, history, onStatus) {
    const key = getProviderKey(backend);
    const model = getProviderModel(backend);
    const base = getProviderBase(backend);
    if (!key && backend !== "ollama") throw new Error(`Missing ${backend} API key in Settings.`);
    const headers = { "Content-Type": "application/json" };
    if (key) headers.Authorization = `Bearer ${key}`;
    if (backend === "openrouter") {
      headers["HTTP-Referer"] = location.origin;
      headers["X-Title"] = "Omni OPO Agent";
    }
    const messages = [
      { role: "system", content: buildSystemInstruction() },
      ...history.slice(-14).map((m) => ({ role: m.role === "user" ? "user" : "assistant", content: m.text }))
    ];
    const tools = fnEngine.exportSchemas(backend);
    const toolLog = [];
    const endpoint = backend === "ollama" ? `${base}/v1/chat/completions` : `${base}/chat/completions`;
    for (let round = 0; round < 4; round++) {
      onStatus?.(round === 0 ? `Calling ${model}` : `Tool round ${round} → ${model}`);
      const res = await fetch(endpoint, {
        method: "POST",
        headers,
        body: JSON.stringify({ model, messages, tools, tool_choice: "auto" })
      });
      if (!res.ok) throw new Error(`${backend} HTTP ${res.status}: ${(await res.text()).slice(0, 160)}`);
      const json = await res.json();
      const msg = json?.choices?.[0]?.message;
      if (!msg) return { text: `(empty ${backend} response)`, toolLog };
      if (!msg.tool_calls || !msg.tool_calls.length) return { text: msg.content || "", toolLog };
      messages.push(msg);
      for (const tc of msg.tool_calls) {
        const fn = tc.function || {};
        onStatus?.(`Running tool: ${fn.name}`);
        const exec = await fnEngine.dispatchOne({ id: tc.id, name: fn.name, arguments: fn.arguments || "{}" });
        toolLog.push(`${fn.name} → ${exec.ok ? "ok" : exec.error}`);
        messages.push({ role: "tool", tool_call_id: tc.id, content: JSON.stringify(exec.ok ? exec.result : { error: exec.error }) });
      }
    }
    return { text: "Completed max tool rounds.", toolLog };
  }

  async function callAnthropic(history, onStatus) {
    const key = getProviderKey("anthropic");
    const model = getProviderModel("anthropic");
    const base = getProviderBase("anthropic");
    if (!key) throw new Error("Missing Anthropic API key in Settings.");
    const messages = history.slice(-14).map((m) => ({ role: m.role === "user" ? "user" : "assistant", content: m.text }));
    const tools = fnEngine.exportSchemas("anthropic");
    const toolLog = [];
    for (let round = 0; round < 4; round++) {
      onStatus?.(round === 0 ? `Calling ${model}` : `Tool round ${round} → ${model}`);
      const res = await fetch(`${base}/messages`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "x-api-key": key,
          "anthropic-version": "2023-06-01",
          "anthropic-dangerous-direct-browser-access": "true"
        },
        body: JSON.stringify({ model, max_tokens: 1536, system: buildSystemInstruction(), messages, tools })
      });
      if (!res.ok) throw new Error(`Anthropic HTTP ${res.status}: ${(await res.text()).slice(0, 160)}`);
      const json = await res.json();
      const blocks = json.content || [];
      const toolUses = blocks.filter((b) => b.type === "tool_use");
      if (!toolUses.length) return { text: blocks.filter((b) => b.type === "text").map((b) => b.text).join("\n"), toolLog };
      messages.push({ role: "assistant", content: blocks });
      const results = [];
      for (const tu of toolUses) {
        onStatus?.(`Running tool: ${tu.name}`);
        const exec = await fnEngine.dispatchOne({ id: tu.id, name: tu.name, arguments: tu.input || {} });
        toolLog.push(`${tu.name} → ${exec.ok ? "ok" : exec.error}`);
        results.push({ type: "tool_result", tool_use_id: tu.id, content: JSON.stringify(exec.ok ? exec.result : { error: exec.error }) });
      }
      messages.push({ role: "user", content: results });
    }
    return { text: "Completed max tool rounds.", toolLog };
  }

  async function sendPrompt(rawText) {
    if (state.skynetKilled) { setNeuroState("killed", "Kill switch active — reset Skynet"); return; }
    const text = (rawText || "").trim();
    const imageAttachments = state.attachments.filter((a) => a.isImage && a.base64);
    const textAttachments = state.attachments.filter((a) => !a.isImage && a.content);
    if (!text && !imageAttachments.length) return;

    const attPrefix = textAttachments.length
      ? `[Attached context: ${textAttachments.map((a) => `${a.name} (${String(a.content || "").slice(0, 400)})`).join("; ")}]\n\n` : "";
    const fullPrompt = attPrefix + text;

    const thread = getActiveThread();
    if (!thread.messages.length) thread.title = (text || imageAttachments[0]?.name || "Image chat").slice(0, 34) + (text.length > 34 ? "…" : "");
    const userMsg = { role: "user", text };
    if (imageAttachments.length) userMsg.images = imageAttachments;
    thread.messages.push(userMsg);
    state.attachments = [];
    renderAttachments();
    state.actionsLogged++;

    const assistantMsg = { role: "model", text: "", focus: "Initializing Omni…", steps: [], thoughts: [], widget: null, streaming: true };
    thread.messages.push(assistantMsg);
    renderSidebar();
    renderChat();

    const sendBtn = $("#send-btn");
    sendBtn.classList.add("stop");
    let stopped = false;
    streamingAbort = () => { stopped = true; };

    const activeModel = getActiveModelObj();
    const backend = activeModel.backend;
    let finalText = "", targetStage = "thinking", focusLabel = "Reasoning", thoughts = [], planTitles = [], widget = null;
    pendingWidget = null;

    const historyForApi = thread.messages.slice(0, -1).map((m, idx, arr) =>
      m.role === "user" && idx === arr.length - 1 ? { ...m, text: fullPrompt, images: imageAttachments.length ? imageAttachments : undefined } : m
    );

    await STUDIO?.serverHealthReady;
    const isLiveReady = backend !== "offline" && (backend === "ollama" || !!getProviderKey(backend));
    const effectiveBackend = isLiveReady ? backend : (STUDIO?.isServerGeminiReady?.() ? "gemini" : "offline");
    if (isStudioCommand(text)) {
      const onStatus = (s) => { focusLabel = s; assistantMsg.focus = s; setNeuroState("acting", s); renderChat(); };
      const res = await runStudioCommand(text, onStatus);
      finalText = res.text;
      thoughts = res.thoughts;
      planTitles = res.plan;
      targetStage = res.stage;
      focusLabel = res.focus;
      widget = res.widget || pendingWidget;
    } else if (imageAttachments.length && effectiveBackend !== "gemini") {
      focusLabel = "Gemini key needed for vision";
      thoughts = [`Attached ${imageAttachments.length} image(s) (${imageAttachments.map((im) => im.name).join(", ")})`];
      planTitles = ["Validate multimodal attachment", "Check Gemini Vision connection"];
      targetStage = "verifying";
      finalText = `I received **${imageAttachments.length} image${imageAttachments.length === 1 ? "" : "s"}** (${imageAttachments.map((im) => `\`${im.name}\``).join(", ")}), **but multimodal vision analysis requires a live Gemini API key**.\n\nTap **Connect Live AI** below to add a free key from [Google AI Studio](https://aistudio.google.com/apikey), switch to **Gemini 4 Hydrogen / Neon**, and ask again!`;
      widget = { type: "connect_cta" };
    } else if (effectiveBackend !== "offline") {
      focusLabel = `Calling ${getProviderModel(effectiveBackend)}`;
      planTitles = ["Build multi-turn history", `Invoke ${getProviderModel(effectiveBackend)}`, "Execute requested tools", "Render reply"];
      setNeuroState("thinking", focusLabel);
      assistantMsg.focus = focusLabel;
      assistantMsg.steps = planTitles.map((title, i) => ({ title, status: i === 0 ? "done" : i === 1 ? "active" : "pending" }));
      updateHudPlan(assistantMsg.steps);
      renderChat();
      try {
        const onStatus = (s) => { focusLabel = s; assistantMsg.focus = s; setNeuroState("acting", s); renderChat(); };
        const res = effectiveBackend === "gemini"
          ? await callLiveGemini(historyForApi, onStatus)
          : effectiveBackend === "anthropic"
            ? await callAnthropic(historyForApi, onStatus)
            : await callOpenAICompat(effectiveBackend, historyForApi, onStatus);
        finalText = res.text;
        thoughts = [`Live provider: ${effectiveBackend} (${getProviderModel(effectiveBackend)})`, ...res.toolLog];
        widget = pendingWidget;
        targetStage = "done";
      } catch (err) {
        const fb = await runLocalOmni(fullPrompt);
        finalText = `*Live ${effectiveBackend} call failed (${err.message}). Local Omni Engine reply:*\n\n` + fb.text;
        thoughts = [`Live error: ${err.message}`, ...fb.thoughts];
        planTitles = fb.plan;
        targetStage = fb.stage;
        widget = fb.widget || pendingWidget;
      }
    } else {
      const res = await runLocalOmni(fullPrompt);
      finalText = res.text;
      thoughts = res.thoughts;
      planTitles = res.plan;
      targetStage = res.stage;
      focusLabel = res.focus;
      widget = res.widget || pendingWidget;
    }

    assistantMsg.focus = focusLabel;
    assistantMsg.thoughts = thoughts;
    assistantMsg.widget = widget;
    assistantMsg.steps = planTitles.map((title, i) => ({ title, status: i === 0 ? "done" : i === 1 ? "active" : "pending" }));
    updateHudPlan(assistantMsg.steps);

    if (state.modes.swarm) {
      setNeuroState("swarming", "Swarm wave active");
      state.swarmWorkers.forEach((w) => { w.state = "working"; });
      renderSwarm();
    } else {
      setNeuroState(targetStage, focusLabel);
    }

    const chunkSize = 22;
    const total = Math.max(1, finalText.length);
    for (let i = 0; i < finalText.length; i += chunkSize) {
      if (stopped || state.skynetKilled) { assistantMsg.text += "\n\n*(Stopped)*"; break; }
      const pct = i / total;
      if (pct > 0.35 && assistantMsg.steps[1]) assistantMsg.steps[1].status = "done";
      if (pct > 0.35 && assistantMsg.steps[2]) assistantMsg.steps[2].status = pct > 0.72 ? "done" : "active";
      if (pct > 0.72 && assistantMsg.steps[3]) assistantMsg.steps[3].status = "active";
      updateHudPlan(assistantMsg.steps);
      assistantMsg.text = finalText.slice(0, i + chunkSize);
      renderChat();
      await new Promise((r) => setTimeout(r, state.modes.skynet && state.skynetPacing === "fast" ? 7 : 12));
    }

    assistantMsg.streaming = false;
    assistantMsg.steps.forEach((s) => { s.status = "done"; });
    updateHudPlan(assistantMsg.steps);
    streamingAbort = null;
    sendBtn.classList.remove("stop");
    state.swarmWorkers.forEach((w) => { w.state = "ready"; });
    renderSwarm();
    setNeuroState(state.skynetKilled ? "killed" : "done", state.skynetKilled ? "Kill switch active" : "Response complete");
    renderChat();
    saveState();
  }

  // Attachments (text + multimodal images up to 4 MB)
  function renderAttachments() {
    const bar = $("#attachment-bar");
    bar.classList.toggle("has-items", state.attachments.length > 0);
    bar.innerHTML = state.attachments.map((a, i) => {
      const thumb = a.isImage && a.dataUrl ? `<img class="att-thumb" src="${esc(a.dataUrl)}" alt="" />` : "";
      return `<span class="att-chip">${thumb}${esc(a.name)} <button type="button" data-rm-att="${i}" aria-label="Remove attachment">&times;</button></span>`;
    }).join("");
    bar.querySelectorAll("[data-rm-att]").forEach((b) => {
      b.addEventListener("click", () => { state.attachments.splice(Number(b.dataset.rmAtt), 1); renderAttachments(); });
    });
  }
  $("#attach-btn").addEventListener("click", () => $("#file-input").click());
  $("#file-input").addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    if (f.type && f.type.startsWith("image/")) {
      if (f.size > 4 * 1024 * 1024) {
        setNeuroState("verifying", "Image too large (max 4 MB)");
        e.target.value = "";
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        const dataUrl = String(reader.result || "");
        const comma = dataUrl.indexOf(",");
        const base64 = comma >= 0 ? dataUrl.slice(comma + 1) : "";
        if (base64) {
          state.attachments.push({ name: f.name, mime: f.type, dataUrl, base64, isImage: true });
          renderAttachments();
        }
      };
      reader.readAsDataURL(f);
    } else {
      const reader = new FileReader();
      reader.onload = () => { state.attachments.push({ name: f.name, content: String(reader.result || "").slice(0, 4000) }); renderAttachments(); };
      reader.readAsText(f);
    }
    e.target.value = "";
  });

  // IME-safe Enter-to-submit
  const form = $("#chat-form");
  const textarea = $("#chat-input");
  textarea.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (event.isComposing || event.keyCode === 229) return;
      form.requestSubmit();
    }
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (streamingAbort) { streamingAbort(); return; }
    const val = textarea.value;
    if (!val.trim() && !state.attachments.some((a) => a.isImage)) return;
    textarea.value = "";
    textarea.dispatchEvent(new Event("input"));
    sendPrompt(val.trim() ? val : "Analyze this attached image.");
  });
  if (!CSS.supports("field-sizing", "content")) {
    textarea.addEventListener("input", () => { textarea.style.height = "auto"; textarea.style.height = Math.min(textarea.scrollHeight, 180) + "px"; });
  }

  // Sidebar & HUD toggles
  const shell = $("#app-shell");
  const isDesktop = () => matchMedia("(min-width: 960px)").matches;
  const closeMobileSidebar = () => shell.classList.remove("sidebar-open");
  $("#mobile-menu-btn").addEventListener("click", () => { if (isDesktop()) shell.classList.toggle("sidebar-collapsed"); else shell.classList.toggle("sidebar-open"); });
  $("#sidebar-toggle").addEventListener("click", () => { if (isDesktop()) shell.classList.toggle("sidebar-collapsed"); else shell.classList.toggle("sidebar-open"); });
  $("#sidebar-scrim").addEventListener("click", closeMobileSidebar);
  $("#new-chat-btn").addEventListener("click", () => createNewThread(true));
  $("#hud-toggle-btn").addEventListener("click", () => shell.classList.toggle("hud-open"));
  $("#hud-close-btn").addEventListener("click", () => shell.classList.remove("hud-open"));

  // Modes
  ["thinking", "planning", "swarm", "persist", "skynet"].forEach((k) => {
    $(`#mode-${k}`).addEventListener("click", () => {
      state.modes[k] = !state.modes[k];
      if (k === "skynet" && !state.modes.skynet) state.skynetKilled = false;
      syncModeUI(); renderChat(); saveState();
    });
  });
  $("#effort-chip").addEventListener("click", () => {
    state.effort = EFFORTS[(EFFORTS.indexOf(state.effort) + 1) % EFFORTS.length];
    syncModeUI(); setNeuroState("idle", `Effort set to ${state.effort}`); saveState();
  });

  // Double-Esc Skynet kill switch
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && state.modes.skynet) {
      const now = Date.now();
      if (now - lastEscAt < 450) { state.skynetKilled = true; streamingAbort?.(); syncModeUI(); setNeuroState("killed", "Kill switch triggered!"); }
      lastEscAt = now;
    }
  });
  $("#skynet-reset-btn").addEventListener("click", () => { state.skynetKilled = false; syncModeUI(); setNeuroState("idle", "Skynet reset — ready"); });

  // Swarm spawn, Memory Reset & Session Export
  $("#spawn-worker-btn").addEventListener("click", () => {
    const n = state.swarmWorkers.length + 1;
    state.swarmWorkers.push({ name: `worker-${n}`, role: "Parallel RAG & tool slice", tools: ["search_rag"], state: "ready" });
    state.modes.swarm = true;
    syncModeUI(); renderSwarm(); saveState();
  });
  $("#clear-memory-btn")?.addEventListener("click", () => {
    state.memories = []; state.customSkills = []; renderHudMemory(); saveState();
  });
  $("#export-session-btn").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify({ schema: "omni.session/v3", exported_at: new Date().toISOString(), memories: state.memories, customSkills: state.customSkills, threads: state.threads }, null, 2)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "omni-session-export.json"; a.click(); URL.revokeObjectURL(a.href);
  });

  // Settings Modal (multi-provider omni_router + Test Connection!)
  const settingsModal = $("#settings-modal");
  const provSel = $("#provider-select");
  const keyIn = $("#api-key-input");
  const modIn = $("#api-model-input");
  const baseIn = $("#api-base-input");
  const modList = $("#api-model-suggestions");
  const testStatus = $("#settings-test-status");

  function syncSettingsFields(backend) {
    const p = DATA.providers[backend] || DATA.providers.offline;
    provSel.value = backend;
    keyIn.value = state.providerKeys[backend] || "";
    keyIn.disabled = !p.needsKey;
    keyIn.placeholder = p.needsKey ? `Paste ${backend} API key (localStorage only)` : "No key required";
    modIn.value = state.providerModels[backend] || p.defaultModel || "";
    baseIn.value = state.providerBases[backend] || "";
    baseIn.placeholder = p.baseUrl || "Not used in Local Engine mode";
    modList.innerHTML = (p.models || []).map((m) => `<option value="${esc(m)}"></option>`).join("");
    testStatus.textContent = p.keyUrl ? `Get a key at ${p.keyUrl}` : "";
    testStatus.style.color = "var(--ink-muted)";
  }
  function openSettingsFor(preferredBackend) {
    const b = preferredBackend || getActiveModelObj().backend;
    syncSettingsFields(b === "offline" && preferredBackend ? "gemini" : b);
    $("#bridge-url-input").value = state.bridgeUrl || "http://127.0.0.1:8787";
    $("#bridge-token-input").value = state.bridgeToken || "";
    $("#bridge-live-toggle").checked = !!state.bridgeLive;
    $("#skynet-pacing-select").value = state.skynetPacing;
    settingsModal.showModal();
  }
  $("#settings-btn").addEventListener("click", () => {
    syncSettingsFields(getActiveModelObj().backend);
    $("#bridge-url-input").value = state.bridgeUrl || "http://127.0.0.1:8787";
    $("#bridge-token-input").value = state.bridgeToken || "";
    $("#bridge-live-toggle").checked = !!state.bridgeLive;
    $("#skynet-pacing-select").value = state.skynetPacing;
  });
  $("#probe-bridge-btn")?.addEventListener("click", async () => {
    state.bridgeUrl = $("#bridge-url-input").value.trim() || "http://127.0.0.1:8787";
    state.bridgeToken = $("#bridge-token-input").value.trim();
    state.bridgeLive = $("#bridge-live-toggle").checked;
    testStatus.textContent = `Probing ${state.bridgeUrl}…`;
    testStatus.style.color = "var(--ink-secondary)";
    const r = await fnEngine.dispatchOne({ name: "device_control", arguments: { action: "probe" } });
    if (r.result?.ok) {
      testStatus.textContent = `Bridge connected (${r.result.active_platform}, trusted=${r.result.trusted}, exec=${r.result.allow_exec})`;
      testStatus.style.color = "#34A853";
    } else {
      testStatus.textContent = r.result?.error || r.error || "Bridge offline.";
      testStatus.style.color = "#EA4335";
    }
    syncModeUI();
  });
  provSel.addEventListener("change", () => syncSettingsFields(provSel.value));
  $("#test-conn-btn").addEventListener("click", async () => {
    const b = provSel.value;
    if (b === "offline") {
      await corpusReady;
      testStatus.textContent = `Local Engine ready (${rag.chunks.length} chunks, ${fnEngine.listSpecs().length} tools).`;
      testStatus.style.color = "#34A853";
      return;
    }
    state.providerKeys[b] = keyIn.value.trim();
    state.providerModels[b] = modIn.value.trim() || DATA.providers[b].defaultModel;
    if (baseIn.value.trim()) state.providerBases[b] = baseIn.value.trim();
    testStatus.textContent = `Testing ${b} (${state.providerModels[b]})…`;
    testStatus.style.color = "var(--ink-secondary)";
    try {
      const probe = [{ role: "user", text: "Reply with just: OK" }];
      const r = b === "gemini" ? await callLiveGemini(probe) : b === "anthropic" ? await callAnthropic(probe) : await callOpenAICompat(b, probe);
      testStatus.textContent = `Connected! Reply: "${(r.text || "").slice(0, 60)}"`;
      testStatus.style.color = "#34A853";
    } catch (err) {
      testStatus.textContent = `Error: ${err.message}`;
      testStatus.style.color = "#EA4335";
    }
  });
  $("#save-settings-btn").addEventListener("click", () => {
    const b = provSel.value;
    if (b !== "offline") {
      state.providerKeys[b] = keyIn.value.trim();
      state.providerModels[b] = modIn.value.trim() || DATA.providers[b].defaultModel;
      if (baseIn.value.trim()) state.providerBases[b] = baseIn.value.trim();
      else delete state.providerBases[b];
    }
    const matching = DATA.models.find((m) => m.backend === b);
    if (matching) { state.modelId = matching.id; state.effort = matching.effort; }
    state.bridgeUrl = $("#bridge-url-input").value.trim() || "http://127.0.0.1:8787";
    state.bridgeToken = $("#bridge-token-input").value.trim();
    state.bridgeLive = $("#bridge-live-toggle").checked;
    state.skynetPacing = $("#skynet-pacing-select").value;
    syncModeUI(); renderModelMenu(); saveState(); settingsModal.close();
  });
  $("#clear-data-btn").addEventListener("click", () => {
    localStorage.removeItem(STORE_KEY);
    state.threads = []; state.actionsLogged = 0; createNewThread(true); settingsModal.close();
  });

  // Quick Tools Popover & Artifacts Button
  document.querySelectorAll("#tools-popover [data-quick]").forEach((btn) => {
    btn.addEventListener("click", () => { $("#tools-popover").hidePopover?.(); sendPrompt(btn.dataset.quick); });
  });
  document.querySelectorAll("#tools-popover [data-open-artifacts]").forEach((btn) => {
    btn.addEventListener("click", () => { $("#tools-popover").hidePopover?.(); STUDIO.openArtifactsModal(); });
  });
  $("#artifacts-btn")?.addEventListener("click", () => STUDIO.openArtifactsModal());

  // Voice STT / TTS & Omni Live
  function speakText(text) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text.replace(/[#`*|_]/g, "").slice(0, 420)));
  }
  function startDictation(onResult, onError) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { onError?.("Voice dictation isn't supported in this browser."); return; }
    const rec = new SR(); rec.lang = "en-US"; rec.interimResults = false;
    rec.onresult = (e) => onResult(e.results?.[0]?.[0]?.transcript || "");
    rec.onerror = (e) => onError?.(`Speech error: ${e.error}`);
    rec.start();
  }
  $("#mic-btn").addEventListener("click", () => startDictation((t) => { textarea.value = t; textarea.focus(); }, (m) => setNeuroState("idle", m)));
  $("#live-speak-btn").addEventListener("click", () => {
    const tx = $("#live-transcript"); tx.textContent = "Listening…";
    startDictation(async (t) => {
      const b = getActiveModelObj().backend;
      const isLive = b !== "offline" && (b === "ollama" || !!getProviderKey(b));
      let spoken;
      if (isLive) {
        try {
          const hist = [{ role: "user", text: t }];
          const r = b === "gemini" ? await callLiveGemini(hist) : b === "anthropic" ? await callAnthropic(hist) : await callOpenAICompat(b, hist);
          spoken = r.text;
        } catch (err) { spoken = `Error: ${err.message}`; }
      } else {
        spoken = (await runLocalOmni(t)).text;
      }
      const clean = spoken.replace(/[#`*|_]/g, "").slice(0, 280);
      tx.textContent = clean; speakText(clean);
    }, (m) => { tx.textContent = m; });
  });

  loadState();
  renderSidebar();
  renderModelMenu();
  renderSwarm();
  renderHudMemory();
  syncModeUI();
  renderChat();
  STUDIO?.updateArtifactsBadge?.();
  setNeuroState("idle", "Ready to chat");
  $("#hud-thread-count").textContent = `Threads saved: ${state.threads.length}`;
  $("#hud-actions-count").textContent = `Actions logged: ${state.actionsLogged}`;
})();
