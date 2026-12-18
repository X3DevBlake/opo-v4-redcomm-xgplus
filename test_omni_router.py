"""Offline unit tests for v0.3.0 omni_router (auto-detect, NVIDIA NIM, OPO_MODEL, multi-turn)."""

from __future__ import annotations

import unittest
from typing import Any, Dict, List, Optional

from omni_router import (
    NVIDIA_DEFAULT_BASE_URL,
    OmniRouter,
    VoiceBridge,
    default_model_for,
    detect_backend,
    route_offline_intent,
)


class TestBackendAutoDetection(unittest.TestCase):
    def test_precedence_and_defaults(self) -> None:
        self.assertEqual(detect_backend({}), ("offline", "default_offline"))
        self.assertEqual(detect_backend({"OLLAMA_HOST": "http://127.0.0.1:11434"}), ("ollama", "OLLAMA_HOST"))
        self.assertEqual(detect_backend({"ANTHROPIC_API_KEY": "k"}), ("anthropic", "ANTHROPIC_API_KEY"))
        self.assertEqual(detect_backend({"GEMINI_API_KEY": "k"}), ("gemini", "GEMINI_API_KEY"))
        self.assertEqual(detect_backend({"OPENAI_API_KEY": "k"}), ("openai", "OPENAI_API_KEY"))
        self.assertEqual(
            detect_backend({"NVIDIA_API_KEY": "nv", "OPENAI_API_KEY": "oa"}),
            ("nvidia", "NVIDIA_API_KEY"),
        )
        self.assertEqual(
            detect_backend({"NVIDIA_API_KEY": "nv", "OPO_AI_BACKEND": "gemini"}),
            ("gemini", "OPO_AI_BACKEND"),
        )

    def test_opo_model_fallback(self) -> None:
        env = {"NVIDIA_API_KEY": "nv", "OPO_MODEL": "custom/opo-model-70b"}
        self.assertEqual(default_model_for("nvidia", env), "custom/opo-model-70b")
        self.assertEqual(default_model_for("openai", {"OPO_MODEL": "gpt-custom"}), "gpt-custom")
        self.assertEqual(
            default_model_for("openai", {"OPO_MODEL": "gpt-custom", "OPENAI_MODEL": "gpt-override"}),
            "gpt-override",
        )


class TestOmniRouter(unittest.TestCase):
    def test_offline_intent_routing(self) -> None:
        intent, _ = route_offline_intent("run failover benchmark latency")
        self.assertEqual(intent, "benchmarks")
        intent2, _ = route_offline_intent("show qkd status")
        self.assertEqual(intent2, "qkd")
        intent3, reply3 = route_offline_intent("tell me a random joke")
        self.assertIsNone(intent3)
        self.assertIn("offline", reply3.lower())

    def test_nvidia_multiturn_and_url(self) -> None:
        captured: Dict[str, Any] = {}

        def fake_post(url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
            captured["url"] = url
            captured["payload"] = payload
            captured["headers"] = headers or {}
            return {"choices": [{"message": {"content": "Turn 2 reply"}}]}

        router = OmniRouter(
            env={"NVIDIA_API_KEY": "test-only-placeholder", "OPO_MODEL": "meta/llama-3.1-8b-instruct"},
            http_post=fake_post,
        )
        self.assertEqual(router.backend, "nvidia")
        self.assertEqual(router.model, "meta/llama-3.1-8b-instruct")

        history: List[Dict[str, str]] = [
            {"role": "user", "content": "My project is OPO v4.0"},
            {"role": "assistant", "content": "Got it."},
        ]
        res = router.chat("What project did I mention?", history=history, rag_context="Spec T1420.")
        self.assertEqual(res["reply"], "Turn 2 reply")
        self.assertFalse(res["fallback_used"])
        self.assertTrue(captured["url"].startswith(NVIDIA_DEFAULT_BASE_URL))
        msgs = captured["payload"]["messages"]
        self.assertEqual(msgs[0]["role"], "system")
        self.assertIn("Spec T1420.", msgs[0]["content"])
        self.assertEqual(len(msgs), 4)
        self.assertEqual(msgs[1]["content"], "My project is OPO v4.0")
        self.assertEqual(msgs[3]["content"], "What project did I mention?")

    def test_live_error_falls_back_gracefully(self) -> None:
        def boom(*_args: Any, **_kwargs: Any) -> Dict[str, Any]:
            raise RuntimeError("network unreachable")

        router = OmniRouter(env={"OPENAI_API_KEY": "test-only-placeholder"}, http_post=boom)
        res = router.chat("check bft quorum")
        self.assertTrue(res["ok"])
        self.assertTrue(res["fallback_used"])
        self.assertEqual(res["intent"], "bft")
        self.assertIn("network unreachable", res["reply"])

    def test_voice_bridge_disabled_safe(self) -> None:
        vb = VoiceBridge(enabled=False)
        self.assertFalse(vb.speak("hello"))
        self.assertIsNone(vb.listen())
        caps = vb.capabilities()
        self.assertEqual(caps["mode"], "text_fallback")


if __name__ == "__main__":
    unittest.main()
