/* Omni — Grounded OPO v4.0, Opo cad, Multi-Provider Router & Learning Knowledge Base */
window.OMNI_DATA = {
  providers: {
    offline: { label: "Local Omni Engine (RAG + Tools)", baseUrl: "", defaultModel: "omni-local-v2", needsKey: false },
    gemini: { label: "Gemini API (Free tier available)", baseUrl: "https://generativelanguage.googleapis.com/v1beta", defaultModel: "gemini-4-hydrogen", needsKey: true, keyUrl: "https://aistudio.google.com/apikey", models: ["gemini-4-hydrogen", "gemini-4-neon", "gemini-4-carbon", "gemini-4-argon", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-flash-latest", "gemma-4-31b-it", "gemma-4-26b-a4b-it"] },
    openrouter: { label: "OpenRouter (Many free & frontier models)", baseUrl: "https://openrouter.ai/api/v1", defaultModel: "google/gemini-2.5-flash-lite", needsKey: true, keyUrl: "https://openrouter.ai/keys", models: ["google/gemini-2.5-flash-lite", "deepseek/deepseek-chat-v3-0324:free", "meta-llama/llama-3.3-70b-instruct:free"] },
    groq: { label: "Groq (Ultra-fast free tier)", baseUrl: "https://api.groq.com/openai/v1", defaultModel: "llama-3.3-70b-versatile", needsKey: true, keyUrl: "https://console.groq.com/keys", models: ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"] },
    openai: { label: "OpenAI / Compatible", baseUrl: "https://api.openai.com/v1", defaultModel: "gpt-4o-mini", needsKey: true, keyUrl: "https://platform.openai.com/api-keys", models: ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4.1"] },
    nvidia: { label: "NVIDIA NIM", baseUrl: "https://integrate.api.nvidia.com/v1", defaultModel: "meta/llama-3.3-70b-instruct", needsKey: true, keyUrl: "https://build.nvidia.com/", models: ["meta/llama-3.3-70b-instruct", "nvidia/llama-3.1-nemotron-70b-instruct"] },
    anthropic: { label: "Anthropic Claude", baseUrl: "https://api.anthropic.com/v1", defaultModel: "claude-sonnet-4-20250514", needsKey: true, keyUrl: "https://console.anthropic.com/", models: ["claude-sonnet-4-20250514", "claude-3-5-haiku-latest"] },
    ollama: { label: "Ollama (Local Workstation)", baseUrl: "http://localhost:11434", defaultModel: "llama3.2", needsKey: false, models: ["llama3.2", "qwen2.5:14b", "gemma3:12b"] }
  },

  models: [
    { id: "opo-rag-offline", label: "Omni Local Engine (Tools + Sandbox)", short: "Local Tools", backend: "offline", effort: "high", desc: "Zero-key JS sandbox, Deep Research (RAG), DOM, math, sims & RSI" },
    { id: "gemini-live", label: "Gemini 4 Hydrogen (Tools + Thinking)", short: "Gemini 4 H", backend: "gemini", apiModel: "gemini-4-hydrogen", effort: "high", desc: "Frontier reasoning, vision, search, code & Nano Banana 2.1" },
    { id: "openrouter-live", label: "OpenRouter Live (Tool Calling)", short: "OpenRouter", backend: "openrouter", effort: "high", desc: "Free or frontier models via OpenRouter API" },
    { id: "groq-live", label: "Groq Live (Fast Llama)", short: "Groq", backend: "groq", effort: "medium", desc: "Ultra-fast open-weight chat via Groq API" },
    { id: "nvidia-nim", label: "NVIDIA NIM (OpenAI-compat)", short: "NVIDIA NIM", backend: "nvidia", effort: "high", desc: "OPO omni_router preset (NVIDIA NIM key)" },
    { id: "openai-live", label: "OpenAI / Custom Endpoint", short: "OpenAI", backend: "openai", effort: "high", desc: "OpenAI or any OpenAI-compatible chat endpoint" },
    { id: "anthropic-live", label: "Anthropic Claude (Tool Calling)", short: "Claude", backend: "anthropic", effort: "high", desc: "Coding & grounded tool-calling default (key in Settings)" },
    { id: "ollama-local", label: "Ollama Local Workstation", short: "Ollama", backend: "ollama", effort: "medium", desc: "Talk to a local model on http://localhost:11434" }
  ],

  gems: [
    { id: "research", name: "Deep Research", desc: "Multi-wave cited report saved as Artifact", prompt: "/research optical KV-cache and hollow-core fiber latency" },
    { id: "sandbox", name: "Code Sandbox", desc: "Run JavaScript safely in isolated iframe", prompt: "/run const f=[0,1]; for(let i=2;i<10;i++) f.push(f[i-1]+f[i-2]); console.log('Fibonacci:', f); return f[9];" },
    { id: "build", name: "Website Builder", desc: "Custom LLM-coded HTML5/CSS/JS site", prompt: "/build interactive prism light refraction simulator" },
    { id: "image", name: "Image Studio", desc: "Live Nano Banana 2.1 image creation", prompt: "/image photonic quantum core glowing in Prussian navy" },
    { id: "video", name: "Video Studio", desc: "Live Gemini Omni 1.2 Flash MP4 video", prompt: "/video orbital spacecraft approaching Venus" },
    { id: "design", name: "Design System Kit", desc: "Generate CSS tokens & SVG wireframe kit", prompt: "/design minimal neural dashboard" },
    { id: "web", name: "Google Search", desc: "Live Gemini Search grounding + citations", prompt: "/web latest NIST CNSA 2.0 timeline" },
    { id: "rsi", name: "Memory & RSI Audit", desc: "Self-audit tools, skills, safety & rules", prompt: "/rsi" },
    { id: "dom", name: "Browser & DOM Control", desc: "Inspect live DOM, click/type & open URLs", prompt: "/dom summary" },
    { id: "studio3d", name: "3D CAD Explorer", desc: "Render interactive 3D .glb & mating specs", prompt: "Show me OPO-HUB-08 DVT v2 in interactive 3D and summarize its mating interfaces." }
  ],

  starters: [
    { icon: "spark", text: "/research optical KV-cache and SCION failover" },
    { icon: "bolt", text: "/run console.log('2^16 =', 2**16); return 252/148*60;" },
    { icon: "cube", text: "/design prism spectrum dashboard tokens" },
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
    { name: "binder-rag", role: "148 chunks (12 engines) & 14,969 Drive files", tools: ["search_rag", "search_drive_files"], state: "ready" },
    { name: "browser-dom", role: "open_browser, dom_inspect & dom_action", tools: ["open_browser", "dom_inspect", "dom_action"], state: "ready" },
    { name: "device-bridge", role: "ADB/Termux/OS bridge + Tier-1/2 Skynet", tools: ["device_control", "run_command"], state: "ready" },
    { name: "campus-tutor", role: "217 textbooks, quizzes, /learn & PQC", tools: ["lookup_textbooks", "validate_pqc_parameter_set", "learn_memory"], state: "ready" }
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
    { q: "In CNSA 2.0 Approved Mode for OPO v4.0, what is the status of SLH-DSA (FIPS 205)?", a: "Disabled (flag = 0); optional non-NSS reference only. Approved Mode uses ML-KEM-1024 + ML-DSA-87 (10,355 B combined transcript).", topic: "CNSA 2.0 / PQC" },
    { q: "What minimum node count n is required for Byzantine Fault Tolerance (BFT) to tolerate f=2 faulty replicas?", a: "n = 3f + 1 = 7 replicas (you can verify any f with `/bft 2`).", topic: "Distributed Systems" },
    { q: "Which active part replaces NRND PCA9548APWR in OPO_HW v0.8.92?", a: "TCA9548APWR (drop-in active I2C multiplexer replacement).", topic: "Hardware BOM" },
    { q: "In OPO-MAR-DRN-02 Rev A, what is the nominal hover endurance at 148 W from a 252 Wh pack?", a: "(252 / 148) × 60 ≈ 102.2 minutes (try `/calc (252 / 148) * 60`).", topic: "Robotics / Drones" },
    { q: "What happens above 272K input tokens on GPT-6.3 Astra according to Capability Parity Roadmap v0.62?", a: "Pricing jumps to the long-context cliff ($16 / $60 per 1M tokens — 3.75× ratio vs Opus 5.6 at 300K/20K).", topic: "Omni Router" },
    { q: "How many cumulative theorems are recorded at Phase XLV D09 (Dec 25, 2026)?", a: "5,520 theorems (276 × 20, T5501–T5520); note Lean 4 / z3 / cvc5 are not installed on this cloud VM.", topic: "Formal Math" },
    { q: "How does Omni achieve real OS/ADB device control safely from a web browser?", a: "Via the loopback daemon `opo_local_bridge.py` on `127.0.0.1:8787` with Bearer token auth, `--trust` / `--allow-exec` flags, explicit confirmation, and dry-run defaults.", topic: "Device Control" }
  ],

  systemPrompt:
    "You are Omni, a helpful, sharp, conversational AI agent embedded in Blake Prather's (@omniguyx3) OPO v4.0 (Omni-Present Omega) & RedComm XG+ ecosystem. " +
    "You can chat naturally about ANY topic AND execute 19 real tools via function calling: Drive RAG search (148 chunks incl. 12 Drive Python engines, 5 OPO skills, PARITY v0.62 & RSI v0.65), " +
    "14,969 Drive files search, 217 K-PhD textbooks, 40 showcases, safe math calculator, RedComm failover / QKD / BFT / KV-Cache sims, CNSA 2.0 validator, persistent memory (learn_memory), " +
    "interactive 3D .glb viewer (show_3d_model), live browser/DOM control (open_browser, dom_inspect, dom_action), and loopback-bridge device/shell execution (device_control, run_command via opo_local_bridge.py). " +
    "Honesty framing (from OPO_RSI v0.65): base LLM reasoning weights come from routed frontier/open-weight models; parity is driven by Omni's harness, function calling, verification, and local bridge — NOT training base weights in the browser. " +
    "Never claim an OS/ADB command executed if the bridge returned dry_run or offline. CNSA 2.0 / FIPS / ISO 26262 references are design alignment only (not official cert), BioSim is non-clinical R&D only, Lean 4/z3/cvc5 are absent on cloud VM."
};
