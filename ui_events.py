"""
Neural Expression UI & Structured Cognitive Event Bus (v0.5.0)

Pure-Python stdlib-first ANSI/Unicode terminal renderer that auto-degrades
cleanly on narrow Termux screens, non-TTY streams, Windows CMD, and NO_COLOR:
- Modes: `neural` (expressive Unicode/ANSI), `minimal` (compact 1-line), `classic` (ASCII)
- Cognitive states: idle, listening, thinking, reading, calling_tool, swarming, verifying, acting
- Structured `NeuralEvent` emitter + subscriber hooks so future web/mobile HUDs
  or `/live` screens can render the exact same state stream without rewriting CLI core.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import os
import shutil
from typing import Any, Callable, Dict, List, Optional


UI_MODES = ("neural", "minimal", "classic")

NEURAL_STATES: Dict[str, Dict[str, Any]] = {
    "idle": {
        "glyph": "◯",
        "ascii": "[IDLE]",
        "frames": ["◯", "◌", "◯"],
        "color": "\033[36m",
        "tone": "calm",
    },
    "listening": {
        "glyph": "◉",
        "ascii": "[LISTEN]",
        "frames": ["◉", "◎", "●", "◎"],
        "color": "\033[32m",
        "tone": "attentive",
    },
    "thinking": {
        "glyph": "◈",
        "ascii": "[THINK]",
        "frames": ["◈", "◇", "◆", "◇"],
        "color": "\033[35m",
        "tone": "focused",
    },
    "reading": {
        "glyph": "▤",
        "ascii": "[READ]",
        "frames": ["▤", "▥", "▦"],
        "color": "\033[34m",
        "tone": "grounding",
    },
    "calling_tool": {
        "glyph": "⚙",
        "ascii": "[TOOL]",
        "frames": ["⚙", "⟳", "⚙"],
        "color": "\033[33m",
        "tone": "executing",
    },
    "swarming": {
        "glyph": "⬡",
        "ascii": "[SWARM]",
        "frames": ["⬡", "⬢", "⬡"],
        "color": "\033[96m",
        "tone": "parallel",
    },
    "verifying": {
        "glyph": "✓",
        "ascii": "[VERIFY]",
        "frames": ["◴", "◷", "◶", "◵", "✓"],
        "color": "\033[92m",
        "tone": "rigorous",
    },
    "acting": {
        "glyph": "▶",
        "ascii": "[ACT]",
        "frames": ["▷", "▸", "▶"],
        "color": "\033[93m",
        "tone": "guarded",
    },
}

_RESET = "\033[0m"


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


def resolve_term_columns(env: Optional[Dict[str, str]] = None, default: int = 80) -> int:
    """Resolve terminal width honoring TERM_COLUMNS override for Termux/mobile testing."""
    e = env if env is not None else os.environ
    raw = e.get("TERM_COLUMNS", "").strip()
    if raw.isdigit():
        return max(32, min(int(raw), 200))
    try:
        cols = shutil.get_terminal_size(fallback=(default, 24)).columns
        return max(32, min(cols, 200))
    except Exception:
        return default


def _truncate(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    if width <= 3:
        return text[:width]
    return text[: width - 3] + "..."


class NeuralExpressionUI:
    """Expressive ANSI/Unicode cognitive state renderer with structured event hooks."""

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

    def set_mode(self, mode: str) -> str:
        target = mode.strip().lower()
        if target not in UI_MODES:
            raise ValueError(f"Unsupported UI mode '{mode}'. Choose from: {', '.join(UI_MODES)}")
        self.mode = target
        return self.mode

    def subscribe(self, fn: Callable[[NeuralEvent], None]) -> None:
        self._subscribers.append(fn)

    def emit(
        self,
        state: str,
        detail: str = "",
        confidence: Optional[float] = None,
    ) -> NeuralEvent:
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

    def render(
        self,
        state: str,
        detail: str = "",
        confidence: Optional[float] = None,
        columns: Optional[int] = None,
    ) -> str:
        """Render one cognitive-state line tailored to mode, width, and NO_COLOR."""
        ev = self.emit(state, detail=detail, confidence=confidence)
        spec = NEURAL_STATES[ev.state]
        width = columns if columns is not None else resolve_term_columns(self.env)
        narrow = width < 52

        conf_str = f" {int(round(ev.confidence * 100))}%" if ev.confidence is not None else ""
        detail_part = f" {ev.detail}" if ev.detail else ""

        if self.mode == "classic" or self.no_color and self.mode == "classic":
            line = f"{spec['ascii']}{detail_part}{conf_str}"
            return _truncate(line.strip(), width)

        if self.mode == "minimal":
            label = ev.state.replace("_", " ")
            line = f"· {label}{detail_part}{conf_str}"
            return _truncate(line.strip(), width)

        # `neural` mode — auto-degrades cleanly when narrow or NO_COLOR
        frames = spec["frames"]
        glyph = frames[ev.frame % len(frames)]
        if narrow:
            raw = f"{glyph} {ev.state}{detail_part}{conf_str}"
        else:
            raw = f"{glyph} {ev.state.upper()} [{ev.tone}]{conf_str}{detail_part}"
        trimmed = _truncate(raw.strip(), width)
        if self.use_color and not self.no_color:
            return f"{spec['color']}{trimmed}{_RESET}"
        return trimmed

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
        trust = "T" if trusted else "R"
        if width < 56:
            line = f"[OPO {version} | {backend} | {effort} | {msg_count}m/{approx_tokens}t | {trust}]"
        else:
            trust_word = "trusted" if trusted else "restricted"
            line = f"[OPO v{version} | {backend}:{model} | eff={effort} | ui={self.mode} | ctx={msg_count}m/~{approx_tokens}t | {trust_word}]"
        return _truncate(line, width)
