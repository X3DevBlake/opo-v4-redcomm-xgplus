/* Omni Agent Engines — Direct JS port of OPO Drive Python runtime:
 * rag_index.py, functions_engine.py, tools_engine_v0.7.0.py,
 * skills_loader.py, swarm_engine.py (zero external deps, zero eval()).
 */
(function (root) {
  "use strict";

  const STOPWORDS = new Set([
    "the", "and", "for", "that", "with", "this", "from", "are", "was",
    "were", "will", "have", "has", "not", "but", "you", "your", "into",
    "its", "can", "all", "any", "use", "using", "when", "then", "also",
    "about", "what", "how", "why", "who", "where", "which", "would", "could",
    "should", "please", "tell", "give", "show", "just", "like", "know", "want",
    "need", "does", "did", "been", "being", "some", "more", "than", "very",
    "hey", "hello", "hi", "yo", "sup"
  ]);

  function tokenize(text) {
    const matches = String(text || "").toLowerCase().match(/[a-z0-9][a-z0-9_.\-]{1,}/g) || [];
    return matches.filter((t) => !STOPWORDS.has(t));
  }

  /* 1. Safe recursive-descent math evaluator (NO eval / NO Function) */
  function safeEvalMath(rawExpr) {
    let expr = String(rawExpr || "")
      .replace(/×/g, "*")
      .replace(/÷/g, "/")
      .replace(/−/g, "-")
      .replace(/\*\*/g, "^")
      .replace(/,/g, "")
      .trim();
    if (!expr || expr.length > 200) throw new Error("Expression must be 1–200 characters.");
    let pos = 0;

    const FUNCS = {
      sqrt: Math.sqrt,
      abs: Math.abs,
      sin: Math.sin,
      cos: Math.cos,
      tan: Math.tan,
      asin: Math.asin,
      acos: Math.acos,
      atan: Math.atan,
      log: Math.log10,
      log10: Math.log10,
      ln: Math.log,
      exp: Math.exp,
      floor: Math.floor,
      ceil: Math.ceil,
      round: Math.round,
      pow: Math.pow,
      min: Math.min,
      max: Math.max
    };
    const CONSTS = { pi: Math.PI, e: Math.E };

    function skipWS() {
      while (pos < expr.length && /\s/.test(expr[pos])) pos++;
    }
    function parseExpr() {
      let val = parseTerm();
      while (true) {
        skipWS();
        if (expr[pos] === "+") { pos++; val += parseTerm(); }
        else if (expr[pos] === "-") { pos++; val -= parseTerm(); }
        else break;
      }
      return val;
    }
    function parseTerm() {
      let val = parsePow();
      while (true) {
        skipWS();
        if (expr[pos] === "*") { pos++; val *= parsePow(); }
        else if (expr[pos] === "/") {
          pos++;
          const d = parsePow();
          if (d === 0) throw new Error("Division by zero.");
          val /= d;
        } else if (expr[pos] === "%") { pos++; val %= parsePow(); }
        else break;
      }
      return val;
    }
    function parsePow() {
      let base = parseUnary();
      skipWS();
      if (expr[pos] === "^") {
        pos++;
        const exp = parsePow();
        base = Math.pow(base, exp);
      }
      return base;
    }
    function parseUnary() {
      skipWS();
      if (expr[pos] === "+") { pos++; return parseUnary(); }
      if (expr[pos] === "-") { pos++; return -parseUnary(); }
      return parsePrimary();
    }
    function parsePrimary() {
      skipWS();
      if (expr[pos] === "(") {
        pos++;
        const val = parseExpr();
        skipWS();
        if (expr[pos] !== ")") throw new Error("Missing closing parenthesis.");
        pos++;
        return val;
      }
      const numMatch = expr.slice(pos).match(/^(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?/i);
      if (numMatch) {
        pos += numMatch[0].length;
        return Number(numMatch[0]);
      }
      const idMatch = expr.slice(pos).match(/^[a-z_][a-z0-9_]*/i);
      if (idMatch) {
        const name = idMatch[0].toLowerCase();
        pos += idMatch[0].length;
        skipWS();
        if (expr[pos] === "(") {
          if (!FUNCS[name]) throw new Error(`Unknown function '${name}'.`);
          pos++;
          const args = [];
          skipWS();
          if (expr[pos] !== ")") {
            args.push(parseExpr());
            while (true) {
              skipWS();
              if (expr[pos] === ",") { pos++; args.push(parseExpr()); }
              else if (expr[pos] === ";") { pos++; args.push(parseExpr()); }
              else break;
            }
          }
          skipWS();
          if (expr[pos] !== ")") throw new Error(`Missing ')' after ${name}(...).`);
          pos++;
          return FUNCS[name](...args);
        }
        if (name in CONSTS) return CONSTS[name];
        throw new Error(`Unknown symbol '${name}'.`);
      }
      throw new Error(`Unexpected token near '${expr.slice(pos, pos + 12)}'.`);
    }

    const result = parseExpr();
    skipWS();
    if (pos < expr.length) throw new Error(`Unexpected trailing input '${expr.slice(pos)}'.`);
    if (!Number.isFinite(result)) throw new Error("Result is not a finite number.");
    return result;
  }

  /* 2. LocalRagIndex (ported from Drive rag_index.py) */
  class LocalRagIndex {
    constructor() {
      this.chunks = [];
      this.idf = new Map();
      this.skills = [];
      this.stats = {};
      this.ready = false;
    }

    loadCorpus(corpus) {
      if (!corpus || !Array.isArray(corpus.chunks)) return 0;
      this.chunks = corpus.chunks.map((ch) => ({
        id: ch.id,
        title: ch.title || "",
        category: ch.category || "doc",
        text: ch.text || "",
        tokens: tokenize(`${ch.title || ""} ${ch.category || ""} ${ch.text || ""}`),
        counts: null
      }));
      this.chunks.forEach((ch) => {
        const m = new Map();
        for (const t of ch.tokens) m.set(t, (m.get(t) || 0) + 1);
        ch.counts = m;
      });
      this.skills = Array.isArray(corpus.skills) ? corpus.skills : [];
      this.stats = corpus.stats || {};
      const n = this.chunks.length;
      const df = new Map();
      for (const ch of this.chunks) {
        for (const tok of ch.counts.keys()) {
          df.set(tok, (df.get(tok) || 0) + 1);
        }
      }
      this.idf = new Map();
      for (const [tok, count] of df.entries()) {
        this.idf.set(tok, Math.log((n + 1) / (count + 1)) + 1.0);
      }
      this.ready = true;
      return n;
    }

    search(query, topK = 4) {
      const qTokens = tokenize(query);
      const qLower = String(query || "").toLowerCase().trim();
      if (!qTokens.length || !this.chunks.length) return [];
      const qCounts = new Map();
      for (const t of qTokens) qCounts.set(t, (qCounts.get(t) || 0) + 1);

      const scored = [];
      for (const ch of this.chunks) {
        let score = 0;
        for (const [tok, qf] of qCounts.entries()) {
          const cf = ch.counts.get(tok);
          if (cf) {
            score += (1 + Math.log(cf)) * qf * (this.idf.get(tok) || 1.0);
          }
        }
        // Gentle boost for exact substring / title matches
        if (qLower.length >= 3) {
          if (ch.title.toLowerCase().includes(qLower)) score *= 1.45;
          else if (ch.text.toLowerCase().includes(qLower)) score *= 1.18;
        }
        if (score > 0) scored.push({ score, ch });
      }
      scored.sort((a, b) => b.score - a.score);
      return scored.slice(0, Math.max(1, Math.min(topK, 10))).map(({ score, ch }) => ({
        id: ch.id,
        title: ch.title,
        category: ch.category,
        score: Number(score.toFixed(3)),
        snippet: ch.text.replace(/\s+/g, " ").trim().slice(0, 320),
        text: ch.text
      }));
    }
  }

  /* 3. JSON-Schema validator (ported from functions_engine.py) */
  function validateArguments(schema, args) {
    const errors = [];
    if (!args || typeof args !== "object" || Array.isArray(args)) {
      return { valid: false, errors: ["arguments must be a JSON object"] };
    }
    const req = (schema && schema.required) || [];
    for (const k of req) {
      if (!(k in args)) errors.push(`missing required argument: '${k}'`);
    }
    const props = (schema && schema.properties) || {};
    for (const [k, val] of Object.entries(args)) {
      const spec = props[k];
      if (!spec) continue;
      const t = spec.type;
      if (t === "string" && typeof val !== "string") errors.push(`'${k}' must be string`);
      else if (t === "integer" && !Number.isInteger(val)) errors.push(`'${k}' must be integer`);
      else if (t === "number" && (typeof val !== "number" || !Number.isFinite(val))) errors.push(`'${k}' must be number`);
      else if (t === "boolean" && typeof val !== "boolean") errors.push(`'${k}' must be boolean`);
      else if (t === "array" && !Array.isArray(val)) errors.push(`'${k}' must be array`);
      else if (t === "object" && (!val || typeof val !== "object" || Array.isArray(val))) errors.push(`'${k}' must be object`);
      if (spec.enum && !spec.enum.includes(val)) errors.push(`'${k}' must be one of ${JSON.stringify(spec.enum)}`);
      if (typeof spec.minimum === "number" && typeof val === "number" && val < spec.minimum) errors.push(`'${k}' must be >= ${spec.minimum}`);
      if (typeof spec.maximum === "number" && typeof val === "number" && val > spec.maximum) errors.push(`'${k}' must be <= ${spec.maximum}`);
    }
    return { valid: errors.length === 0, errors };
  }

  /* 4. FunctionsEngine (ported from functions_engine.py + tools_engine_v0.7.0.py) */
  class FunctionsEngine {
    constructor() {
      this.specs = new Map();
    }

    register(spec) {
      this.specs.set(spec.name, spec);
    }

    listSpecs() {
      return Array.from(this.specs.values());
    }

    exportSchemas(provider) {
      const p = String(provider || "").toLowerCase();
      const out = [];
      for (const s of this.specs.values()) {
        if (p === "openai" || p === "nvidia" || p === "ollama" || p === "openrouter" || p === "groq") {
          out.push({
            type: "function",
            function: { name: s.name, description: s.description, parameters: s.parameters }
          });
        } else if (p === "gemini") {
          out.push({ name: s.name, description: s.description, parameters: s.parameters });
        } else if (p === "anthropic") {
          out.push({ name: s.name, description: s.description, input_schema: s.parameters });
        } else {
          out.push({ name: s.name, description: s.description, parameters: s.parameters });
        }
      }
      return out;
    }

    async dispatchOne(call) {
      const id = String(call.id || `call_${Date.now()}`);
      const name = String(call.name || "").trim();
      const spec = this.specs.get(name);
      if (!spec) {
        return { id, name, ok: false, error: `unknown_tool: '${name}'`, retryable: true };
      }
      let parsedArgs = call.arguments;
      if (typeof parsedArgs === "string") {
        try { parsedArgs = parsedArgs.trim() ? JSON.parse(parsedArgs) : {}; }
        catch (err) {
          return { id, name, ok: false, error: `malformed_json_arguments: ${err.message}`, retryable: true };
        }
      }
      if (parsedArgs == null) parsedArgs = {};
      const { valid, errors } = validateArguments(spec.parameters, parsedArgs);
      if (!valid) {
        return { id, name, ok: false, error: "schema_validation_failed", details: errors, retryable: true };
      }
      try {
        const result = await spec.handler(parsedArgs);
        return { id, name, ok: true, result };
      } catch (err) {
        return { id, name, ok: false, error: err.message || String(err), retryable: false };
      }
    }

    async dispatchParallel(calls) {
      if (!Array.isArray(calls) || !calls.length) return [];
      return Promise.all(calls.map((c) => this.dispatchOne(c)));
    }
  }

  /* 5. SwarmEngine (ported from swarm_engine.py) */
  class SwarmEngine {
    constructor(maxWorkers = 4) {
      this.maxWorkers = Math.max(1, Math.min(Number(maxWorkers) || 4, 8));
      this.workers = new Map();
      this.tasks = new Map();
    }

    spawnAgent(name, role, allowedTools = []) {
      const w = { name: name.trim(), role: role.trim(), allowedTools: [...allowedTools], status: "ready" };
      this.workers.set(w.name, w);
      return w;
    }

    enqueueTask(taskId, agentName, prompt, dependsOn = []) {
      if (!this.workers.has(agentName)) throw new Error(`Unknown worker '${agentName}'.`);
      const t = { taskId, agentName, prompt, dependsOn: [...dependsOn], status: "pending", result: null, elapsedMs: 0 };
      this.tasks.set(taskId, t);
      return t;
    }

    async runAll(executorFn) {
      const completed = {};
      const pending = new Map(this.tasks);
      while (pending.size > 0) {
        const ready = Array.from(pending.values()).filter((t) => t.dependsOn.every((d) => d in completed));
        if (!ready.length) {
          for (const t of pending.values()) t.status = "blocked";
          break;
        }
        await Promise.all(ready.map(async (task) => {
          const worker = this.workers.get(task.agentName);
          worker.status = "running";
          task.status = "running";
          const t0 = performance.now();
          const depsCtx = {};
          for (const d of task.dependsOn) depsCtx[d] = completed[d];
          const res = await executorFn(worker, task, depsCtx);
          task.elapsedMs = Number((performance.now() - t0).toFixed(2));
          worker.status = "done";
          task.status = "done";
          task.result = res;
          completed[task.taskId] = res;
          pending.delete(task.taskId);
        }));
      }
      return { ok: pending.size === 0, completedCount: Object.keys(completed).length, blockedCount: pending.size, results: completed };
    }
  }

  /* Export globally (browser + Node smoke tests) */
  const exported = { LocalRagIndex, FunctionsEngine, SwarmEngine, safeEvalMath, validateArguments, tokenize };
  if (typeof module !== "undefined" && module.exports) module.exports = exported;
  else root.OMNI_ENGINES = exported;
})(typeof window !== "undefined" ? window : globalThis);
