"""
Browser DOM & Local Web-Preview Engine (v0.7.0)

Pure-Python stdlib-first module providing:
- CDP / Playwright-compatible DOM adapter interface (`open_url`, `query_selector`,
  `click_selector`, `type_selector`, `extract_dom_summary`, `screenshot`, `wait_for_selector`)
  with dry-run simulator and lightweight HTML parser fallback (zero external dependencies)
- Local website scaffold generator (`build_site_scaffold`)
- Ephemeral local HTTP preview server (`serve_local_site` on 127.0.0.1)
- Cross-platform browser launcher (`open_in_browser`: termux-open-url / xdg-open / open / webbrowser)
"""

from __future__ import annotations

import functools
import html.parser
import http.server
import os
import platform
import shutil
import subprocess
import threading
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class _SummaryHtmlParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title: str = ""
        self._in_title = False
        self.links: List[Dict[str, str]] = []
        self.buttons: List[str] = []
        self.inputs: List[str] = []
        self.headings: List[str] = []
        self._in_heading = False
        self._in_button = False

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self._in_title = True
        elif t == "a":
            self.links.append({"href": ad.get("href", ""), "id": ad.get("id", "")})
        elif t == "input":
            self.inputs.append(ad.get("name") or ad.get("id") or ad.get("type") or "input")
        elif t in ("h1", "h2", "h3"):
            self._in_heading = True
        elif t == "button":
            self._in_button = True

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t in ("h1", "h2", "h3"):
            self._in_heading = False
        elif t == "button":
            self._in_button = False

    def handle_data(self, data: str) -> None:
        s = data.strip()
        if not s:
            return
        if self._in_title:
            self.title = (self.title + " " + s).strip()
        elif self._in_heading:
            self.headings.append(s)
        elif self._in_button:
            self.buttons.append(s)


def detect_browser_opener(env: Optional[Dict[str, str]] = None) -> List[str]:
    """Return the best platform CLI browser opener command, or empty list for stdlib webbrowser."""
    e = env if env is not None else os.environ
    if e.get("TERMUX_VERSION") or "com.termux" in e.get("PREFIX", ""):
        if shutil.which("termux-open-url"):
            return ["termux-open-url"]
    sys_name = platform.system().lower()
    if sys_name == "darwin" and shutil.which("open"):
        return ["open"]
    if sys_name == "linux" and shutil.which("xdg-open"):
        return ["xdg-open"]
    if sys_name == "windows":
        return ["cmd", "/c", "start", ""]
    return []


