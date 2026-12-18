"""
Pure-Python JSON-RPC 2.0 MCP Client Transport (v0.9.0)

Supports:
- **stdio** subprocess transport (`initialize`, `tools/list`, `tools/call`) using safe list args
- **HTTP/SSE** transport interface stubs (no external deps)
- Strictly gated behind `/permissions` workspace trust — zero auto-spawn of untrusted servers.
"""

from __future__ import annotations

import json
import subprocess
from typing import Any, Callable, Dict, List, Optional


def make_jsonrpc_request(req_id: int, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": int(req_id),
        "method": method,
        "params": params or {},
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
    return {"ok": True, "result": data.get("result"), "id": data.get("id")}


class McpClient:
    """Trust-gated JSON-RPC 2.0 MCP client (stdio subprocess + HTTP/SSE stub)."""

    def __init__(self, is_trusted: Callable[[], bool] = lambda: False):
        self.is_trusted = is_trusted
        self._next_id = 1
        self._proc: Optional[subprocess.Popen[str]] = None
        self.transport: str = "disconnected"
        self.server_info: Dict[str, Any] = {}

    def _alloc_id(self) -> int:
        rid = self._next_id
        self._next_id += 1
        return rid

    def connect_stdio(self, command: List[str], timeout: float = 5.0) -> Dict[str, Any]:
        """Spawn an MCP server over stdio ONLY when workspace is trusted."""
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
            return self.initialize(timeout=timeout)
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
            "note": "HTTP/SSE transport adapter stub ready; live SSE loop deferred to full runtime.",
        }

    def _send_stdio(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 5.0) -> Dict[str, Any]:
        if self._proc is None or self._proc.stdin is None or self._proc.stdout is None:
            return {"ok": False, "error": "stdio_not_connected"}
        req = make_jsonrpc_request(self._alloc_id(), method, params)
        try:
            self._proc.stdin.write(json.dumps(req) + "\n")
            self._proc.stdin.flush()
            line = self._proc.stdout.readline()
            if not line:
                return {"ok": False, "error": "eof_from_mcp_server"}
            return parse_jsonrpc_response(line)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def initialize(self, client_name: str = "opo-cli", client_version: str = "0.9.0", timeout: float = 5.0) -> Dict[str, Any]:
        res = self._send_stdio(
            "initialize",
            {"protocolVersion": "2024-11-05", "clientInfo": {"name": client_name, "version": client_version}},
            timeout=timeout,
        )
        if res.get("ok") and isinstance(res.get("result"), dict):
            self.server_info = res["result"]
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
