"""
Neural Expression UI & Exact Antigravity CLI 1.5.32 Visual Parity Renderer (v1.3.0)

Pure-Python stdlib-first truecolor ANSI + Unicode half-block renderer:
- Vibrant 24-bit gradient half-block OPO emblem (▀/▄/█) — zero heavy deps, NO_COLOR-safe
- Clean left-aligned header (no heavy outer box, zero hardcoded emails/keys)
- Left amber-bar notice card (`│`) for Agent Mode + Shift+Tab shortcut
- Full-width magenta hairline composer with `? for shortcuts` + right-aligned model · effort
- 3 interactive sub-views: `/agents`, `/artifact`, and `/usage`/`/quota` (`L Models & Quota`)
- Modes: `neural` (truecolor + Unicode), `minimal` (compact), `classic` (ASCII)
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import os
import re
import shutil
import textwrap
from typing import Any, Callable, Dict, List, Optional


UI_MODES = ("neural", "minimal", "classic")

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_CYAN = "\033[96m"
_VIOLET = "\033[95m"
_MAGENTA = "\033[38;2;180;110;235m"
_GREEN = "\033[92m"
_AMBER = "\033[38;2;245;180;65m"
_RED = "\033[91m"
_BLUE = "\033[38;2;115;165;255m"
_SLATE = "\033[38;2;140;150;170m"

# 10x18 pixel grid for the half-block gradient OPO emblem (2 rows packed per terminal line via ▀/▄/█)
_OPO_PIXEL_ART: List[str] = [
    "  ####    ####    ####  ",
    " ##  ##  ##  ##  ##  ## ",
    "##    ## ##  ## ##    ##",
    "##    ## #####  ##    ##",
    "##    ## ##     ##    ##",
    " ##  ##  ##      ##  ## ",
    "  ####   ##       ####  ",
    "                        ",
]

NEURAL_STATES: Dict[str, Dict[str, Any]] = {
    "idle": {"glyph": "◯", "ascii": "[IDLE]", "frames": ["◯", "◌", "◯"], "color": _CYAN, "tone": "calm"},
    "listening": {"glyph": "◉", "ascii": "[LISTEN]", "frames": ["◉", "◎", "●", "◎"], "color": _GREEN, "tone": "attentive"},
    "thinking": {"glyph": "◈", "ascii": "[THINK]", "frames": ["◈", "◇", "◆", "◇"], "color": _VIOLET, "tone": "focused"},
    "reading": {"glyph": "▤", "ascii": "[READ]", "frames": ["▤", "▥", "▦"], "color": _BLUE, "tone": "grounding"},
    "calling_tool": {"glyph": "⚙", "ascii": "[TOOL]", "frames": ["⚙", "⟳", "⚙"], "color": _AMBER, "tone": "executing"},
    "swarming": {"glyph": "⬡", "ascii": "[SWARM]", "frames": ["⬡", "⬢", "⬡"], "color": _CYAN, "tone": "parallel"},
    "verifying": {"glyph": "✓", "ascii": "[VERIFY]", "frames": ["◴", "◷", "◶", "◵", "✓"], "color": _GREEN, "tone": "rigorous"},
    "acting": {"glyph": "▶", "ascii": "[ACT]", "frames": ["▷", "▸", "▶"], "color": _AMBER, "tone": "guarded"},
}


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def visual_len(text: str) -> int:
    return len(strip_ansi(text))


def _rgb_fg(r: int, g: int, b: int) -> str:
    return f"\033[38;2;{r};{g};{b}m"


def _rgb_bg(r: int, g: int, b: int) -> str:
    return f"\033[48;2;{r};{g};{b}m"


def _grad_color(t: float, row_t: float) -> tuple[int, int, int]:
    """Smooth vibrant gradient inspired by Antigravity Termux banner (amber -> violet -> cyan -> blue)."""
    if t < 0.35:
        u = t / 0.35
        r = int(250 - 70 * u)
        g = int(175 - 65 * u + 40 * row_t)
        b = int(65 + 175 * u)
    elif t < 0.7:
        u = (t - 0.35) / 0.35
        r = int(180 - 125 * u)
        g = int(110 + 100 * u)
        b = int(240 + 15 * u)
    else:
        u = (t - 0.7) / 0.3
        r = int(55 - 20 * u)
        g = int(210 - 95 * u)
        b = int(255)
    return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


@dataclasses.dataclass
class NeuralEvent:
    state: str
    detail: str
    tone: str
    confidence: Optional[float]
    frame: int
    timestamp_utc: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "state": self.state,
            "detail": self.detail,
            "tone": self.tone,
            "confidence": self.confidence,
            "frame": self.frame,
            "timestamp_utc": self.timestamp_utc,
        }


def resolve_term_columns(env: Optional[Dict[str, str]] = None, default: int = 52) -> int:
    e = env if env is not None else os.environ
    raw = e.get("TERM_COLUMNS", "").strip()
    if raw.isdigit():
        return max(36, min(int(raw), 200))
    try:
        cols = shutil.get_terminal_size(fallback=(default, 24)).columns
        return max(36, min(cols, 200))
    except Exception:
        return default


def _truncate(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    if width <= 3:
        return text[:width]
    return text[: width - 3] + "..."


def _wrap_paragraphs(text: str, width: int) -> List[str]:
    w = max(16, int(width))
    out: List[str] = []
    for raw_line in text.splitlines() or [""]:
        if not raw_line.strip():
            out.append("")
            continue
        wrapped = textwrap.wrap(raw_line, width=w, break_long_words=True, break_on_hyphens=False)
        out.extend(wrapped or [""])
    return out


def _short_cwd(cwd: Optional[str] = None) -> str:
    path = str(cwd or os.getcwd())
    home = os.path.expanduser("~")
    if home and path.startswith(home):
        return "~" + path[len(home):]
    return path


class NeuralExpressionUI:
    """Antigravity CLI 1.5.32 visual parity renderer with structured event hooks."""

    def __init__(
        self,
        mode: str = "neural",
        use_color: Optional[bool] = None,
        env: Optional[Dict[str, str]] = None,
    ):
        self.env = env if env is not None else os.environ
        m = mode.strip().lower()
        self.mode = m if m in UI_MODES else "neural"
        self.no_color = bool(self.env.get("NO_COLOR", "").strip())
        self.use_color = (not self.no_color) if use_color is None else (bool(use_color) and not self.no_color)
        self._frame = 0
        self._subscribers: List[Callable[[NeuralEvent], None]] = []
        self.last_event: Optional[NeuralEvent] = None

    def _c(self, code: str, text: str) -> str:
        if self.use_color and not self.no_color and code:
            return f"{code}{text}{_RESET}"
        return text

    def set_mode(self, mode: str) -> str:
        target = mode.strip().lower()
        if target not in UI_MODES:
            raise ValueError(f"Unsupported UI mode '{mode}'. Choose from: {', '.join(UI_MODES)}")
        self.mode = target
        return self.mode

    def subscribe(self, fn: Callable[[NeuralEvent], None]) -> None:
        self._subscribers.append(fn)

    def emit(self, state: str, detail: str = "", confidence: Optional[float] = None) -> NeuralEvent:
        key = state.strip().lower()
        spec = NEURAL_STATES.get(key, NEURAL_STATES["idle"])
        ev = NeuralEvent(
            state=key if key in NEURAL_STATES else "idle",
            detail=detail.strip(),
            tone=spec["tone"],
            confidence=confidence,
            frame=self._frame,
            timestamp_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        )
        self._frame += 1
        self.last_event = ev
        for sub in self._subscribers:
            try:
                sub(ev)
            except Exception:
                pass
        return ev

    def render_emblem_banner(self) -> str:
        """Render vibrant 24-bit gradient half-block OPO emblem (▀/▄/█)."""
        if self.mode == "classic":
            return "\n".join(line.rstrip() for line in _OPO_PIXEL_ART if line.strip())
        rows = _OPO_PIXEL_ART
        height = len(rows)
        width = len(rows[0])
        out: List[str] = []
        for y in range(0, height, 2):
            top = rows[y]
            bot = rows[y + 1] if y + 1 < height else " " * width
            line_chars: List[str] = []
            for x in range(width):
                tp = top[x] != " "
                bt = bot[x] != " "
                if not tp and not bt:
                    line_chars.append(" ")
                    continue
                if self.use_color and not self.no_color:
                    tr, tg, tb = _grad_color(x / max(1, width - 1), y / max(1, height - 1))
                    br, bg, bb = _grad_color(x / max(1, width - 1), (y + 1) / max(1, height - 1))
                    if tp and bt:
                        line_chars.append(f"{_rgb_fg(tr, tg, tb)}{_rgb_bg(br, bg, bb)}▀{_RESET}")
                    elif tp:
                        line_chars.append(f"{_rgb_fg(tr, tg, tb)}▀{_RESET}")
                    else:
                        line_chars.append(f"{_rgb_fg(br, bg, bb)}▄{_RESET}")
                else:
                    if tp and bt:
                        line_chars.append("█")
                    elif tp:
                        line_chars.append("▀")
                    else:
                        line_chars.append("▄")
            out.append("".join(line_chars).rstrip())
        return "\n".join(ln for ln in out if ln)

    def render_header_card(
        self,
        version: str,
        backend: str,
        model: str,
        effort: str,
        persistence: str = "session",
        trusted: bool = False,
        columns: Optional[int] = None,
        cwd: Optional[str] = None,
        include_emblem: bool = True,
    ) -> str:
        """Exact Antigravity CLI 1.5.32 clean left-aligned header (no heavy outer box)."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        emblem = self.render_emblem_banner() if (include_emblem and self.mode != "minimal") else ""
        line1 = self._c(f"{_BOLD}{_BLUE}", f"OPO CLI v{version}")
        line2 = self._c(_SLATE, "local / env-configured")
        mode_tag = f"{model} ({effort.capitalize()})" if backend != "offline" else f"{backend}:{model} ({effort.capitalize()})"
        line3 = self._c(_SLATE, _truncate(mode_tag, width))
        line4 = self._c(_DIM, _truncate(_short_cwd(cwd), width))
        parts = ([emblem, ""] if emblem else []) + [line1, line2, line3, line4]
        return "\n".join(parts)

    def render_notice_card(
        self,
        agent_mode: str = "Auto",
        columns: Optional[int] = None,
    ) -> str:
        """Left amber-bar callout matching Antigravity CLI's default agent-mode notice."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        inner = max(20, width - 3)
        bar = self._c(_AMBER, "│") if self.mode != "classic" else "|"
        lines_txt = [
            f"{agent_mode} is now the default agent mode",
            "Press Shift+Tab to switch agent modes, or change Agent Mode in /config.",
            "esc to dismiss",
        ]
        out: List[str] = []
        for idx, raw in enumerate(lines_txt):
            for sub in _wrap_paragraphs(raw, inner):
                styled = self._c(_SLATE, sub) if idx == 2 else sub
                out.append(f"{bar} {styled}")
        return "\n".join(out)

    def render_composer_frame(
        self,
        chat_mode: bool = True,
        model: str = "local-rule-router",
        effort: str = "medium",
        columns: Optional[int] = None,
        prompt_text: str = "",
        include_footer: bool = True,
    ) -> str:
        """Full-width magenta hairline composer with `? for shortcuts` and right-aligned model · effort."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        rule_ch = "-" if self.mode == "classic" else "─"
        rule = self._c(_MAGENTA, rule_ch * width)
        prompt_prefix = self._c(f"{_BOLD}{_BLUE}", "> ") if chat_mode else self._c(_CYAN, "opo> ")
        lines = [rule, f"{prompt_prefix}{prompt_text}", rule]
        if include_footer:
            left = "? for shortcuts"
            right = f"{model} · {effort}"
            gap = width - len(left) - len(right)
            if gap >= 1:
                lines.append(self._c(_SLATE, left) + (" " * gap) + self._c(_SLATE, right))
            else:
                lines.append(self._c(_SLATE, _truncate(f"{left}  {right}", width)))
        return "\n".join(lines)

    def render_offline_tip(self, columns: Optional[int] = None) -> str:
        width = columns if columns is not None else resolve_term_columns(self.env)
        tip = 'Tip: export NVIDIA_API_KEY="nvapi-..." for live NIM.'
        return "\n".join(self._c(_AMBER, ln) for ln in _wrap_paragraphs(tip, width))

    def render_user_turn(self, text: str, columns: Optional[int] = None) -> str:
        width = columns if columns is not None else resolve_term_columns(self.env)
        wrapped = _wrap_paragraphs(text.strip(), max(16, width - 2))
        if self.mode == "classic":
            return "\n".join([f"> {ln}" for ln in wrapped])
        bar = self._c(_BLUE, "│")
        return "\n".join([self._c(f"{_BOLD}{_BLUE}", "╭─ you")] + [f"{bar} {ln}" for ln in wrapped])

    def render_response_card(
        self,
        reply: str,
        state: str = "thinking",
        state_detail: str = "",
        backend: str = "offline",
        model: str = "",
        effort: str = "medium",
        verbose_meta: str = "",
        columns: Optional[int] = None,
    ) -> str:
        """Render cognitive pulse line + clean left-rail Omni response block."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        pulse = self.render(
            state,
            detail=state_detail or (f"[{effort}]" if backend != "offline" else "offline-router"),
            columns=width,
        )
        inner_w = max(16, width - 3)
        wrapped = _wrap_paragraphs(reply.strip(), inner_w)
        if self.mode == "minimal":
            out = [pulse] + wrapped
            if verbose_meta:
                out.append(self._c(_SLATE, verbose_meta))
            return "\n".join(out)
        rail_color = _CYAN if backend != "offline" else _SLATE
        rail = self._c(rail_color, "│") if self.mode != "classic" else "|"
        out = [pulse, self._c(f"{_BOLD}{_CYAN if backend != 'offline' else _AMBER}", "  omni")]
        out.extend(f"{rail} {ln}" for ln in wrapped)
        if verbose_meta:
            out.append(self._c(_SLATE, f"  {verbose_meta}"))
        return "\n".join(out)

    def render_agents_panel(
        self,
        workspace_dir: str = "./agents/",
        global_dir: str = "~/.agents/",
        agents: Optional[List[Dict[str, str]]] = None,
        active_index: int = 0,
        columns: Optional[int] = None,
    ) -> str:
        """Interactive `/agents` panel matching Antigravity CLI 1.5.32 (`103428.png`)."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        items = agents or [{"name": "default", "desc": "Default agent", "active": "true"}]
        lines = [
            self._c(_BOLD, "Create New Agents"),
            self._c(_SLATE, _truncate(f"  Workspace: {workspace_dir}", width)),
            self._c(_SLATE, _truncate(f"  Global:    {global_dir}", width)),
            "",
            self._c(_BOLD, "Available Agents"),
        ]
        for idx, ag in enumerate(items):
            dot = self._c(_GREEN, "●") if self.mode != "classic" else "*"
            name = ag.get("name", "default")
            desc = ag.get("desc", "")
            prefix = self._c(f"{_BOLD}{_BLUE}", "> ") if idx == active_index else "  "
            lines.append(_truncate(f"{prefix}{dot} {name}  {desc}", width + (18 if self.use_color else 0)))
        lines.append("")
        hint = "Keyboard: ↑/↓ Navigate · enter Select / Toggle · k Kill Active Subagent · esc Go Back"
        lines.extend(self._c(_SLATE, ln) for ln in _wrap_paragraphs(hint, width))
        return "\n".join(lines)

    def render_artifacts_panel(
        self,
        artifacts: Optional[List[Dict[str, str]]] = None,
        active_index: int = 0,
        columns: Optional[int] = None,
    ) -> str:
        """Interactive `/artifact` panel matching Antigravity CLI 1.5.32 (`103430.png`)."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        items = artifacts or []
        lines = [self._c(_BOLD, "Artifacts")]
        if not items:
            lines.append(self._c(_SLATE, "  No artifacts"))
        else:
            for idx, art in enumerate(items):
                prefix = self._c(f"{_BOLD}{_BLUE}", "> ") if idx == active_index else "  "
                label = f"{art.get('name', 'file')} ({art.get('kind', 'file')})"
                lines.append(f"{prefix}{_truncate(label, width - 4)}")
        lines.append("")
        hint = "Keyboard: ↑/↓ Navigate · p preview · enter open · ctrl+g open in editor · esc Dismiss"
        lines.extend(self._c(_SLATE, ln) for ln in _wrap_paragraphs(hint, width))
        return "\n".join(lines)

    def render_quota_panel(
        self,
        backend: str = "offline",
        model: str = "local-rule-router",
        effort: str = "medium",
        msg_count: int = 0,
        approx_tokens: int = 0,
        token_budget: int = 100000,
        session_turns_limit: int = 500,
        columns: Optional[int] = None,
    ) -> str:
        """Interactive `/usage` / `/quota` panel matching Antigravity CLI 1.5.32 (`103426.png`)."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        bar_w = max(12, min(32, width - 12))
        tok_rem_pct = max(0.0, min(100.0, 100.0 * (1.0 - approx_tokens / max(1, token_budget))))
        turn_rem_pct = max(0.0, min(100.0, 100.0 * (1.0 - msg_count / max(1, session_turns_limit))))

        def _bar(pct: float) -> str:
            filled = int(round((pct / 100.0) * bar_w))
            empty = bar_w - filled
            ch_f = "█" if self.mode != "classic" else "#"
            ch_e = "░" if self.mode != "classic" else "."
            color = _GREEN if pct >= 50 else (_AMBER if pct >= 15 else _RED)
            return f"[{self._c(color, ch_f * filled)}{self._c(_SLATE, ch_e * empty)}] {pct:5.1f}%"

        lines = [
            self._c(_BOLD, "L Models & Quota"),
            self._c(_SLATE, f"  Backend: {backend} · {model} ({effort})"),
            "",
            self._c(_BOLD, "  Session Token Budget Remaining"),
            f"  {_bar(tok_rem_pct)}",
            self._c(_SLATE, f"  Used: {approx_tokens:,} / {token_budget:,} est. tokens"),
            "",
            self._c(_BOLD, "  Turn Window Remaining"),
            f"  {_bar(turn_rem_pct)}",
            self._c(_SLATE, f"  Turns: {msg_count} / {session_turns_limit}"),
            "",
            self._c(_SLATE, "  Rate limits depend on your configured provider env key."),
            self._c(_SLATE, "↑/↓ Scroll · esc Close"),
        ]
        return "\n".join(lines)

    def render_shortcut_bar(self, columns: Optional[int] = None) -> str:
        width = columns if columns is not None else resolve_term_columns(self.env)
        items = "/ · /plan · /hud · /model · /exit"
        if width < 38:
            items = "/ · /plan · /model · /exit"
        return self._c(_SLATE, items)

    def render_composer_prompt(self, chat_mode: bool = True) -> str:
        if self.mode == "classic":
            return "> " if chat_mode else "opo> "
        return self._c(f"{_BOLD}{_BLUE}", "> ") if chat_mode else self._c(_CYAN, "opo> ")

    def render(
        self,
        state: str,
        detail: str = "",
        confidence: Optional[float] = None,
        columns: Optional[int] = None,
    ) -> str:
        ev = self.emit(state, detail=detail, confidence=confidence)
        spec = NEURAL_STATES[ev.state]
        width = columns if columns is not None else resolve_term_columns(self.env)
        narrow = width < 56
        conf_str = f" {int(round(ev.confidence * 100))}%" if ev.confidence is not None else ""
        detail_part = f" {ev.detail}" if ev.detail else ""
        if self.mode == "classic":
            return _truncate(f"{spec['ascii']}{detail_part}{conf_str}".strip(), width)
        if self.mode == "minimal":
            return _truncate(f"· {ev.state.replace('_', ' ')}{detail_part}{conf_str}".strip(), width)
        frames = spec["frames"]
        glyph = frames[ev.frame % len(frames)]
        raw = f"{glyph} {ev.state}{detail_part}{conf_str}" if narrow else f"{glyph} {ev.state.upper()} [{ev.tone}]{conf_str}{detail_part}"
        return self._c(spec["color"], _truncate(raw.strip(), width))

    def render_status_bar(
        self,
        version: str,
        backend: str,
        model: str,
        effort: str,
        msg_count: int,
        approx_tokens: int,
        trusted: bool,
        columns: Optional[int] = None,
    ) -> str:
        width = columns if columns is not None else resolve_term_columns(self.env)
        badge_color = _GREEN if backend != "offline" else _AMBER
        trust = "T" if trusted else "R"
        short_model = model if len(model) <= 18 else model.split("/")[-1][:18]
        if width < 58:
            left = self._c(badge_color, backend)
            right = f"v{version} · {effort} · {msg_count}m/{approx_tokens}t · {trust}"
            if len(f"{backend} · {right}") <= width:
                return f"{left} · {self._c(_SLATE, right)}"
            return f"{left} · {self._c(_SLATE, f'{effort} · {msg_count}m · {trust}')}"
        trust_word = "trusted" if trusted else "restricted"
        full = f"OPO v{version} | {backend}:{short_model} | eff={effort} | ui={self.mode} | {msg_count}m/~{approx_tokens}t | {trust_word}"
        return self._c(_SLATE, _truncate(full, width))