def open_in_browser(target: str, dry_run: bool = False) -> Dict[str, Any]:
    """Open a URL or local file path in the platform browser (dry-run safe)."""
    opener = detect_browser_opener()
    if dry_run:
        return {
            "ok": True,
            "mode": "dry_run",
            "target": target,
            "command": opener + [target] if opener else ["webbrowser.open", target],
        }
    try:
        if opener:
            subprocess.Popen(opener + [target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True, "mode": "live", "target": target, "opener": opener[0]}
        opened = webbrowser.open(target)
        return {"ok": bool(opened), "mode": "live", "target": target, "opener": "webbrowser"}
    except Exception as exc:
        return {"ok": False, "target": target, "error": str(exc)}


def build_site_scaffold(site_dir: Path, name: str, title: Optional[str] = None) -> Dict[str, Any]:
    """Generate a clean zero-dep local HTML/CSS/JS website scaffold."""
    site_dir = Path(site_dir).resolve()
    site_dir.mkdir(parents=True, exist_ok=True)
    display_title = title or f"{name} — OPO Local Preview"

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{display_title}</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <main class="card">
    <h1>{display_title}</h1>
    <p>Generated locally by OPO / Omni CLI (v0.7.0) with zero external dependencies.</p>
    <button id="ping-btn" type="button">Run Health Check</button>
    <p id="status" class="status">Ready</p>
  </main>
  <script src="app.js"></script>
</body>
</html>
"""
    style_css = """* { box-sizing: border-box; }
body {
  margin: 0; font-family: system-ui, -apple-system, sans-serif;
  background: #0b1220; color: #e6edf7; display: grid; place-items: center; min-height: 100vh;
}
.card {
  width: min(92vw, 520px); padding: 28px; border-radius: 14px;
  background: #131f35; border: 1px solid #26395c;
}
h1 { margin-top: 0; font-size: 1.45rem; }
button {
  background: #2f81f7; color: #fff; border: 0; border-radius: 8px;
  padding: 10px 16px; font-weight: 600; cursor: pointer;
}
.status { margin-top: 14px; color: #7ee787; font-family: monospace; }
"""
    app_js = """document.getElementById('ping-btn').addEventListener('click', () => {
  const el = document.getElementById('status');
  el.textContent = 'OK — local preview active at ' + new Date().toLocaleTimeString();
});
"""
    (site_dir / "index.html").write_text(index_html, encoding="utf-8")
    (site_dir / "style.css").write_text(style_css, encoding="utf-8")
    (site_dir / "app.js").write_text(app_js, encoding="utf-8")
    return {
        "ok": True,
        "name": name,
        "dir": str(site_dir),
        "files": ["index.html", "style.css", "app.js"],
    }


class LocalSiteServer:
    """Ephemeral stdlib HTTP preview server bound strictly to 127.0.0.1."""

    def __init__(self, site_dir: Path, port: int = 0):
        self.site_dir = Path(site_dir).resolve()
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(self.site_dir))

        class _QuietHandler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, directory=str(site_dir), **kwargs)

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", port), _QuietHandler)
        self.port = int(self._server.server_address[1])
        self.url = f"http://127.0.0.1:{self.port}/"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def start(self) -> str:
        self._thread.start()
        return self.url

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


class BrowserDomEngine:
    """CDP/Playwright-compatible DOM engine with pure-Python offline dry-run fallback."""

    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run
        self.current_url: str = ""
        self.current_html: str = ""
        self.history: List[Dict[str, Any]] = []

    def open_url(self, url_or_path: str) -> Dict[str, Any]:
        self.current_url = url_or_path
        p = Path(url_or_path)
        if p.is_file():
            self.current_html = p.read_text(encoding="utf-8", errors="replace")
            mode = "local_file"
        else:
            mode = "dry_run" if self.dry_run else "cdp_stub"
            if not self.current_html:
                self.current_html = f"<html><head><title>{url_or_path}</title></head><body><h1>{url_or_path}</h1></body></html>"
        entry = {"ok": True, "action": "open_url", "url": url_or_path, "mode": mode}
        self.history.append(entry)
        return entry

    def extract_dom_summary(self) -> Dict[str, Any]:
        parser = _SummaryHtmlParser()
        parser.feed(self.current_html or "")
        return {
            "ok": True,
            "url": self.current_url,
            "title": parser.title,
            "headings": parser.headings[:10],
            "buttons": parser.buttons[:10],
            "inputs": parser.inputs[:10],
            "link_count": len(parser.links),
        }

    def query_selector(self, selector: str) -> Dict[str, Any]:
        matched = selector.lstrip("#.") in (self.current_html or "")
        entry = {"ok": True, "action": "query_selector", "selector": selector, "found": matched, "mode": "dry_run" if self.dry_run else "cdp_stub"}
        self.history.append(entry)
        return entry

    def click_selector(self, selector: str) -> Dict[str, Any]:
        entry = {"ok": True, "action": "click_selector", "selector": selector, "mode": "dry_run" if self.dry_run else "cdp_stub"}
        self.history.append(entry)
        return entry

    def type_selector(self, selector: str, text: str) -> Dict[str, Any]:
        entry = {"ok": True, "action": "type_selector", "selector": selector, "text": text, "mode": "dry_run" if self.dry_run else "cdp_stub"}
        self.history.append(entry)
        return entry

    def wait_for_selector(self, selector: str, timeout_ms: int = 3000) -> Dict[str, Any]:
        matched = selector.lstrip("#.") in (self.current_html or "")
        entry = {"ok": True, "action": "wait_for_selector", "selector": selector, "timeout_ms": timeout_ms, "found": matched}
        self.history.append(entry)
        return entry

    def screenshot(self, label: str = "page") -> Dict[str, Any]:
        entry = {"ok": True, "action": "screenshot", "label": label, "mode": "dry_run" if self.dry_run else "cdp_stub"}
        self.history.append(entry)
        return entry
