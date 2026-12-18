"""
Pure-Python JSON-RPC 2.0 MCP Client Transport (v1.2.0)

Supports:
- **MCP 2026-07-28** stateless `_meta` capability headers and `server/discover` probe
  with automatic fallback to legacy `initialize` handshake for older servers
- **stdio** subprocess transport (`server/discover`, `initialize`, `tools/list`, `tools/call`)
- **HTTP/SSE** transport interface stubs (no external deps)
- Strictly gated behind `/permissions` workspace trust — zero auto-spawn of untrusted servers.
"""

from __future__ import annotations

import json
import subprocess
from typing import Any, Callable, Dict, List, Optional


MCP_PROTOCOL_VERSION = "2026-07-28"
MCP_LEGACY_PROTOCOL_VERSION = "2024-11-05"


def build_stateless_meta(
    client_name: str = "opo-cli",
    client_version: str = "1.2.0",
    capabilities: Optional[Dict[str, Any]] = None,
    log_level: Optional[str] = None,
) -> Dict[str, Any]:
    """Build MCP 2026-07-28 stateless `_meta` envelope fields (SEP-2575)."""
    meta: Dict[str, Any] = {
        "io.modelcontextprotocol/protocolVersion": MCP_PROTOCOL_VERSION,
        "io.modelcontextprotocol/clientCapabilities": capabilities or {},
        "io.modelcontextprotocol/clientInfo": {
            "name": client_name,
            "version": client_version,
        },
    }
    if log_level:
        meta["io.modelcontextprotocol/logLevel"] = str(log_level)
    return meta


def make_jsonrpc_request(
    req_id: int,
    method: str,
    params: Optional[Dict[str, Any]] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    p = dict(params or {})
    if meta:
        p["_meta"] = dict(meta)
    return {
        "jsonrpc": "2.0",
        "id": int(req_id),
        "method": method,
        "params": p,
    }


def parse_jsonrpc_response(raw_line: str) -> Dict[str, Any]:
    try:
        data = json.loads(raw_line)
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"invalid_jsonrpc: {exc}"}
    if not isinstance(data, dict) or data.get("jsonrpc") != "2.0":
        return {"ok": False, "error": "invalid_jsonrpc_envelope"}
    if "error" in data and data["error"] is not None:
        return {"ok": False, "error": data["error"], "id": data.get("id")}
    result = data.get("result")
    out: Dict[str, Any] = {"ok": True, "result": result, "id": data.get("id")}
    if isinstance(result, dict) and "resultType" in result:
        out["resultType"] = result["resultType"]
    return out


