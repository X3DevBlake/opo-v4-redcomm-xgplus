"""
Neural Expression UI, Sweeping UFO, Swaying Icon & Idle Aurora Wave (v1.3.4)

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
import math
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
_TEAL = "\033[38;2;0;188;212m"
_TEAL_DARK = "\033[38;2;0;151;167m"
_AMBER_LIGHT = "\033[38;2;255;152;0m"
UFO_FRAME_COUNT = 16
UFO_SAUCER_WIDTH = 11
UFO_TAGLINE = "Beam locked: opo online!"
THINKING_UFO_FRAMES = ("  <=o=> ", " <=o=>  ", "<=o=>   ", " <=o=>  ")
IDLE_WAVE_FRAMES = 12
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



def _aurora_color(t: float, brightness: float = 1.0) -> tuple[int, int, int]:
    """Coral (255,107,107) -> magenta (224,86,253) -> violet (140,94,255) -> cyan (72,219,251)."""
    stops = [
        (0.0, (255, 107, 107)),
        (0.33, (224, 86, 253)),
        (0.66, (140, 94, 255)),
        (1.0, (72, 219, 251)),
    ]
    u = t % 1.0
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if p0 <= u <= p1:
            f = (u - p0) / max(1e-6, p1 - p0)
            b = max(0.22, min(1.0, brightness))
            return (
                int((c0[0] + (c1[0] - c0[0]) * f) * b),
                int((c0[1] + (c1[1] - c0[1]) * f) * b),
                int((c0[2] + (c1[2] - c0[2]) * f) * b),
            )
    return (140, 94, 255)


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
    """Stamp cute spotted cow (white body, black spots, pink snout, amber horns, ears, kicking legs, tufted tail)."""
    h, w = len(canvas), len(canvas[0])
    white = (250, 250, 252)
    spot = (18, 20, 28)
    pink = (255, 118, 152)
    horn = (255, 168, 24)
    ear = (0, 188, 212)
    sprite = [
        # Amber horns + cute ear tips
        (6, 0, horn), (8, 0, horn), (5, 1, ear), (9, 1, ear),
        # Head + eyes + pink snout/muzzle
        (6, 1, white), (7, 1, white), (8, 1, white),
        (6, 2, white), (7, 2, spot), (8, 2, pink), (9, 2, pink),
        # Spotted body + tufted tail
        (0, 1, spot), (1, 2, white),
        (2, 2, white), (3, 2, spot), (4, 2, white), (5, 2, white),
        (2, 3, white), (3, 3, white), (4, 3, spot), (5, 3, white), (6, 3, white),
        # Legs (kicking angle when floating inside beam)
        (2, 4, white), (4, 4, white), (6, 4, white),
    ]
    if floating:
        sprite = [
            (6, 0, horn), (8, 0, horn), (5, 1, ear), (9, 1, ear),
            (6, 1, white), (7, 1, white), (8, 1, white),
            (6, 2, white), (7, 2, spot), (8, 2, pink), (9, 2, pink),
            (0, 0, spot), (1, 1, white),
            (2, 2, white), (3, 2, spot), (4, 2, white), (5, 2, white),
            (2, 3, white), (3, 3, white), (4, 3, spot), (5, 3, white), (6, 3, white),
            # Kicking legs
            (1, 4, white), (3, 4, white), (5, 4, white), (7, 4, white),
        ]
    for dx, dy, col in sprite:
        lx = dx if facing >= 0 else (9 - dx)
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


UFO_CYCLE_FRAMES = 48  # 3 cows x 16 frames (approach -> abduct -> fly_away -> return/respawn)


def ufo_frame_state(frame: int = 0, width: int = 48) -> Dict[str, Any]:
    """Return fluid 2D UFO abduction state: (x, y), phase, beam_on, herd_wave, and cow_states."""
    cows_x = [5, 19, 33]
    per_cow = 16
    herd_len = per_cow * len(cows_x)
    herd_wave = frame // herd_len
    hf = frame % herd_len
    target_idx = hf // per_cow
    sub = hf % per_cow
    target_ox = cows_x[target_idx]
    target_cx = target_ox + 5
    # Alternating approach direction for back-and-forth left/right motion
    from_left = (target_idx % 2 == 0)
    entry_x = -6 if from_left else width + 6
    exit_x = width + 6 if from_left else -6
    bob = math.sin(frame * 0.65) * 0.9

    if sub <= 3:
        phase = "approach"
        beam_on = False
        t = sub / 3.0
        ease = t * t * (3.0 - 2.0 * t)
        sx = entry_x + (target_cx - entry_x) * ease
        sy = max(0, int(round(0.2 + 1.4 * ease + bob * 0.6)))
    elif sub <= 9:
        phase = "abduct"
        beam_on = True
        t = (sub - 4) / 5.0
        sx = target_cx + math.sin(t * math.pi * 2.0) * 1.1
        sy = max(1, int(round(1.5 + math.sin(t * math.pi) * 0.6 + bob * 0.5)))
    elif sub <= 12:
        phase = "fly_away"
        beam_on = False
        t = (sub - 10) / 2.0
        ease = t * t
        sx = target_cx + (exit_x - target_cx) * ease
        sy = int(round(1.4 - 4.4 * ease))
    elif sub == 15 and target_idx == len(cows_x) - 1:
        phase = "respawn"
        beam_on = False
        sx = -6.0
        sy = -2
    else:
        phase = "return"
        beam_on = False
        t = (sub - 13) / 2.0
        sx = exit_x + (entry_x - exit_x) * t
        sy = int(round(-2.5 + 2.5 * t))

    cow_states: List[Dict[str, Any]] = []
    for idx, ox in enumerate(cows_x):
        if phase == "respawn":
            cow_states.append({"id": idx, "x": ox, "y": 12, "status": "ground"})
        elif idx < target_idx:
            cow_states.append({"id": idx, "x": ox, "y": 4, "status": "abducted"})
        elif idx == target_idx:
            if phase == "approach":
                cow_states.append({"id": idx, "x": ox, "y": 12, "status": "ground"})
            elif phase == "abduct":
                prog = (sub - 4) / 5.0
                lift_y = max(5, int(round(12 - 7 * prog)))
                cow_states.append({"id": idx, "x": ox, "y": lift_y, "status": "lifting"})
            else:
                cow_states.append({"id": idx, "x": ox, "y": 4, "status": "abducted"})
        else:
            cow_states.append({"id": idx, "x": ox, "y": 12, "status": "ground"})

    return {
        "frame": frame,
        "herd_wave": herd_wave,
        "target_cow": target_idx,
        "phase": phase,
        "beam_on": beam_on,
        "x": float(round(sx, 2)),
        "y": int(sy),
        "cow_states": cow_states,
    }


def _build_ufo_canvas(frame: int = 0) -> List[List[tuple[int, int, int]]]:
    """Build 48x20 RGB canvas using ufo_frame_state(): fluid 2D swoop, beam-on-only abduction, fly-away, return & respawn."""
    w, h = 48, 20
    st = ufo_frame_state(frame, width=w)
    f = frame % UFO_CYCLE_FRAMES
    canvas: List[List[tuple[int, int, int]]] = [[(4, 5, 10) for _x in range(w)] for _y in range(h)]

    cx = int(round(st["x"]))
    ufo_y = int(st["y"])
    beam_on = bool(st["beam_on"])

    # Twinkling night-sky stars (always visible)
    sky_stars = [
        (3, 2), (12, 4), (24, 1), (35, 2), (44, 5),
        (6, 9), (16, 7), (31, 6), (42, 10), (2, 13), (45, 14),
    ]
    for idx, (sx, sy) in enumerate(sky_stars):
        if 0 <= sx < w and 0 <= sy < h and ((f + idx) % 3 != 0):
            canvas[sy][sx] = (235, 245, 255) if (idx % 2 == 0) else (130, 152, 190)

    # Conical pale-yellow/white glowing beam & oval ground pool ONLY ON when abducting
    if beam_on:
        beam_top_y = max(0, ufo_y + 4)
        beam_bot_y = 17
        pulse = 1.0 if (f % 2 == 0) else 0.90
        for y in range(beam_top_y, beam_bot_y + 1):
            frac = (y - beam_top_y) / max(1, beam_bot_y - beam_top_y)
            span = 2 + int(round(frac * 6.5))
            for x in range(max(0, cx - span), min(w, cx + span + 1)):
                dist = abs(x - cx) / max(1, span)
                fade = max(0.32, (1.0 - 0.34 * dist - 0.16 * frac) * pulse)
                r = int(255 * fade)
                g = int((252 - 14 * frac) * fade)
                b = int((232 - 64 * frac) * fade)
                canvas[y][x] = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))

        pool_rx = 9
        for dx in range(-pool_rx, pool_rx + 1):
            px = cx + dx
            if 0 <= px < w:
                edge = abs(dx) / float(pool_rx)
                if edge < 0.45:
                    canvas[18][px] = (232, 238, 178)
                    canvas[17][px] = (255, 250, 200)
                else:
                    canvas[18][px] = (176, 198, 128)
                    if edge < 0.85:
                        canvas[17][px] = (212, 224, 152)

        for idx, (sx, sy) in enumerate([
            (cx - 8, 7), (cx - 7, 11), (cx - 9, 14),
            (cx + 8, 8), (cx + 7, 12), (cx + 9, 14),
        ]):
            if 0 <= sx < w and 0 <= sy < h and ((f + idx) % 2 == 0):
                canvas[sy][sx] = (255, 252, 230)

    # Render cute spotted cows (fresh herd spawns on respawn phase)
    for cow in st["cow_states"]:
        if cow["status"] == "abducted":
            continue
        _stamp_cow(
            canvas,
            int(cow["x"]),
            int(cow["y"]),
            facing=1 if (cow["id"] % 2 == 0) else -1,
            floating=(cow["status"] == "lifting"),
        )

    # Teal/cyan saucer (#00BCD4 / #0097A7), white glossy dome, 3 amber lights & amber emitter
    teal_hi = (0, 188, 212)
    teal_mid = (0, 151, 167)
    teal_dk = (0, 105, 120)
    dome_white = (246, 250, 255)
    amber = (255, 152, 0)
    amber_hi = (255, 193, 7)

    if -10 <= cx < w + 10 and -4 <= ufo_y < h:
        for dx in range(-2, 3):
            px, py = cx + dx, ufo_y
            if 0 <= px < w and 0 <= py < h:
                canvas[py][px] = dome_white
        for dx in range(-3, 4):
            px, py = cx + dx, ufo_y + 1
            if 0 <= px < w and 0 <= py < h:
                canvas[py][px] = dome_white if abs(dx) in (1, 3) else teal_hi
        for dx in range(-5, 6):
            px, py = cx + dx, ufo_y + 2
            if 0 <= px < w and 0 <= py < h:
                canvas[py][px] = teal_hi if abs(dx) <= 4 else teal_mid
        for dx in range(-4, 5):
            px, py = cx + dx, ufo_y + 3
            if 0 <= px < w and 0 <= py < h:
                canvas[py][px] = teal_dk
        if beam_on:
            for dx in range(-2, 3):
                px, py = cx + dx, ufo_y + 3
                if 0 <= px < w and 0 <= py < h:
                    canvas[py][px] = amber_hi if abs(dx) <= 1 else amber
        for idx, dx in enumerate((-3, 0, 3)):
            px, py = cx + dx, ufo_y + 2
            if 0 <= px < w and 0 <= py < h:
                canvas[py][px] = amber_hi if ((idx + f) % 3 == 0) else amber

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
        palette = (_TEAL, _AMBER_LIGHT, _TEAL_DARK, _AMBER_LIGHT)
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

    def render_idle_prompt_wave(
        self,
        frame: int = 0,
        width: Optional[int] = None,
    ) -> str:
        """Render a subtle 2-line Gemini-Studio-style idle aurora/sparkle wave above the prompt box."""
        w = max(24, int(width if width is not None else resolve_term_columns(self.env)))
        phase = (frame % IDLE_WAVE_FRAMES) / float(IDLE_WAVE_FRAMES) * 2.0 * math.pi
        sparkle_glyphs = (" ", "·", "∙", "•", "✦")
        top_chars: List[str] = []
        bar_chars: List[str] = []
        for x in range(w):
            t = x / max(1, w - 1)
            wave = 0.5 + 0.5 * math.sin(t * 2.6 * math.pi - phase)
            shimmer = 0.5 + 0.5 * math.cos(t * 5.2 * math.pi + phase * 1.5)
            intensity = 0.35 + 0.65 * (0.65 * wave + 0.35 * shimmer)
            if wave > 0.86 and ((x + frame) % 5 == 0):
                ch = sparkle_glyphs[4]
            elif wave > 0.72 and ((x + frame) % 3 == 0):
                ch = sparkle_glyphs[3]
            elif wave > 0.52 and ((x + frame) % 2 == 0):
                ch = sparkle_glyphs[2]
            elif wave > 0.34 and ((x + frame) % 4 == 0):
                ch = sparkle_glyphs[1]
            else:
                ch = sparkle_glyphs[0]
            bch = "▔" if wave > 0.55 else "─"
            if self.use_color and not self.no_color:
                rgb = _aurora_color(t - frame / float(IDLE_WAVE_FRAMES), brightness=intensity)
                top_chars.append(f"{_rgb_fg(*rgb)}{ch}{_RESET}" if ch != " " else " ")
                bar_chars.append(f"{_rgb_fg(*rgb)}{bch}{_RESET}")
            else:
                top_chars.append(ch)
                bar_chars.append(bch)
        return "".join(top_chars) + "\n" + "".join(bar_chars)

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
