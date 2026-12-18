"""
Antigravity-Style Reasoning Panel & Thinking State Engine (v0.7.0)

Zero-dependency pure-Python stdlib module tracking and rendering:
- Live cognitive reasoning stage (`idle`, `thinking`, `planning`, `reading`,
  `coding`, `calling_tool`, `swarming`, `verifying`, `acting`, `done`) + `/effort` & `/boost` badge
- Active ordered plan checklist (`pending`, `active`, `done`, `failed`)
- Completed actions timeline ("what all it's done" — files read, tools/commands, duration_ms, outcome)
- Compact ANSI/Unicode terminal view (Termux narrow-width & `NO_COLOR`-safe)
- Self-contained HTML HUD generator (`assets/thinking_hud.html`) embedding `assets/neural_thinking.svg`
  and consuming the exact same structured JSON state emitted by `to_state_dict()`.
"""

from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


COGNITIVE_STATES = (
    "idle",
    "thinking",
    "planning",
    "reading",
    "coding",
    "calling_tool",
    "swarming",
    "verifying",
    "acting",
    "done",
)

PLAN_STATUSES = ("pending", "active", "done", "failed")

_STATUS_GLYPHS = {
    "pending": "[ ]",
    "active": "[>]",
    "done": "[x]",
    "failed": "[!]",
}

_STATUS_ANSI = {
    "pending": "90",
    "active": "36",
    "done": "32",
    "failed": "31",
}