class McpClient:
    """Trust-gated JSON-RPC 2.0 MCP client (2026-07-28 + legacy fallback)."""

    def __init__(
        self,
        is_trusted: Callable[[], bool] = lambda: False,
        client_name: str = "opo-cli",
        client_version: str = "1.2.0",
    ):
        self.is_trusted = is_trusted
        self.client_name = client_name
        self.client_version = client_version
        self._next_id = 1
        self._proc: Optional[subprocess.Popen[str]] = None
        self.transport: str = "disconnected"
        self.protocol_version: str = MCP_LEGACY_PROTOCOL_VERSION
        self.server_info: Dict[str, Any] = {}

    def _alloc_id(self) -> int:
        rid = self._next_id
        self._next_id += 1
        return rid

    def _default_meta(self) -> Dict[str, Any]:
        return build_stateless_meta(self.client_name, self.client_version)

    def connect_stdio(self, command: List[str], timeout: float = 5.0) -> Dict[str, Any]:
        """Spawn an MCP server over stdio ONLY when workspace is trusted.

        Probes MCP 2026-07-28 `server/discover` first, falling back cleanly
        to legacy `initialize` handshake if the server does not implement it.
        """
        if not self.is_trusted():
            return {
                "ok": False,
                "error": "workspace_not_trusted",
                "note": "Run /permissions trust before connecting MCP stdio servers.",
            }
        if not command or not isinstance(command, list):
            return {"ok": False, "error": "command must be a non-empty list of args"}
        try:
            self._proc = subprocess.Popen(
                [str(c) for c in command],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
            self.transport = "stdio"
            disc = self.server_discover(timeout=timeout)
            if disc.get("ok"):
                self.protocol_version = MCP_PROTOCOL_VERSION
                return disc
            # Fallback to legacy initialize handshake for pre-2026-07-28 servers
            return self.initialize(
                client_name=self.client_name,
                client_version=self.client_version,
                timeout=timeout,
            )
        except Exception as exc:
            self.close()
            return {"ok": False, "error": str(exc)}

    def connect_http_sse(self, endpoint_url: str) -> Dict[str, Any]:
        """HTTP/SSE MCP transport stub (gated behind workspace trust)."""
        if not self.is_trusted():
            return {"ok": False, "error": "workspace_not_trusted", "note": "Run /permissions trust first."}
        self.transport = "http_sse_stub"
        return {
            "ok": True,
            "transport": "http_sse_stub",
            "endpoint": endpoint_url,
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "note": "HTTP/SSE transport adapter stub ready; live POST subscriptions/listen loop deferred.",
        }

    def _send_stdio(
        self,
        method: str,
        params: Optional[Dict[str, Any]] = None,
        timeout: float = 5.0,
        include_meta: bool = True,
    ) -> Dict[str, Any]:
        if self._proc is None or self._proc.stdin is None or self._proc.stdout is None:
            return {"ok": False, "error": "stdio_not_connected"}
        req = make_jsonrpc_request(
            self._alloc_id(),
            method,
            params,
            meta=self._default_meta() if include_meta else None,
        )
        try:
            self._proc.stdin.write(json.dumps(req) + "\n")
            self._proc.stdin.flush()
            line = self._proc.stdout.readline()
            if not line:
                return {"ok": False, "error": "eof_from_mcp_server"}
            return parse_jsonrpc_response(line)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def server_discover(self, timeout: float = 5.0) -> Dict[str, Any]:
        """MCP 2026-07-28 mandatory discovery probe (SEP-2575)."""
        res = self._send_stdio("server/discover", {}, timeout=timeout, include_meta=True)
        if res.get("ok") and isinstance(res.get("result"), dict):
            self.server_info = res["result"]
            self.protocol_version = MCP_PROTOCOL_VERSION
            res["negotiated_via"] = "server/discover"
        return res

    def initialize(
        self,
        client_name: str = "opo-cli",
        client_version: str = "1.2.0",
        timeout: float = 5.0,
    ) -> Dict[str, Any]:
        res = self._send_stdio(
            "initialize",
            {
                "protocolVersion": MCP_LEGACY_PROTOCOL_VERSION,
                "clientInfo": {"name": client_name, "version": client_version},
            },
            timeout=timeout,
            include_meta=False,
        )
        if res.get("ok") and isinstance(res.get("result"), dict):
            self.server_info = res["result"]
            self.protocol_version = MCP_LEGACY_PROTOCOL_VERSION
            res["negotiated_via"] = "initialize_legacy"
        return res

    def list_tools(self) -> Dict[str, Any]:
        if self.transport == "http_sse_stub":
            return {"ok": True, "tools": [], "mode": "http_sse_stub"}
        return self._send_stdio("tools/list", {})

    def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.is_trusted():
            return {"ok": False, "error": "workspace_not_trusted"}
        if self.transport == "http_sse_stub":
            return {"ok": False, "error": "http_sse_stub_not_live"}
        return self._send_stdio("tools/call", {"name": name, "arguments": arguments or {}})

    def close(self) -> Dict[str, Any]:
        if self._proc is not None:
            for stream in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except Exception:
                        pass
            try:
                self._proc.terminate()
                self._proc.wait(timeout=2)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None
        self.transport = "disconnected"
        return {"ok": True, "transport": self.transport}
