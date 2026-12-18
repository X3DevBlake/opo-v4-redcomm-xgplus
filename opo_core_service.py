"""
OPO OS / OPO-CORE-01 Unified Service Daemon & Pure-Python SDK (v1.4.0)

Aggregates live health, deterministic subsystem telemetry, provenance-verified
open datasets, and offline benchmark summaries behind:
  1. `OpoCoreSDK` — zero-dependency in-process Python SDK for scripts & CLI.
  2. `OpoCoreService` — localhost-only (`127.0.0.1`) HTTP/JSON telemetry daemon
     exposing `/health`, `/telemetry`, `/datasets`, and `/benchmarks`.
"""

from __future__ import annotations

import json
import platform
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

from benchmarks_runner import BenchmarksRunner
from bft_quorum import run_bft_benchmark
from datasets_manifest import DatasetCatalog
from optical_kvcache import run_kvcache_benchmark
from qkd_hybrid import run_qkd_benchmark
from redcomm_xgplus_failover import run_benchmark_simulation

CORE_SERVICE_VERSION = "1.4.0"


class OpoCoreSDK:
    """In-process SDK for OPO-CORE-01 subsystems, datasets, and telemetry."""

    def __init__(self, workspace_root: Optional[Path] = None):
        self.workspace_root = Path(workspace_root or Path.cwd()).resolve()
        self.started_at = time.time()
        self.catalog = DatasetCatalog(include_builtin=True)
        self.catalog.load_from_workspace(self.workspace_root)
        self.benchmarks = BenchmarksRunner()

    def health(self) -> Dict[str, Any]:
        return {
            "service": "opo-core-01",
            "version": CORE_SERVICE_VERSION,
            "status": "healthy",
            "uptime_s": round(max(0.0, time.time() - self.started_at), 3),
            "platform": platform.system().lower(),
            "python": platform.python_version(),
            "subsystems": {
                "redcomm_failover": "verified_offline",
                "qkd_hybrid": "verified_offline",
                "bft_quorum": "verified_offline",
                "optical_kvcache": "verified_offline",
                "datasets_catalog": "verified_offline",
                "benchmarks_runner": "verified_offline",
            },
            "verified_datasets": len(self.catalog.entries()),
        }

    def telemetry(self) -> Dict[str, Any]:
        failover = run_benchmark_simulation()
        qkd = run_qkd_benchmark()
        bft = run_bft_benchmark()
        kv = run_kvcache_benchmark()
        p99 = float(failover.get("switchover_p99_ms", 999.0))
        return {
            "service": "opo-core-01",
            "version": CORE_SERVICE_VERSION,
            "redcomm_failover": {
                "p50_ms": failover.get("switchover_p50_ms"),
                "p99_ms": p99,
                "delivery_ratio": failover.get("delivery_ratio"),
                "within_50ms_budget": p99 < 50.0,
            },
            "qkd_hybrid": {
                "ok": bool(qkd.get("ok")),
                "frames_verified": qkd.get("frames_verified"),
                "rotations": qkd.get("rotations"),
                "qber_operational_max": qkd.get("qber_operational_max"),
            },
            "bft_quorum": {
                "ok": bool(bft.get("safety_ok")),
                "rounds_committed": bft.get("rounds_committed"),
                "equivocations_blocked": bft.get("equivocations_blocked"),
                "quorum_size": bft.get("quorum_size"),
            },
            "optical_kvcache": {
                "ok": bool(kv.get("all_budgets_ok")),
                "transceiver": kv.get("transceiver"),
                "pages_placed": kv.get("pages_placed"),
                "single_stage_margin_db": kv.get("single_stage_margin_db"),
            },
            "datasets_audit": self.catalog.audit_summary(),
        }

    def datasets(self, query: str = "", category: Optional[str] = None, limit: int = 20) -> Dict[str, Any]:
        return {
            "query": query,
            "category": category,
            "audit": self.catalog.audit_summary(),
            "items": self.catalog.search(query=query, category=category, limit=limit),
        }

    def benchmark_summary(self) -> Dict[str, Any]:
        smoke = self.benchmarks.run_all_smoke()
        return {
            "ok": bool(smoke.get("ok")),
            "run_mode": smoke.get("run_mode", "offline_smoke"),
            "suites_run": smoke.get("suites_run", []),
            "passed": smoke.get("passed", 0),
            "total": smoke.get("total", 0),
            "pass_rate": smoke.get("pass_rate", 0.0),
        }


class OpoCoreService:
    """Localhost-only (`127.0.0.1`) HTTP/JSON daemon wrapping `OpoCoreSDK`."""

    def __init__(self, sdk: Optional[OpoCoreSDK] = None, host: str = "127.0.0.1", port: int = 0):
        self.sdk = sdk or OpoCoreSDK()
        self.host = host
        self.requested_port = port
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def url(self) -> str:
        if not self._server:
            return f"http://{self.host}:{self.requested_port}"
        _, actual_port = self._server.server_address
        return f"http://{self.host}:{actual_port}"

    def start(self) -> str:
        sdk = self.sdk

        class _Handler(BaseHTTPRequestHandler):
            def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
                body = json.dumps(payload, indent=2).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:  # noqa: N802
                parsed = urllib.parse.urlparse(self.path)
                qs = urllib.parse.parse_qs(parsed.query)
                if parsed.path in ("/", "/health"):
                    self._send_json(200, sdk.health())
                elif parsed.path == "/telemetry":
                    self._send_json(200, sdk.telemetry())
                elif parsed.path == "/datasets":
                    q = qs.get("q", [""])[0]
                    cat = qs.get("category", [None])[0]
                    self._send_json(200, sdk.datasets(query=q, category=cat))
                elif parsed.path == "/benchmarks":
                    self._send_json(200, sdk.benchmark_summary())
                else:
                    self._send_json(404, {"error": "not_found", "path": parsed.path})

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

        self._server = ThreadingHTTPServer((self.host, self.requested_port), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
