"""
Neural Expression UI, Sweeping Compact UFO & Swaying Alien Thinking Icon (v1.3.3)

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
import time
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
_CORAL = "\033[38;2;255;107;107m"
_NEON_MAGENTA = "\033[38;2;224;86;253m"
_NEON_VIOLET = "\033[38;2;140;94;255m"
UFO_FRAME_COUNT = 16
UFO_SAUCER_WIDTH = 11
UFO_TAGLINE = "Beam locked: opo online!"
THINKING_UFO_FRAMES = ("  <=o=> ", " <=o=>  ", "<=o=>   ", " <=o=>  ")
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
    """Coral-red -> magenta -> violet neon digital gradient matching Antigravity CLI screenshot."""
    if t < 0.5:
        u = t / 0.5
        r = int(255 - 31 * u)
        g = int(107 - 21 * u + 12 * row_t)
        b = int(107 + 146 * u)
    else:
        u = (t - 0.5) / 0.5
        r = int(224 - 84 * u)
        g = int(86 + 8 * u + 10 * row_t)
        b = int(253 + 2 * u)
    return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


def _stamp_cow(
    canvas: List[List[tuple[int, int, int]]],
    ox: int,
    oy: int,
    facing: int = 1,
    floating: bool = False,
) -> None:
    """Stamp a clear spotted pixel cow (horns, head, pink muzzle, body, spots, 4 legs)."""
    h, w = len(canvas), len(canvas[0])
    white = (248, 250, 252)
    spot = (24, 28, 42)
    pink = (255, 168, 200)
    horn = (240, 214, 150)
    # Local 9x5 sprite facing right
    sprite = [
        (7, 0, horn), (8, 0, horn),
        (5, 1, white), (6, 1, white), (7, 1, spot), (8, 1, pink),
        (0, 2, white), (1, 2, spot), (2, 2, white), (3, 2, white), (4, 2, spot), (5, 2, white), (6, 2, white),
        (0, 3, white), (1, 3, white), (2, 3, spot), (3, 3, white), (4, 3, white), (5, 3, white),
        (0, 4, white), (2, 4, white), (4, 4, white), (5, 4, white),
    ]
    if floating:
        # Slight dangling-legs tilt while lifted in tractor beam
        sprite = [
            (7, 0, horn), (8, 0, horn),
            (5, 1, white), (6, 1, white), (7, 1, spot), (8, 1, pink),
            (0, 2, white), (1, 2, spot), (2, 2, white), (3, 2, white), (4, 2, spot), (5, 2, white), (6, 2, white),
            (0, 3, white), (1, 3, white), (2, 3, spot), (3, 3, white), (4, 3, white), (5, 3, white),
            (1, 4, white), (3, 4, white), (5, 4, white), (6, 4, white),
        ]
    for dx, dy, col in sprite:
        lx = dx if facing >= 0 else (8 - dx)
        px, py = ox + lx, oy + dy
        if 0 <= py < h and 0 <= px < w:
            canvas[py][px] = col


def ufo_saucer_x(frame: int = 0, width: int = 48) -> int:
    """Return horizontal center X of the compact saucer sweeping left-to-right across frames."""
    f = frame % UFO_FRAME_COUNT
    x_min = 6
    x_max = max(x_min + 1, width - 7)
    return x_min + int(round(f * (x_max - x_min) / max(1, UFO_FRAME_COUNT - 1)))


def ufo_cow_states(frame: int = 0, width: int = 48) -> List[Dict[str, Any]]:
    """Return positions & abduction state for 3 pasture cows as the saucer sweeps left-to-right."""
    cx = ufo_saucer_x(frame, width)
    cows_x = [5, 19, 33]
    states: List[Dict[str, Any]] = []
    for idx, ox in enumerate(cows_x):
        cow_cx = ox + 4
        dx = cx - cow_cx
        if dx < -6:
            states.append({"id": idx, "x": ox, "y": 12, "status": "ground"})
        elif dx <= 6:
            # Progress 0.0 -> 1.0 as saucer sweeps over this cow; lift smoothly from y=12 up to y=6
            prog = (dx + 6) / 12.0
            lift_y = max(6, int(round(12 - 6 * prog)))
            states.append({"id": idx, "x": ox, "y": lift_y, "status": "lifting"})
        else:
            states.append({"id": idx, "x": ox, "y": 4, "status": "abducted"})
    return states


def _build_ufo_canvas(frame: int = 0) -> List[List[tuple[int, int, int]]]:
    """Build a 48x20 RGB pixel canvas: sleek 11px UFO sweeping left-to-right abducting cows."""
    w, h = 48, 20
    f = frame % UFO_FRAME_COUNT
    sky_top = (7, 8, 22)
    sky_bot = (18, 14, 42)
    canvas: List[List[tuple[int, int, int]]] = [
        [
            (
                int(sky_top[0] + (sky_bot[0] - sky_top[0]) * (y / max(1, h - 1))),
                int(sky_top[1] + (sky_bot[1] - sky_top[1]) * (y / max(1, h - 1))),
                int(sky_top[2] + (sky_bot[2] - sky_top[2]) * (y / max(1, h - 1))),
            )
            for _x in range(w)
        ]
        for y in range(h)
    ]

    # Twinkling stars across night sky
    stars = [
        (2, 1), (8, 2), (14, 1), (22, 2), (31, 1), (38, 2), (45, 1),
        (4, 6), (12, 8), (27, 6), (40, 7), (45, 9), (3, 11), (44, 12),
    ]
    for idx, (sx, sy) in enumerate(stars):
        bright = ((f + idx) % 4) in (0, 1)
        canvas[sy][sx] = (232, 244, 255) if bright else (92, 110, 152)

    # Clear pasture horizon ground line
    for x in range(w):
        canvas[17][x] = (52, 178, 132)
        canvas[18][x] = (26, 98, 76)
        canvas[19][x] = (14, 54, 44)

    # Compact sweeping UFO position & angled glowing tractor beam
    cx = ufo_saucer_x(f, w)
    pulse = 1.0 if (f % 2 == 0) else 0.82
    for y in range(5, 17):
        span = 2 + int((y - 5) * 0.62)
        for x in range(max(0, cx - span), min(w, cx + span + 1)):
            dist = abs(x - cx) / max(1, span)
            t = (y - 5) / 11.0
            br, bg, bb = _grad_color(t * 0.92, dist)
            edge_boost = 0.22 if abs(x - cx) >= span - 1 else 0.0
            chevron = 0.14 if ((y + f) % 3 == 0 and abs(x - cx) < span - 1) else 0.0
            mix = min(0.92, (0.56 - 0.26 * dist + edge_boost + chevron) * pulse)
            sr, sg, sb = canvas[y][x]
            canvas[y][x] = (
                max(0, min(255, int(sr * (1 - mix) + br * mix))),
                max(0, min(255, int(sg * (1 - mix) + bg * mix))),
                max(0, min(255, int(sb * (1 - mix) + bb * mix))),
            )

    # Sequential cow abduction as the beam passes overhead
    for cow in ufo_cow_states(f, w):
        if cow["status"] == "abducted":
            continue
        _stamp_cow(
            canvas,
            int(cow["x"]),
            int(cow["y"]),
            facing=1 if (cow["id"] % 2 == 0) else -1,
            floating=(cow["status"] == "lifting"),
        )

    # Sleek compact 11px domed UFO saucer (dx in -5..+5) with cycling neon rim lights
    ufo_y = 1 + (1 if (f % 4 in (1, 2)) else 0)
    dome_hi = (176, 248, 255)
    dome_mid = (96, 222, 255)
    hull_hi = (212, 226, 244)
    hull_mid = (138, 156, 194)
    hull_dk = (74, 86, 124)
    rim_palette = [
        (255, 107, 107),
        (224, 86, 253),
        (140, 94, 255),
        (92, 245, 232),
    ]
    for dx in range(-2, 3):
        if 0 <= cx + dx < w:
            canvas[ufo_y][cx + dx] = dome_hi if abs(dx) <= 1 else dome_mid
    for dx in range(-4, 5):
        if 0 <= cx + dx < w:
            canvas[ufo_y + 1][cx + dx] = hull_hi if abs(dx) <= 2 else hull_mid
    for dx in range(-5, 6):
        if 0 <= cx + dx < w:
            canvas[ufo_y + 2][cx + dx] = hull_mid if abs(dx) <= 3 else hull_dk
    for dx in range(-3, 4):
        if 0 <= cx + dx < w:
            canvas[ufo_y + 3][cx + dx] = hull_dk
    for idx, dx in enumerate((-4, -2, 0, 2, 4)):
        if 0 <= cx + dx < w:
            canvas[ufo_y + 2][cx + dx] = rim_palette[(idx + f) % len(rim_palette)]

    return canvas


_NEON_OPO_LINES: List[str] = [
    "  ██████╗   ██████╗    ██████╗   ",
    " ██╔═══██╗  ██╔══██╗  ██╔═══██╗  ",
    " ██║   ██║  ██████╔╝  ██║   ██║  ",
    " ██║   ██║  ██╔═══╝   ██║   ██║  ",
    " ╚██████╔╝  ██║       ╚██████╔╝  ",
]


def _neon_opo_grid() -> List[str]:
    """Crisp multi-line neon digital-code OPO block rows (fits 44-52 cols)."""
    return list(_NEON_OPO_LINES)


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
        """Render bold multi-line neon digital-code OPO block letters (coral -> magenta -> violet)."""
        lines = _neon_opo_grid()
        out: List[str] = []
        if self.use_color and not self.no_color:
            for r_idx, row in enumerate(lines):
                parts: List[str] = []
                n = max(1, len(row) - 1)
                for c_idx, ch in enumerate(row):
                    if ch == " ":
                        parts.append(" ")
                    else:
                        rgb = _grad_color(c_idx / n, r_idx / max(1, len(lines) - 1))
                        parts.append(f"{_BOLD}{_rgb_fg(*rgb)}{ch}{_RESET}")
                out.append("".join(parts).rstrip())
        else:
            out.extend(ln.rstrip() for ln in lines)
        tick = "0xOPO · 01101111 01110000 01101111"
        out.append(self._c(f"{_DIM}{_NEON_VIOLET}", tick))
        return "\n".join(out)

    def render_ufo_banner(self, frame: int = 0, columns: Optional[int] = None) -> str:
        """Render a 48-col x 10-line truecolor half-block pixel-art UFO cow-abduction scene."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        canvas = _build_ufo_canvas(frame)
        ch, cw = len(canvas), len(canvas[0])
        draw_w = min(cw, max(32, width))
        lines: List[str] = []
        for y in range(0, ch, 2):
            row_parts: List[str] = []
            for x in range(draw_w):
                top = canvas[y][x]
                bot = canvas[y + 1][x] if y + 1 < ch else (0, 0, 0)
                if self.use_color and not self.no_color:
                    row_parts.append(f"{_rgb_fg(*top)}{_rgb_bg(*bot)}▀{_RESET}")
                else:
                    lt = (top[0] + top[1] + top[2]) // 3
                    lb = (bot[0] + bot[1] + bot[2]) // 3
                    if lt > 120 and lb > 120:
                        row_parts.append("█")
                    elif lt > 120:
                        row_parts.append("▀")
                    elif lb > 120:
                        row_parts.append("▄")
                    elif lt > 68 or lb > 68:
                        row_parts.append("▒")
                    elif lt > 38 or lb > 38:
                        row_parts.append("·")
                    else:
                        row_parts.append(" ")
            lines.append("".join(row_parts))
        tagline = self._c(f"{_BOLD}{_CORAL}", UFO_TAGLINE) if (self.use_color and not self.no_color) else UFO_TAGLINE
        lines.append(tagline)
        return "\n".join(lines)

    def animate_ufo_intro(
        self,
        stream: Any = None,
        frames: int = UFO_FRAME_COUNT,
        delay: float = 0.075,
        columns: Optional[int] = None,
    ) -> int:
        """Play a crisp animated UFO intro on interactive truecolor TTYs; no-op on non-TTY/NO_COLOR."""
        if stream is None or not self.use_color or self.no_color or self.mode != "neural":
            return 0
        if not (hasattr(stream, "isatty") and stream.isatty()):
            return 0
        count = max(1, int(frames))
        first = self.render_ufo_banner(frame=0, columns=columns)
        n_lines = len(first.splitlines())
        stream.write(first + "\n")
        stream.flush()
        for idx in range(1, count):
            time.sleep(max(0.0, float(delay)))
            frame_txt = self.render_ufo_banner(frame=idx, columns=columns)
            stream.write(f"\033[{n_lines}A\r" + frame_txt + "\n")
            stream.flush()
        return count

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
        """Render neon digital-code OPO emblem, UFO cow-beam banner, tagline, and clean header."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        parts: List[str] = []
        if include_emblem and self.mode == "neural":
            parts.append(self.render_emblem_banner())
            parts.append(self.render_ufo_banner(frame=0, columns=width))
            parts.append("")
        elif include_emblem and self.mode != "minimal":
            parts.append(self.render_emblem_banner())
            parts.append("")
        line1 = self._c(f"{_BOLD}{_NEON_MAGENTA}", f"OPO CLI v{version}")
        line2 = self._c(_SLATE, "local / env-configured")
        mode_tag = f"{model} ({effort.capitalize()})" if backend != "offline" else f"{backend}:{model} ({effort.capitalize()})"
        line3 = self._c(_SLATE, _truncate(mode_tag, width))
        line4 = self._c(_DIM, _truncate(_short_cwd(cwd), width))
        parts.extend([line1, line2, line3, line4])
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

    # ── Antigravity Live Execution Trace UI (v1.3.2) ────────────────
    def render_swaying_ufo_icon(self, frame: int = 0) -> str:
        """Render swaying mini alien saucer thinking icon with neon coral/magenta/violet tint."""
        glyph = THINKING_UFO_FRAMES[frame % len(THINKING_UFO_FRAMES)]
        if not self.use_color or self.no_color:
            return glyph
        palette = (_CORAL, _NEON_MAGENTA, _NEON_VIOLET, _NEON_MAGENTA)
        return self._c(f"{_BOLD}{palette[frame % len(palette)]}", glyph)

    def render_thought_summary(
        self,
        seconds: float,
        tokens: str | int,
        summary: str = "",
        columns: Optional[int] = None,
        frame: int = 0,
    ) -> str:
        """Collapsible thought summary line with swaying alien ship thinking icon."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        sec_str = f"{int(seconds)}s" if float(seconds).is_integer() else f"{float(seconds):.1f}s"
        tok_str = str(tokens)
        icon = self.render_swaying_ufo_icon(frame=frame)
        text = _truncate(f"▸ Thought for {sec_str}, {tok_str} tokens", max(16, width - len(THINKING_UFO_FRAMES[0]) - 1))
        lines = [f"{icon} {self._c(_SLATE, text)}"]
        if summary.strip():
            body = _truncate("  " + summary.strip(), width)
            lines.append(self._c(_DIM, body))
        return "\n".join(lines)

    def render_tool_call(
        self,
        tool: str,
        target: str,
        status: str = "ok",
        expand_hint: bool = True,
        columns: Optional[int] = None,
    ) -> str:
        """Color-coded tool-call line: ● Read/Edit/Bash(...) with green/amber/red dot."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        st = status.strip().lower()
        dot_color = _GREEN if st in ("ok", "done", "success") else (_RED if st in ("err", "error", "failed") else _AMBER)
        dot = self._c(dot_color, "●")
        suffix = " (ctrl+o to expand)" if expand_hint else ""
        # Budget remaining chars for Tool(target)
        fixed_len = 2 + len(tool) + 2 + len(suffix)
        max_tgt = max(8, width - fixed_len)
        disp_tgt = target if len(target) <= max_tgt else (target[: max(3, max_tgt // 2 - 2)] + "..." + target[-(max_tgt - max(3, max_tgt // 2 - 2) - 3):])
        label = f"{tool}({disp_tgt})"
        tail = self._c(_DIM, suffix) if suffix else ""
        return f"{dot} {label}{tail}"

    def render_compact_divider(
        self,
        label: str = "Conversation compacted",
        columns: Optional[int] = None,
    ) -> str:
        """Centered horizontal rule divider emitted on /compact."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        core = f" {label.strip()} "
        if len(core) >= width:
            return self._c(_DIM, _truncate(label, width))
        rem = width - len(core)
        left = rem // 2
        right = rem - left
        return self._c(_SLATE, f"{'─' * left}{core}{'─' * right}")

    def render_activity_line(
        self,
        label: str = "Running command...",
        model: str = "",
        effort: str = "",
        columns: Optional[int] = None,
        frame: int = 0,
    ) -> str:
        """Inline swaying alien ship activity line + esc/model footer above composer."""
        width = columns if columns is not None else resolve_term_columns(self.env)
        ufo_icon = self.render_swaying_ufo_icon(frame=frame)
        spin_glyph = self._c(_CYAN, "✳")
        avail = max(12, width - len(THINKING_UFO_FRAMES[0]) - 3)
        status_line = f"{ufo_icon} {spin_glyph} {self._c(_SLATE, _truncate(label, avail))}"
        rule = self._c(_MAGENTA, "─" * width)
        left = "esc to cancel"
        right = f"{model} · {effort}" if (model and effort) else (model or effort)
        gap = width - len(left) - len(right)
        if gap >= 2:
            footer = self._c(_DIM, left) + (" " * gap) + self._c(_SLATE, right)
        else:
            footer = self._c(_DIM, _truncate(f"{left}  {right}".strip(), width))
        return f"{status_line}\n{rule}\n{footer}"

    def format_response_markdown(self, text: str, columns: Optional[int] = None) -> str:
        """Light markdown/code coloring: cyan inline backtick code/paths and magenta numbered headers."""
        if not self.use_color or self.no_color:
            return text
        out_lines: List[str] = []
        for raw in text.splitlines():
            if re.match(r"^\s*\d+\.\s+\S+", raw):
                line = re.sub(r"`([^`]+)`", lambda m: f"{_CYAN}{m.group(1)}{_RESET}{_BOLD}{_NEON_MAGENTA}", raw)
                out_lines.append(f"{_BOLD}{_NEON_MAGENTA}{line}{_RESET}")
            else:
                line = re.sub(r"`([^`]+)`", lambda m: f"{_CYAN}{m.group(1)}{_RESET}", raw)
                out_lines.append(line)
        return "\n".join(out_lines)