class ThinkingPanel:
    """Tracks live cognitive stage, ordered plan steps, and completed actions log."""

    def __init__(self, effort: str = "medium", boost: bool = False):
        self.stage: str = "idle"
        self.detail: str = "Ready"
        self.effort: str = effort
        self.boost: bool = bool(boost)
        self.plan: List[Dict[str, Any]] = []
        self.actions: List[Dict[str, Any]] = []
        self.updated_at: str = dt.datetime.now(dt.timezone.utc).isoformat()

    def set_stage(
        self,
        stage: str,
        detail: str = "",
        effort: Optional[str] = None,
        boost: Optional[bool] = None,
    ) -> Dict[str, Any]:
        key = stage.strip().lower()
        if key not in COGNITIVE_STATES:
            raise ValueError(f"unsupported stage '{stage}'; choose from {COGNITIVE_STATES}")
        self.stage = key
        if detail:
            self.detail = detail
        if effort is not None:
            self.effort = effort
        if boost is not None:
            self.boost = bool(boost)
        self.updated_at = dt.datetime.now(dt.timezone.utc).isoformat()
        return {"stage": self.stage, "detail": self.detail, "effort": self.effort, "boost": self.boost}

    def add_step(self, title: str, status: str = "pending") -> Dict[str, Any]:
        st = status.strip().lower()
        if st not in PLAN_STATUSES:
            raise ValueError(f"invalid step status '{status}'; choose from {PLAN_STATUSES}")
        step = {"id": len(self.plan) + 1, "title": title.strip(), "status": st}
        self.plan.append(step)
        self.updated_at = dt.datetime.now(dt.timezone.utc).isoformat()
        return step

    def set_step_status(self, step_id: int, status: str) -> bool:
        st = status.strip().lower()
        if st not in PLAN_STATUSES:
            raise ValueError(f"invalid step status '{status}'; choose from {PLAN_STATUSES}")
        for step in self.plan:
            if step["id"] == int(step_id):
                step["status"] = st
                self.updated_at = dt.datetime.now(dt.timezone.utc).isoformat()
                return True
        return False

    def clear_plan(self) -> None:
        self.plan.clear()
        self.updated_at = dt.datetime.now(dt.timezone.utc).isoformat()

    def log_action(
        self,
        kind: str,
        target: str,
        outcome: str = "ok",
        duration_ms: float = 0.0,
    ) -> Dict[str, Any]:
        entry = {
            "id": len(self.actions) + 1,
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "kind": kind.strip(),
            "target": target.strip(),
            "outcome": outcome.strip(),
            "duration_ms": round(float(duration_ms), 2),
        }
        self.actions.append(entry)
        self.updated_at = entry["timestamp_utc"]
        return entry

    def to_state_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "detail": self.detail,
            "effort": self.effort,
            "boost": self.boost,
            "updated_at": self.updated_at,
            "plan": [dict(s) for s in self.plan],
            "actions": [dict(a) for a in self.actions],
        }

    def render_terminal(self, width: int = 80, use_color: bool = True, max_actions: int = 6) -> str:
        w = max(28, int(width))

        def _c(code: str, text: str) -> str:
            return f"\033[{code}m{text}\033[0m" if use_color else text

        boost_tag = " +BOOST" if self.boost else ""
        header = f"OPO Reasoning [{self.stage.upper()}] effort={self.effort}{boost_tag}"
        if len(header) > w:
            header = header[: w - 3] + "..."
        lines = [_c("1;36", header)]

        if self.detail:
            det = self.detail if len(self.detail) <= w else self.detail[: w - 3] + "..."
            lines.append(_c("2", det))

        if self.plan:
            lines.append(_c("1", "Plan:"))
            for s in self.plan:
                glyph = _STATUS_GLYPHS.get(s["status"], "[ ]")
                row = f" {glyph} {s['id']}. {s['title']}"
                if len(row) > w:
                    row = row[: w - 3] + "..."
                lines.append(_c(_STATUS_ANSI.get(s["status"], "0"), row))
        else:
            lines.append("Plan: (empty)")

        recent = self.actions[-max(1, int(max_actions)) :]
        if recent:
            lines.append(_c("1", f"Actions ({len(self.actions)}):"))
            for a in recent:
                row = f" - {a['kind']}: {a['target']} ({a['outcome']}, {a['duration_ms']:.1f}ms)"
                if len(row) > w:
                    row = row[: w - 3] + "..."
                lines.append(row)
        else:
            lines.append("Actions: (none)")

        return "\n".join(lines)


    def render_live_trace(self, width: int = 52, use_color: bool = True, max_actions: int = 6, frame: int = 0) -> str:
        """Render Antigravity-style collapsible thought summary and colored tool-call dots."""
        from ui_events import NeuralExpressionUI

        ui = NeuralExpressionUI(mode="neural", use_color=use_color, env={} if use_color else {"NO_COLOR": "1"})
        lines: List[str] = []
        tot_ms = sum(float(a.get("duration_ms", 0.0)) for a in self.actions)
        sec = max(1.0, tot_ms / 1000.0) if tot_ms else 1.0
        toks = max(120, len(self.detail) * 4 + len(self.actions) * 65)
        lines.append(ui.render_thought_summary(sec, toks, self.detail or self.stage, columns=width, frame=frame))
        recent = self.actions[-max(1, int(max_actions)) :]
        kind_map = {"read": "Read", "file_read": "Read", "edit": "Edit", "write": "Edit", "bash": "Bash", "cmd": "Bash", "exec": "Bash"}
        for idx, a in enumerate(recent):
            raw_kind = str(a.get("kind", "Bash")).lower()
            label = kind_map.get(raw_kind, raw_kind.capitalize())
            out = str(a.get("outcome", "ok")).lower()
            st = "ok" if out in ("ok", "done", "pass", "success") else ("err" if "err" in out or "fail" in out else "warn")
            lines.append(ui.render_tool_call(label, str(a.get("target", "")), status=st, expand_hint=(idx == len(recent) - 1), columns=width))
        return "\n".join(lines)

    def render_trace(self, width: int = 80, use_color: bool = False) -> str:
        w = max(28, int(width))
        if not self.actions:
            return "Trace: (no completed actions)"
        lines = [f"Trace ({len(self.actions)} completed actions):"]
        for a in self.actions:
            row = f" {a['id']}. [{a['kind']}] {a['target']} -> {a['outcome']} ({a['duration_ms']:.1f}ms)"
            if len(row) > w:
                row = row[: w - 3] + "..."
            lines.append(row)
        return "\n".join(lines)

    def build_hud_html(self, svg_path: Optional[Path] = None) -> str:
        if svg_path is None:
            svg_path = Path(__file__).resolve().parent / "assets" / "neural_thinking.svg"
        if svg_path.is_file():
            svg_markup = svg_path.read_text(encoding="utf-8")
        else:
            svg_markup = '<svg viewBox="0 0 120 120" width="160" height="160"><circle cx="60" cy="60" r="36" fill="#38bdf8"/></svg>'

        svg_markup = svg_markup.replace('class="opo-neural state-idle"', f'class="opo-neural state-{self.stage}"')
        svg_markup = svg_markup.replace('data-state="idle"', f'data-state="{self.stage}"')
        svg_markup = svg_markup.replace(">IDLE</text>", f">{html.escape(self.stage.upper())}</text>")

        state_json = json.dumps(self.to_state_dict(), indent=2)
        plan_rows = "".join(
            f'<li class="step {html.escape(s["status"])}">'
            f'<span class="glyph">{html.escape(_STATUS_GLYPHS.get(s["status"], "[ ]"))}</span> '
            f'{s["id"]}. {html.escape(s["title"])}</li>'
            for s in self.plan
        ) or '<li class="muted">No active plan steps.</li>'

        action_rows = "".join(
            f'<li><strong>{html.escape(a["kind"])}</strong>: {html.escape(a["target"])} '
            f'<span class="meta">({html.escape(a["outcome"])}, {a["duration_ms"]:.1f}ms)</span></li>'
            for a in self.actions
        ) or '<li class="muted">No completed actions yet.</li>'

        boost_badge = ' <span class="badge boost">BOOST</span>' if self.boost else ""
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>OPO Reasoning Panel HUD</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: system-ui, -apple-system, sans-serif;
      background: #070d18; color: #e2e8f0; padding: 20px;
    }}
    .grid {{
      max-width: 920px; margin: 0 auto; display: grid; gap: 16px;
      grid-template-columns: minmax(220px, 280px) 1fr;
    }}
    @media (max-width: 680px) {{ .grid {{ grid-template-columns: 1fr; }} }}
    .card {{
      background: #0f172a; border: 1px solid #1e293b; border-radius: 16px; padding: 18px;
    }}
    .svg-wrap {{ display: grid; place-items: center; }}
    .badge {{
      display: inline-block; padding: 3px 9px; border-radius: 999px;
      font-size: 0.78rem; font-weight: 600; background: #1e293b; color: #38bdf8;
    }}
    .badge.boost {{ background: #3b0764; color: #f0abfc; }}
    ul.plan {{ list-style: none; padding: 0; margin: 10px 0 0; }}
    .step {{ padding: 6px 8px; border-radius: 8px; margin-bottom: 6px; background: #131f35; }}
    .step.done {{ color: #4ade80; }}
    .step.active {{ color: #38bdf8; border: 1px solid #0284c7; }}
    .step.failed {{ color: #f87171; }}
    .meta, .muted {{ color: #94a3b8; font-size: 0.86rem; }}
    details {{ margin-top: 14px; }}
    summary {{ cursor: pointer; font-weight: 600; color: #cbd5e1; }}
    pre {{
      background: #020617; border: 1px solid #1e293b; border-radius: 10px;
      padding: 10px; overflow-x: auto; font-size: 0.76rem; color: #93c5fd;
    }}
  </style>
</head>
<body>
  <div class="grid">
    <section class="card svg-wrap">
      {svg_markup}
      <div style="margin-top: 10px; text-align: center;">
        <span class="badge">{html.escape(self.stage.upper())}</span>
        <span class="badge">effort: {html.escape(self.effort)}</span>{boost_badge}
      </div>
      <p class="muted" style="text-align:center;">{html.escape(self.detail)}</p>
    </section>
    <section class="card">
      <h2 style="margin-top:0; font-size:1.15rem;">Active Plan</h2>
      <ul class="plan">{plan_rows}</ul>
      <details open>
        <summary>Completed Actions ({len(self.actions)})</summary>
        <ul>{action_rows}</ul>
      </details>
      <details>
        <summary>Structured JSON State</summary>
        <pre id="state-json">{html.escape(state_json)}</pre>
      </details>
    </section>
  </div>
  <script id="opo-reasoning-state" type="application/json">{state_json}</script>
</body>
</html>
"""

    def write_hud_html(self, out_path: Path, svg_path: Optional[Path] = None) -> Path:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(self.build_hud_html(svg_path=svg_path), encoding="utf-8")
        return out_path
