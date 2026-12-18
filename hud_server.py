"""
Live HUD Bridge Server (v0.9.0)

Local `127.0.0.1` HTTP + Server-Sent Events (SSE) server streaming real-time
`thinking_panel.py` / `ui_events.py` state updates directly to `assets/thinking_hud.html`:
- `GET /` or `/thinking_hud.html`: serves the live HTML HUD with embedded SSE listener
- `GET /state`: returns current structured JSON state (`stage`, `effort`, `boost`, `plan`, `actions`)
- `GET /events`: Server-Sent Events (`text/event-stream`) pushing updates on state changes
- Pure-Python stdlib (`http.server.ThreadingHTTPServer`, `threading`, `queue`).
"""

from __future__ import annotations

import http.server
import json
import queue
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


class LiveHudServer:
    """Local 127.0.0.1 HTTP + SSE server for real-time Thinking Panel updates."""

    def __init__(
        self,
        get_state: Callable[[], Dict[str, Any]],
        render_html: Callable[[], str],
        port: int = 0,
    ):
        self.get_state = get_state
        self.render_html = render_html
        self._subscribers: List[queue.Queue[str]] = []
        self._sub_lock = threading.Lock()
        self._running = False
        parent = self

        class _HudHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                if self.path in ("/", "/thinking_hud.html", "/index.html"):
                    html_body = parent.render_html()
                    sse_script = (
                        "<script>\n"
                        "if (window.EventSource) {\n"
                        "  const es = new EventSource('/events');\n"
                        "  es.onmessage = (e) => {\n"
                        "    const pre = document.getElementById('state-json');\n"
                        "    if (pre) pre.textContent = e.data;\n"
                        "  };\n"
                        "}\n"
                        "</script>\n</body>"
                    )
                    if "</body>" in html_body:
                        html_body = html_body.replace("</body>", sse_script, 1)
                    data = html_body.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if self.path == "/state":
                    data = json.dumps(parent.get_state()).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if self.path == "/events":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    q: queue.Queue[str] = queue.Queue(maxsize=32)
                    with parent._sub_lock:
                        parent._subscribers.append(q)
                    try:
                        # Send initial snapshot immediately
                        init_payload = json.dumps(parent.get_state())
                        self.wfile.write(f"data: {init_payload}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        while parent._running:
                            try:
                                msg = q.get(timeout=0.5)
                                self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                                self.wfile.flush()
                            except queue.Empty:
                                break
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        pass
                    finally:
                        with parent._sub_lock:
                            if q in parent._subscribers:
                                parent._subscribers.remove(q)
                    return

                self.send_response(404)
                self.end_headers()

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", port), _HudHandler)
        self.port = int(self._server.server_address[1])
        self.url = f"http://127.0.0.1:{self.port}/"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def running(self) -> bool:
        return self._running

    def start(self) -> str:
        self._running = True
        self._thread.start()
        return self.url

    def broadcast(self, state: Optional[Dict[str, Any]] = None) -> int:
        payload = json.dumps(state if state is not None else self.get_state())
        sent = 0
        with self._sub_lock:
            for q in list(self._subscribers):
                try:
                    q.put_nowait(payload)
                    sent += 1
                except queue.Full:
                    pass
        return sent

    def stop(self) -> Dict[str, Any]:
        self._running = False
        self._server.shutdown()
        self._server.server_close()
        return {"ok": True, "stopped": True}
