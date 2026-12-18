"""
Pure-Python Interactive Slash-Command Dropdown Picker & Agent Mode Cycler (v1.3.0)

Uses stdlib `termios` + `tty` on POSIX/Termux for real-time keystroke filtering,
arrow-key scrolling, Tab completion, Esc cancel, and Shift+Tab agent-mode cycling,
with automatic graceful line-input fallback on Windows or non-TTY streams.
"""

from __future__ import annotations

import os
import sys
from typing import Any, Callable, List, Optional, Tuple

AGENT_MODES = ("Auto", "Plan", "Ask", "Skynet")

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_BLUE = "\033[94m"
_CYAN = "\033[96m"
_MAGENTA = "\033[95m"
_SLATE = "\033[90m"


def cycle_agent_mode(current: str) -> str:
    """Cycle Auto -> Plan -> Ask -> Skynet -> Auto."""
    cur = current.strip().capitalize()
    if cur not in AGENT_MODES:
        return AGENT_MODES[0]
    idx = AGENT_MODES.index(cur)
    return AGENT_MODES[(idx + 1) % len(AGENT_MODES)]


class SlashPicker:
    """Scrollable, filterable slash-command dropdown matching Antigravity CLI."""

    def __init__(
        self,
        commands: List[Tuple[str, str]],
        window_size: int = 5,
    ) -> None:
        self.all_commands: List[Tuple[str, str]] = list(commands)
        self.window_size = max(3, min(int(window_size), 10))
        self.query = ""
        self.filtered: List[Tuple[str, str]] = list(self.all_commands)
        self.selected = 0
        self.offset = 0

    def filter(self, query: str) -> List[Tuple[str, str]]:
        """Filter commands by prefix/substring matching query (with or without leading /)."""
        q = query.strip().lower()
        if q.startswith("/"):
            q = q[1:]
        self.query = q
        if not q:
            self.filtered = list(self.all_commands)
        else:
            prefix = [(c, d) for c, d in self.all_commands if c.split()[0].lstrip("/").lower().startswith(q)]
            substr = [
                (c, d)
                for c, d in self.all_commands
                if (c, d) not in prefix and (q in c.lower() or q in d.lower())
            ]
            self.filtered = prefix + substr
        self.selected = 0
        self.offset = 0
        return self.filtered

    def move(self, delta: int) -> int:
        if not self.filtered:
            self.selected = 0
            self.offset = 0
            return 0
        self.selected = max(0, min(self.selected + int(delta), len(self.filtered) - 1))
        if self.selected < self.offset:
            self.offset = self.selected
        elif self.selected >= self.offset + self.window_size:
            self.offset = self.selected - self.window_size + 1
        return self.selected

    def selected_command(self) -> Optional[str]:
        if not self.filtered:
            return None
        return self.filtered[self.selected][0]

    def autocomplete(self) -> str:
        cmd = self.selected_command()
        if not cmd:
            return "/" + self.query
        return cmd.split()[0]

    def _c(self, code: str, text: str, use_color: bool) -> str:
        return f"{code}{text}{_RESET}" if use_color else text

    def render_dropdown(
        self,
        model: str = "local-rule-router",
        effort: str = "medium",
        columns: int = 52,
        use_color: bool = True,
        no_color: bool = False,
    ) -> str:
        """Render the scrollable dropdown + navigation hint bar directly below the composer."""
        color = bool(use_color and not no_color)
        total = len(self.filtered)
        above = self.offset
        visible = self.filtered[self.offset : self.offset + self.window_size]
        below = max(0, total - (self.offset + len(visible)))

        lines: List[str] = []
        if above > 0:
            lines.append(self._c(_SLATE, f"  ↑ {above} more", color))

        if not visible:
            lines.append(self._c(_SLATE, f"  (no commands matching '/{self.query}')", color))
        else:
            for idx, (cmd, _desc) in enumerate(visible):
                abs_idx = self.offset + idx
                is_sel = abs_idx == self.selected
                if is_sel:
                    marker = self._c(f"{_BOLD}{_BLUE}", ">", color)
                    label = self._c(f"{_BOLD}{_BLUE}", cmd, color)
                    lines.append(f"{marker} {label}")
                else:
                    lines.append(f"  {cmd}")

        if below > 0:
            lines.append(self._c(_SLATE, f"  ↓ {below} more", color))

        # Navigation hint line + right-aligned model · effort footer
        hint_plain = " ↑/↓ Navigate · enter Select · tab Complete"
        if len(hint_plain) > columns:
            hint_plain = " ↑/↓ Move · enter Pick · tab Fill"
        lines.append(self._c(_SLATE, hint_plain, color))

        left = "esc to cancel"
        right = f"{model} · {effort}"
        gap = max(1, columns - len(left) - len(right))
        if len(left) + 1 + len(right) <= columns:
            footer = self._c(_SLATE, left, color) + (" " * gap) + self._c(_SLATE, right, color)
        else:
            footer = self._c(_SLATE, f"{left}  {right}"[:columns], color)
        lines.append(footer)
        return "\n".join(lines)

    def pick_interactive(
        self,
        stdin: Any = None,
        stdout: Any = None,
        model: str = "local-rule-router",
        effort: str = "medium",
        columns: int = 52,
        use_color: bool = True,
        no_color: bool = False,
        on_mode_cycle: Optional[Callable[[], str]] = None,
    ) -> Optional[str]:
        """Interactive raw-mode POSIX picker; graceful fallback when non-TTY or Windows."""
        in_stream = stdin or sys.stdin
        out_stream = stdout or sys.stdout
        if not (hasattr(in_stream, "isatty") and in_stream.isatty()):
            return None
        try:
            import termios
            import tty
        except ImportError:
            return None

        fd = in_stream.fileno()
        old = termios.tcgetattr(fd)
        self.filter("")
        rendered_lines = 0

        def _redraw() -> None:
            nonlocal rendered_lines
            if rendered_lines > 0:
                out_stream.write(f"\033[{rendered_lines}A\033[J")
            block = self.render_dropdown(
                model=model,
                effort=effort,
                columns=columns,
                use_color=use_color,
                no_color=no_color,
            )
            rule = "─" * max(16, columns)
            header = f"{self._c(_MAGENTA, rule, use_color and not no_color)}\n> /{self.query}\n{self._c(_MAGENTA, rule, use_color and not no_color)}\n"
            full = header + block + "\n"
            out_stream.write(full)
            out_stream.flush()
            rendered_lines = full.count("\n")

        try:
            tty.setraw(fd)
            _redraw()
            while True:
                ch = os.read(fd, 1).decode("utf-8", errors="ignore")
                if not ch or ch == "\x03":  # Ctrl+C
                    return None
                if ch in ("\r", "\n"):
                    return self.autocomplete()
                if ch == "\t":
                    self.filter(self.autocomplete())
                    _redraw()
                    continue
                if ch in ("\x7f", "\x08"):
                    self.filter(self.query[:-1])
                    _redraw()
                    continue
                if ch == "\x1b":
                    seq = os.read(fd, 2).decode("utf-8", errors="ignore")
                    if seq == "[A":
                        self.move(-1)
                        _redraw()
                        continue
                    if seq == "[B":
                        self.move(1)
                        _redraw()
                        continue
                    if seq == "[Z":  # Shift+Tab
                        if on_mode_cycle is not None:
                            on_mode_cycle()
                        _redraw()
                        continue
                    # Plain Esc cancels
                    return None
                if ch.isprintable():
                    self.filter(self.query + ch)
                    _redraw()
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
