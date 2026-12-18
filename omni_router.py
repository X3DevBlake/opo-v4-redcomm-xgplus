"""
Omni Conversational AI & Multi-Model Router (v0.3.0)

Zero-dependency, pure Python stdlib-first router supporting:
- Startup auto-detection when OPO_AI_BACKEND is unset:
  NVIDIA_API_KEY > OPENAI_API_KEY > GEMINI_API_KEY > ANTHROPIC_API_KEY > OLLAMA_HOST/OLLAMA_MODEL > offline
- OPO_MODEL alias fallback when provider-specific model env var is unset
- Full multi-turn conversation history passed to every live backend adapter
- Env-configured pluggable adapters (zero hardcoded keys):
  * NVIDIA NIM (OpenAI-compatible): NVIDIA_API_KEY, NVIDIA_MODEL / OPO_MODEL, NVIDIA_BASE_URL
  * OpenAI / OpenAI-compatible: OPENAI_API_KEY, OPENAI_MODEL / OPO_MODEL, OPENAI_BASE_URL
  * Gemini API: GEMINI_API_KEY, GEMINI_MODEL / OPO_MODEL
  * Anthropic: ANTHROPIC_API_KEY, ANTHROPIC_MODEL / OPO_MODEL
  * Ollama (local): OLLAMA_HOST (default http://localhost:11434), OLLAMA_MODEL / OPO_MODEL
  * Offline local rule/intent router (always available, zero API keys required)
- Optional cross-platform voice I/O hooks (Termux Android termux-speech-to-text / termux-tts-speak)
  with graceful text fallback when audio tools are unavailable.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple


SUPPORTED_BACKENDS = ("offline", "ollama", "gemini", "openai", "nvidia", "anthropic")
EFFORT_LEVELS = ("low", "medium", "high", "max")

NVIDIA_DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_DEFAULT_MODEL = "meta/llama-3.1-70b-instruct"
OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"
OPENAI_DEFAULT_MODEL = "gpt-4o-mini"
GEMINI_DEFAULT_MODEL = "gemini-2.0-flash"
ANTHROPIC_DEFAULT_MODEL = "claude-3-5-sonnet-latest"
OLLAMA_DEFAULT_HOST = "http://localhost:11434"
OLLAMA_DEFAULT_MODEL = "llama3.2"

SYSTEM_PROMPT = (
    "You are Omni, the AI assistant embedded inside the OPO v4.0 & RedComm XG+ CLI. "
    "Be concise, accurate, and grounded in the provided tool/RAG context. "
    "Never invent benchmark numbers or credentials."
)


class VoiceBridge:
    """Optional cross-platform STT/TTS hooks with graceful text fallback."""

    def __init__(self, enabled: bool = False):
        self.enabled = enabled

    def stt_available(self) -> bool:
        return bool(shutil.which("termux-speech-to-text"))

    def tts_available(self) -> bool:
        return bool(
            shutil.which("termux-tts-speak")
            or shutil.which("say")
            or shutil.which("espeak")
        )

    def capabilities(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "stt_available": self.stt_available(),
            "tts_available": self.tts_available(),
            "mode": "voice+text" if (self.enabled and (self.stt_available() or self.tts_available())) else "text_fallback",
        }

    def speak(self, text: str) -> bool:
        """Speak text if voice mode is enabled and a local TTS binary exists."""
        if not self.enabled or not text.strip():
            return False
        try:
            if shutil.which("termux-tts-speak"):
                subprocess.run(["termux-tts-speak", text[:400]], check=False, timeout=10)
                return True
            if shutil.which("say"):
                subprocess.run(["say", text[:400]], check=False, timeout=10)
                return True
            if shutil.which("espeak"):
                subprocess.run(["espeak", text[:400]], check=False, timeout=10)
                return True
        except Exception:
            return False
        return False

    def listen(self) -> Optional[str]:
        """Capture one utterance via Termux STT if available; returns None on fallback."""
        if not self.enabled or not self.stt_available():
            return None
        try:
            res = subprocess.run(
                ["termux-speech-to-text"],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            transcript = (res.stdout or "").strip()
            return transcript or None
        except Exception:
            return None


def detect_backend(env: Optional[Dict[str, str]] = None) -> Tuple[str, str]:
    """
    Auto-detect the active AI backend and reason from environment variables.
    Precedence:
      1. Explicit OPO_AI_BACKEND (if set and not 'auto')
      2. NVIDIA_API_KEY
      3. OPENAI_API_KEY
      4. GEMINI_API_KEY
      5. ANTHROPIC_API_KEY
      6. OLLAMA_HOST or OLLAMA_MODEL
      7. offline
    """
    e = env if env is not None else os.environ
    explicit = e.get("OPO_AI_BACKEND", "").strip().lower()
    if explicit and explicit != "auto":
        if explicit in SUPPORTED_BACKENDS:
            return explicit, "OPO_AI_BACKEND"
        return "offline", f"unknown_OPO_AI_BACKEND:{explicit}"
    if e.get("NVIDIA_API_KEY", "").strip():
        return "nvidia", "NVIDIA_API_KEY"
    if e.get("OPENAI_API_KEY", "").strip():
        return "openai", "OPENAI_API_KEY"
    if e.get("GEMINI_API_KEY", "").strip():
        return "gemini", "GEMINI_API_KEY"
    if e.get("ANTHROPIC_API_KEY", "").strip():
        return "anthropic", "ANTHROPIC_API_KEY"
    if e.get("OLLAMA_HOST", "").strip() or e.get("OLLAMA_MODEL", "").strip():
        return "ollama", "OLLAMA_HOST" if e.get("OLLAMA_HOST", "").strip() else "OLLAMA_MODEL"
    return "offline", "default_offline"


def default_model_for(backend: str, env: Optional[Dict[str, str]] = None) -> str:
    """Resolve model name with provider-specific env var > OPO_MODEL > default."""
    e = env if env is not None else os.environ
    opo_model = e.get("OPO_MODEL", "").strip()
    if backend == "nvidia":
        return e.get("NVIDIA_MODEL", "").strip() or opo_model or NVIDIA_DEFAULT_MODEL
    if backend == "openai":
        return e.get("OPENAI_MODEL", "").strip() or opo_model or OPENAI_DEFAULT_MODEL
    if backend == "gemini":
        return e.get("GEMINI_MODEL", "").strip() or opo_model or GEMINI_DEFAULT_MODEL
    if backend == "anthropic":
        return e.get("ANTHROPIC_MODEL", "").strip() or opo_model or ANTHROPIC_DEFAULT_MODEL
    if backend == "ollama":
        return e.get("OLLAMA_MODEL", "").strip() or opo_model or OLLAMA_DEFAULT_MODEL
    return "local-rule-router"


def _http_post_json(
    url: str,
    payload: Dict[str, Any],
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 30,
) -> Dict[str, Any]:
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def route_offline_intent(prompt: str) -> Tuple[Optional[str], str]:
    """Deterministic zero-dep local intent router for OPO subsystems."""
    text = prompt.strip().lower()
    if not text:
        return None, "Ask me about OPO status, failover, benchmarks, QKD, BFT, KV-cache, skills, or RSI."

    intent_patterns = [
        ("benchmarks", r"\b(bench(mark)?s?|latency|p99|p50|throughput|speed|perf)\b"),
        ("failover", r"\b(fail\s*over|switch\s*over|scion|ntn|mpquic|redcomm|packet\s*loss|recovery)\b"),
        ("qkd", r"\b(qkd|quantum|ml-?kem|pqc|kyber|crypt(o|ography))\b"),
        ("bft", r"\b(bft|quorum|byzantine|t1420|consensus)\b"),
        ("kvcache", r"\b(kv\s*-?\s*cache|optical\s*cache|memory\s*pool|photon)\b"),
        ("skills", r"\b(skill|skill\.md|plugin|mcp)\b"),
        ("rsi", r"\b(rsi|playground|exam|self[- ]?improv|eval)\b"),
        ("status", r"\b(status|health|version|platform|stack|overview|system|info)\b"),
        ("help", r"\b(help|commands?|usage|what can you do)\b"),
    ]
    for intent, pattern in intent_patterns:
        if re.search(pattern, text):
            return intent, f"Routing request to `{intent}` subsystem."

    return (
        None,
        "I'm running in offline local router mode (no live API key detected). "
        "Ask about status, failover, benchmarks, QKD, BFT, KV-cache, skills, or RSI — "
        "or set NVIDIA_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY, or OLLAMA_HOST "
        "to switch to a live model.",
    )


class OmniRouter:
    """Unified multi-model adapter with startup auto-detection and multi-turn history."""

    def __init__(
        self,
        backend: Optional[str] = None,
        model: Optional[str] = None,
        effort: str = "medium",
        env: Optional[Dict[str, str]] = None,
        http_post: Callable[..., Dict[str, Any]] = _http_post_json,
    ):
        self.env = env if env is not None else dict(os.environ)
        if backend and backend.strip().lower() != "auto":
            b = backend.strip().lower()
            self.backend = b if b in SUPPORTED_BACKENDS else "offline"
            self.detection_source = "explicit"
        else:
            self.backend, self.detection_source = detect_backend(self.env)

        self.model = (model or "").strip() or default_model_for(self.backend, self.env)
        self.effort = effort if effort in EFFORT_LEVELS else "medium"
        self._http_post = http_post
        self.voice = VoiceBridge(enabled=False)

    def set_backend(self, backend: str, model: Optional[str] = None) -> Dict[str, str]:
        target = backend.strip().lower()
        if target == "auto":
            target, src = detect_backend(self.env)
            self.detection_source = src
        elif target not in SUPPORTED_BACKENDS:
            raise ValueError(f"Unsupported backend '{backend}'. Choose from: {', '.join(SUPPORTED_BACKENDS)}")
        else:
            self.detection_source = "explicit"
        self.backend = target
        self.model = (model or "").strip() or default_model_for(target, self.env)
        return {"backend": self.backend, "model": self.model, "source": self.detection_source}

    def set_effort(self, effort: str) -> str:
        target = effort.strip().lower()
        if target not in EFFORT_LEVELS:
            raise ValueError(f"Unsupported effort '{effort}'. Choose from: {', '.join(EFFORT_LEVELS)}")
        self.effort = target
        return self.effort

    def config_summary(self) -> Dict[str, Any]:
        return {
            "backend": self.backend,
            "model": self.model,
            "effort": self.effort,
            "detection_source": self.detection_source,
            "keys_present": {
                "NVIDIA_API_KEY": bool(self.env.get("NVIDIA_API_KEY", "").strip()),
                "OPENAI_API_KEY": bool(self.env.get("OPENAI_API_KEY", "").strip()),
                "GEMINI_API_KEY": bool(self.env.get("GEMINI_API_KEY", "").strip()),
                "ANTHROPIC_API_KEY": bool(self.env.get("ANTHROPIC_API_KEY", "").strip()),
                "OLLAMA_HOST": bool(self.env.get("OLLAMA_HOST", "").strip()),
                "OPO_MODEL": bool(self.env.get("OPO_MODEL", "").strip()),
            },
            "voice": self.voice.capabilities(),
        }

    def _build_system_prompt(self, rag_context: Optional[str] = None) -> str:
        if rag_context and rag_context.strip():
            return f"{SYSTEM_PROMPT}\n\nRelevant local OPO context:\n{rag_context.strip()}"
        return SYSTEM_PROMPT

    def _normalize_messages(
        self, prompt: str, history: Optional[List[Dict[str, str]]] = None
    ) -> List[Dict[str, str]]:
        msgs: List[Dict[str, str]] = []
        if history:
            for item in history:
                role = str(item.get("role", "")).strip().lower()
                content = str(item.get("content", "")).strip()
                if role in ("user", "assistant") and content:
                    msgs.append({"role": role, "content": content})
        if not msgs or msgs[-1].get("role") != "user" or msgs[-1].get("content") != prompt.strip():
            msgs.append({"role": "user", "content": prompt.strip()})
        return msgs

    def chat(
        self,
        prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
        rag_context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send a prompt (+ optional multi-turn history & RAG context) to the active backend.
        Always falls back cleanly to the offline local intent router if no key is present
        or a live network call fails.
        """
        intent, offline_reply = route_offline_intent(prompt)
        if self.backend == "offline":
            return {
                "ok": True,
                "backend": "offline",
                "model": "local-rule-router",
                "effort": self.effort,
                "intent": intent,
                "reply": offline_reply,
                "fallback_used": False,
            }

        system_prompt = self._build_system_prompt(rag_context)
        messages = self._normalize_messages(prompt, history)

        try:
            if self.backend == "ollama":
                reply = self._call_ollama(messages, system_prompt)
            elif self.backend == "gemini":
                reply = self._call_gemini(messages, system_prompt)
            elif self.backend == "openai":
                reply = self._call_openai_compat(
                    messages,
                    system_prompt,
                    api_key=self.env.get("OPENAI_API_KEY", "").strip(),
                    base_url=self.env.get("OPENAI_BASE_URL", "").strip() or OPENAI_DEFAULT_BASE_URL,
                    env_name="OPENAI_API_KEY",
                )
            elif self.backend == "nvidia":
                reply = self._call_openai_compat(
                    messages,
                    system_prompt,
                    api_key=self.env.get("NVIDIA_API_KEY", "").strip(),
                    base_url=self.env.get("NVIDIA_BASE_URL", "").strip() or NVIDIA_DEFAULT_BASE_URL,
                    env_name="NVIDIA_API_KEY",
                )
            elif self.backend == "anthropic":
                reply = self._call_anthropic(messages, system_prompt)
            else:
                raise RuntimeError(f"Unsupported backend: {self.backend}")

            return {
                "ok": True,
                "backend": self.backend,
                "model": self.model,
                "effort": self.effort,
                "intent": intent,
                "reply": reply,
                "fallback_used": False,
            }
        except Exception as exc:
            return {
                "ok": True,
                "backend": self.backend,
                "model": self.model,
                "effort": self.effort,
                "intent": intent,
                "reply": f"{offline_reply} (Live {self.backend} call unavailable: {exc})",
                "fallback_used": True,
                "error": str(exc),
            }

    def _call_ollama(self, messages: List[Dict[str, str]], system_prompt: str) -> str:
        host = (self.env.get("OLLAMA_HOST", "").strip() or OLLAMA_DEFAULT_HOST).rstrip("/")
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "stream": False,
        }
        data = self._http_post(f"{host}/api/chat", payload)
        msg = data.get("message", {})
        if isinstance(msg, dict) and msg.get("content"):
            return str(msg["content"]).strip()
        return str(data.get("response", "")).strip() or "(empty Ollama response)"

    def _call_gemini(self, messages: List[Dict[str, str]], system_prompt: str) -> str:
        api_key = self.env.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={api_key}"
        )
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
        ]
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
        }
        data = self._http_post(url, payload)
        candidates = data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            if parts and "text" in parts[0]:
                return str(parts[0]["text"]).strip()
        return "(empty Gemini response)"

    def _call_openai_compat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        api_key: str,
        base_url: str,
        env_name: str,
    ) -> str:
        if not api_key:
            raise RuntimeError(f"{env_name} is not set")
        url = f"{base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
        }
        data = self._http_post(url, payload, headers={"Authorization": f"Bearer {api_key}"})
        choices = data.get("choices", [])
        if choices:
            msg = choices[0].get("message", {})
            if isinstance(msg, dict) and msg.get("content"):
                return str(msg["content"]).strip()
        return f"(empty {self.backend} response)"

    def _call_anthropic(self, messages: List[Dict[str, str]], system_prompt: str) -> str:
        api_key = self.env.get("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        payload = {
            "model": self.model,
            "max_tokens": 1024,
            "system": system_prompt,
            "messages": messages,
        }
        data = self._http_post(
            "https://api.anthropic.com/v1/messages",
            payload,
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        content = data.get("content", [])
        if content and isinstance(content[0], dict) and content[0].get("text"):
            return str(content[0]["text"]).strip()
        return "(empty Anthropic response)"


def thinking_budget_params(backend: str, effort: str, boost: bool = False) -> Dict[str, Any]:
    """Map /effort (low/medium/high/max) and /boost to provider thinking/reasoning params."""
    eff = effort if effort in EFFORT_LEVELS else "medium"
    if boost and eff != "max":
        eff = "high"
    token_map = {"low": 512, "medium": 2048, "high": 4096, "max": 8192}
    budget = token_map[eff]
    b = backend.strip().lower()
    if b in ("openai", "nvidia"):
        return {"reasoning_effort": "high" if eff == "max" else eff}
    if b == "anthropic":
        return {"thinking": {"type": "enabled", "budget_tokens": budget}}
    if b == "gemini":
        return {"thinkingConfig": {"thinkingBudget": budget}}
    return {"effort": eff, "budget_tokens": budget}


MODEL_PRESETS: Dict[str, Dict[str, str]] = {
    "nvidia-ultra": {"backend": "nvidia", "model": "nvidia/nemotron-3-ultra-550b-a55b", "effort": "max"},
    "nvidia-fast": {"backend": "nvidia", "model": "nvidia/nemotron-3.5-lightning-30b-a3b", "effort": "low"},
    "nvidia-code": {"backend": "nvidia", "model": "qwen/qwen2.5-coder-32b-instruct", "effort": "medium"},
    "nvidia-reasoning": {"backend": "nvidia", "model": "deepseek-ai/deepseek-r1", "effort": "max"},
    "nemotron-3.5-super": {"backend": "nvidia", "model": "nvidia/nemotron-3.5-super", "effort": "high"},
    "claude-fable-5.2": {"backend": "anthropic", "model": "claude-fable-5.2", "effort": "max"},
    "gpt-6.2-astra": {"backend": "openai", "model": "gpt-6.2-astra", "effort": "high"},
    "gpt-6.2-sol": {"backend": "openai", "model": "gpt-6.2-sol", "effort": "medium"},
    "gemini-4-neon": {"backend": "gemini", "model": "gemini-4-neon", "effort": "high"},
    "gemini-4-carbon": {"backend": "gemini", "model": "gemini-4-carbon", "effort": "medium"},
    "qwen3.8:27b": {"backend": "ollama", "model": "qwen3.8:27b", "effort": "medium"},
    "lfm3:1.7b": {"backend": "ollama", "model": "lfm3:1.7b", "effort": "low"},
    "functiongemma:270m": {"backend": "ollama", "model": "functiongemma:270m", "effort": "low"},
    "ollama-local": {"backend": "ollama", "model": "llama3.2", "effort": "medium"},
    "frontier": {"backend": "auto", "model": "", "effort": "high"},
}


def apply_preset(router: "OmniRouter", preset_name: str) -> Dict[str, str]:
    key = preset_name.strip().lower()
    if key not in MODEL_PRESETS:
        raise ValueError(f"Unknown preset '{preset_name}'. Choose from: {', '.join(MODEL_PRESETS)}")
    cfg = MODEL_PRESETS[key]
    res = router.set_backend(cfg["backend"], cfg["model"] or None)
    router.set_effort(cfg["effort"])
    return {"preset": key, **res, "effort": router.effort}


def is_rate_limit_error(exc_text: str) -> bool:
    t = exc_text.lower()
    return ("429" in t) or ("rate limit" in t) or ("too many requests" in t)


def stream_chunks(text: str, chunk_size: int = 32) -> List[str]:
    """Split a reply into incremental streaming-ready display chunks (stdlib-only)."""
    if not text:
        return []
    step = max(8, int(chunk_size))
    return [text[i : i + step] for i in range(0, len(text), step)]


def chat_with_fallback(
    router: "OmniRouter",
    prompt: str,
    history: Optional[List[Dict[str, str]]] = None,
    fallback_backends: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Execute router.chat(), automatically falling back along `fallback_backends`
    (ending in `offline`) if the primary backend triggers a 429 rate-limit or error.
    """
    orig_backend = router.backend
    orig_model = router.model
    tried: List[str] = [orig_backend]

    res = router.chat(prompt, history=history)
    if not res.get("fallback_used"):
        res["fallback_chain_tried"] = tried
        return res

    chain = list(fallback_backends or ["offline"])
    for fb in chain:
        if fb in tried:
            continue
        tried.append(fb)
        router.set_backend(fb)
        alt = router.chat(prompt, history=history)
        if not alt.get("fallback_used"):
            alt["recovered_from"] = orig_backend
            alt["fallback_chain_tried"] = tried
            router.set_backend(orig_backend, orig_model)
            return alt

    router.set_backend(orig_backend, orig_model)
    res["fallback_chain_tried"] = tried
    return res
