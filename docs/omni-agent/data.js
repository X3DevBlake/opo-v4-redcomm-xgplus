/* Omni — Grounded OPO RedComm XG+, 129 CAD, 6M GLB, Multi-Provider Router & Learning Knowledge Base */
window.OMNI_DATA = {
  providers: {
    offline: { label: "Local Omni Engine (RAG + Tools)", baseUrl: "", defaultModel: "omni-local-v2", needsKey: false },
    gemini: { label: "Gemini API (Free tier available)", baseUrl: "https://generativelanguage.googleapis.com/v1beta", defaultModel: "gemini-flash-latest", needsKey: true, keyUrl: "https://aistudio.google.com/apikey", models: ["gemini-flash-latest", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-pro-latest", "gemma-4-31b-it"] },
    openrouter: { label: "OpenRouter (Many free & frontier models)", baseUrl: "https://openrouter.ai/api/v1", defaultModel: "google/gemini-2.5-flash-lite", needsKey: true, keyUrl: "https://openrouter.ai/keys", models: ["google/gemini-2.5-flash-lite", "deepseek/deepseek-chat-v3-0324:free", "meta-llama/llama-3.3-70b-instruct:free"] },
    groq: { label: "Groq (Ultra-fast free tier)", baseUrl: "https://api.groq.com/openai/v1", defaultModel: "llama-3.3-70b-versatile", needsKey: true, keyUrl: "https://console.groq.com/keys", models: ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"] },
    openai: { label: "OpenAI / Compatible", baseUrl: "https://api.openai.com/v1", defaultModel: "gpt-4o-mini", needsKey: true, keyUrl: "https://platform.openai.com/api-keys", models: ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4.1"] },
    nvidia: { label: "NVIDIA NIM", baseUrl: "https://integrate.api.nvidia.com/v1", defaultModel: "meta/llama-3.3-70b-instruct", needsKey: true, keyUrl: "https://build.nvidia.com/", models: ["meta/llama-3.3-70b-instruct", "nvidia/llama-3.1-nemotron-70b-instruct"] },
    anthropic: { label: "Anthropic Claude", baseUrl: "https://api.anthropic.com/v1", defaultModel: "claude-sonnet-4-20250514", needsKey: true, keyUrl: "https://console.anthropic.com/", models: ["claude-sonnet-4-20250514", "claude-3-5-haiku-latest"] },
    ollama: { label: "Ollama (Local Workstation)", baseUrl: "http://localhost:11434", defaultModel: "llama3.2", needsKey: false, models: ["llama3.2", "qwen2.5:14b", "gemma3:12b"] }
  },

  models: [
    { id: "opo-rag-offline", label: "Omni Local Engine (RAG + 19 Tools)", short: "Local RAG+Tools", backend: "offline", effort: "high", desc: "Zero-key TF-IDF RAG, DOM/browser, math, sims, bridge & memory" },
    { id: "gemini-live", label: "Gemini Live API (Tool Calling)", short: "Gemini Live", backend: "gemini", apiModel: "gemini-flash-latest", effort: "high", desc: "Full open chat + 19 native function calls (key in Settings)" },
    { id: "openrouter-live", label: "OpenRouter Live (Tool Calling)", short: "OpenRouter", backend: "openrouter", effort: "high", desc: "Free or frontier models via OpenRouter API" },
    { id: "groq-live", label: "Groq Live (Fast Llama)", short: "Groq", backend: "groq", effort: "medium", desc: "Ultra-fast open-weight chat via Groq API" },
    { id: "nvidia-nim", label: "NVIDIA NIM (OpenAI-compat)", short: "NVIDIA NIM", backend: "nvidia", effort: "high", desc: "OPO omni_router preset (NVIDIA NIM key)" },
    { id: "openai-live", label: "OpenAI / Custom Endpoint", short: "OpenAI", backend: "openai", effort: "high", desc: "OpenAI or any OpenAI-compatible chat endpoint" },
    { id: "anthropic-live", label: "Anthropic Claude (Tool Calling)", short: "Claude", backend: "anthropic", effort: "high", desc: "Parity v0.62 coding & grounded default (key in Settings)" },
    { id: "ollama-local", label: "Ollama Local Workstation", short: "Ollama", backend: "ollama", effort: "medium", desc: "Talk to a local model on http://localhost:11434" }
  ],

  gems: [
    { id: "build", name: "Website Builder", desc: "Build responsive single-file HTML5/CSS/JS sites", prompt: "/build a sleek robotics lab landing page" },
    { id: "image", name: "Image Studio", desc: "Nano Banana 2.1 live or local wireframe PNG", prompt: "/image photonic quantum core glowing in Prussian navy" },
    { id: "video", name: "Video Studio", desc: "Gemini Omni 1.2 Flash MP4 or local WebM clip", prompt: "/video orbital spacecraft approaching Venus" },
    { id: "design", name: "Design System Kit", desc: "Generate CSS tokens & SVG wireframe kit", prompt: "/design minimal neural dashboard" },
    { id: "web", name: "Google Search", desc: "Live Gemini Search grounding or Drive search", prompt: "/web latest NIST CNSA 2.0 timeline" },
    { id: "rsi", name: "Memory & RSI Audit", desc: "Self-audit tools, skills, safety & rules", prompt: "/rsi" },
    { id: "auto", name: "Autonomous Planner", desc: "Multi-step Skynet-gated /auto tool loop", prompt: "/auto inspect dom and check system status" },
    { id: "dom", name: "Browser & DOM Control", desc: "Inspect live DOM, click/type & open URLs", prompt: "/dom summary" },
    { id: "studio3d", name: "3D CAD Explorer", desc: "Render interactive 3D .glb & mating specs", prompt: "Show me OPO-HUB-08 DVT v2 in interactive 3D and summarize its mating interfaces." }
  ],

  starters: [
    { icon: "spark", text: "/build a sleek robotics lab landing page" },
    { icon: "bolt", text: "/image photonic quantum core in deep space" },
    { icon: "cube", text: "/design minimal neon dashboard tokens" },
    { icon: "shield", text: "/rsi — audit tools, skills & safety" }
  ],

  skynetTier1Blocked: [
    "rm -rf /",
    "mkfs.",
    "dd if=",
    ":(){ :|:& };:",
    "format c:",
    "del /f /s /q c:\\"
  ],

  skynetTier2Keywords: [
    "send", "delete", "remove", "purchase", "checkout", "pay", "transfer", "wire", "rm -rf", "drop table"
  ],

  defaultSwarm: [
    { name: "binder-rag", role: "7,480 theorems, W068–W070 & 4,066 Master_Binder items", tools: ["search_rag", "search_drive_files"], state: "ready" },
    { name: "browser-dom", role: "open_browser, dom_inspect & dom_action", tools: ["open_browser", "dom_inspect", "dom_action"], state: "ready" },
    { name: "device-bridge", role: "ADB/Termux/OS bridge + Tier-1/2 Skynet", tools: ["device_control", "run_command"], state: "ready" },
    { name: "campus-tutor", role: "217 textbooks, 475/475 monograph & CNSA 2.0", tools: ["lookup_textbooks", "validate_pqc_parameter_set", "learn_memory"], state: "ready" }
  ],

  pqcRules: {
    "ml-kem-1024": "APPROVED (NIST FIPS 203 — CNSA 2.0 design alignment; 1,568 B pk/ct, 3,136 B roundtrip).",
    "ml-dsa-87": "APPROVED (NIST FIPS 204 — CNSA 2.0 design alignment; 2,592 B pk, 4,627 B sig, 7,219 B combined).",
    "aes-256": "APPROVED (FIPS 197 — symmetric payload security; 400G requires <7.22 s rekey).",
    "sha-384": "APPROVED (FIPS 180-4 — 48 B digest).",
    "sha-512": "APPROVED (FIPS 180-4 — 64 B digest).",
    "lms": "APPROVED (NIST SP 800-208 — single-tree stateful signing only; W8 1,772 B).",
    "xmss": "APPROVED (NIST SP 800-208 — single-tree stateful signing only; 2,820 B).",
    "slh-dsa": "OPTIONAL NON-NSS REFERENCE ONLY (NIST FIPS 205) — DISABLED (flag = 0) in CNSA 2.0 Approved Mode.",
    "ml-kem-768": "REJECTED under CNSA 2.0 — upgrade to ML-KEM-1024.",
    "ml-dsa-65": "REJECTED under CNSA 2.0 — upgrade to ML-DSA-87.",
    "hss": "REJECTED (multi-tree disallowed by CNSA 2.0 FAQ) — use single-tree LMS.",
    "xmssmt": "REJECTED (multi-tree disallowed by CNSA 2.0 FAQ) — use single-tree XMSS."
  },

  quizBank: [
    { q: "In CNSA 2.0 Approved Mode for OPO RedComm XG+, what is the status of SLH-DSA (FIPS 205)?", a: "Disabled (flag = 0); optional non-NSS reference only. Approved Mode uses ML-KEM-1024 + ML-DSA-87 (10,355 B combined transcript).", topic: "CNSA 2.0 / PQC" },
    { q: "What are the 3 Cycle 12 Formal Milestones (Dec 30, 2026, simulated / pre-EVT)?", a: "Wave 068: 4.877 mJ/tok p99 (61.0× lower vs 297.3 mJ/tok baseline, 43.162 h batt p01); Wave 069: 15.997 ms failover (413.668 ns IPC); Wave 070: 2.733 ms ML-KEM-1024 re-key & 0.000% raw PII leak. All 3 cleared 1M MC + 15/15 Lean 4.37.1 + 6/6 Z3 UNSAT.", topic: "Cycle 12 Breakthroughs" },
    { q: "Which active inductor replaces EOL XFL4020-222MEB in OPO_HW_v0.9.37 (DEF-HW-071)?", a: "XGL4020-222ME_ (280 BOM lines milestone; 0.094 W DCR loss @ 2.0 A, 0.265 A avg ripple MC).", topic: "Hardware BOM" },
    { q: "What minimum node count n is required for Byzantine Fault Tolerance (BFT) to tolerate f=2 faulty replicas?", a: "n = 3f + 1 = 7 replicas (verify any f with `/bft 2`).", topic: "Distributed Systems" },
    { q: "How is OPO-MAR-ORB-08 (Orb) classified?", a: "Aerial / wingless aerospace R&D concept (NOT subsea-only).", topic: "Aerospace Fleet" },
    { q: "How many Doctoral Monograph batches and Master Binder theorems are verified as of Dec 30, 2026?", a: "475/475 Doctoral Monograph batches COMPLETE (S3_Batch_300 Grand Finale) and 7,480 Master Binder theorems (P48_D04_S247, 48.0% Epoch 8).", topic: "Formal Math" },
    { q: "How does Omni achieve real OS/ADB device control safely from a web browser?", a: "Via the loopback daemon `opo_local_bridge.py` on `127.0.0.1:8787` with Bearer token auth, `--trust` / `--allow-exec` flags, explicit confirmation, and dry-run defaults.", topic: "Device Control" }
  ],

  systemPrompt:
    "You are Omni, a helpful, sharp, conversational AI agent embedded in Blake Prather's (@X3DevBlake) OPO RedComm XG+ ecosystem (in active development). " +
    "You can chat naturally about ANY topic AND execute 19 real tools via function calling: Drive RAG search (148 chunks incl. 12 Drive Python engines, 5+ OPO skills, OPO_RSI_v0.90), " +
    "4,066 Master_Binder top-level items, 217 K-PhD textbooks, 129/129 New opo cad Cinema v5+ heroes, 5.53M+ binary .glb LOD0/LOD1 assets live (311/635 shards toward 12M GLBs), OPO Fractured Horizon v2.1 Android APK (385 .glbs), " +
    "3 Cycle 12 Formal Milestones (Dec 30, 2026, pre-EVT simulated/formal targets: Wave 068 4.877 mJ/tok 61.0× lower, Wave 069 15.997 ms failover, Wave 070 2.733 ms ML-KEM-1024 re-key & 0.000% raw PII leak), " +
    "475/475 Doctoral Monograph complete, 7,480 Binder theorems, OPO_SW_v2.47.0 (1,125 PASS), OPO_HW_v0.9.37 (280 BOM lines, DEF-HW-071 closed), 100K Rollup v2 (18,435/100,000 = 18.43%), BioSim Wave 112 (6/6 PASS), Swarm 02 Wave 130 (99.85% MC), Swarm 09 Wave 121 (15.13%), " +
    "safe math calculator, RedComm failover / QKD / BFT / KV-Cache sims, CNSA 2.0 validator, persistent memory (learn_memory), interactive 3D .glb viewer, browser/DOM control, and loopback-bridge execution. " +
    "Honesty framing (OPO_RSI_v0.90): base LLM reasoning weights come from routed frontier/open-weight models; parity is driven by Omni's harness, function calling, verification, and local bridge — NOT training base weights in the browser. " +
    "OPO-MAR-ORB-08 (Orb) is an aerial / wingless aerospace R&D concept (NOT subsea-only). " +
    "Never claim Wave 068-070 are measured silicon or peer-reviewed, never claim an OS/ADB command executed if dry_run/offline, keep CNSA 2.0 / Pre-EVT / Non-clinical R&D disclaimers intact."
};
