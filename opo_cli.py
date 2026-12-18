"""
OPO Interactive CLI Terminal & REPL Shell (`opo`) v0.1

Cross-platform, zero-bloat pure Python stdlib-first interactive terminal for
Windows, Linux, macOS, and Termux (Android ARM64):
- Interactive prompt + live status bar with terminal-width adaptation
- Cross-platform platform detection & optional ANSI styling (safe fallback)
- Command dispatch & discovery (`help`, `status`, `failover`, `benchmarks`, `qkd`, `bft`, `kvcache`, `history`, `exit`/`quit`)
- Structured output formatting (`--json` or clean text panels)
- Clean history tracking & non-interactive one-shot execution
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shlex
import shutil
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, TextIO, Tuple

from redcomm_xgplus_failover import run_benchmark_simulation

VERSION = "0.1.0"


def detect_platform() -> str:
    """Detect runtime environment: termux, windows, macos, or linux."""
    if os.environ.get("TERMUX_VERSION") or "com.termux" in os.environ.get("PREFIX", ""):
        return "termux"
    sys_name = platform.system().lower()
    if sys_name == "windows" or os.name == "nt":
        return "windows"
    if sys_name == "darwin":
        return "macos"
    return "linux"


def get_terminal_width(default: int = 80) -> int:
    """Safely query terminal width across Windows, Linux, macOS, and Termux."""
    try:
        cols = shutil.get_terminal_size(fallback=(default, 24)).columns
        return max(40, min(cols, 160))
    except Exception:
        return default


def enable_ansi_if_supported(stream: TextIO) -> bool:
    """Return True if ANSI escape codes should be emitted on this stream."""
    if os.environ.get("NO_COLOR"):
        return False
    is_tty = hasattr(stream, "isatty") and stream.isatty()
    if not is_tty:
        return False
    if os.name == "nt":
        # Enable VT100 processing on modern Windows terminals silently if possible
        try:
            import ctypes  # stdlib only

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
                return True
        except Exception:
            return False
    return True


def default_state_dir() -> Path:
    """Return cross-platform user state directory for CLI history/logs."""
    plat = detect_platform()
    if plat == "windows":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        return base / "OPO"
    if plat == "termux":
        return Path(os.environ.get("HOME", Path.home())) / ".opo"
    xdg = os.environ.get("XDG_STATE_HOME")
    return (Path(xdg) if xdg else Path.home() / ".local" / "state") / "opo"


class OpoCliShell:
    """Interactive OPO CLI terminal & command dispatcher."""

    def __init__(self, json_output: bool = False):
        self.json_output = json_output
        self.platform_name = detect_platform()
        self.history: List[str] = []
        self.running: bool = False
        self.last_failover_result: Optional[Dict[str, object]] = None
        self.module_registry: Dict[str, Dict[str, str]] = {
            "failover": {
                "stage": "v0.1 WORKING_DAEMON",
                "desc": "RedComm XG+ SCION + NTN + MPQUIC multipath failover simulator",
            },
            "benchmarks": {
                "stage": "v0.1 LIVE_RUNNER",
                "desc": "End-to-end deterministic failover & delivery benchmark suite",
            },
            "qkd": {
                "stage": "v0.2 QUEUED",
                "desc": "Hybrid ML-KEM-1024 + QKD key-exchange & session rotation library",
            },
            "bft": {
                "stage": "v0.3 QUEUED",
                "desc": "BFT quorum (T1420) state machine & fault-injection harness",
            },
            "kvcache": {
                "stage": "v0.4 QUEUED",
                "desc": "Optical KV-Cache routing/switching fabric controller & telemetry API",
            },
        }
        self._commands: Dict[str, Tuple[Callable[[List[str]], Dict[str, object]], str]] = {
            "help": (self._cmd_help, "List available commands and subsystem status"),
            "status": (self._cmd_status, "Show OPO v4.0 stack status bar, platform, and module stages"),
            "failover": (self._cmd_failover, "Run RedComm XG+ SCION+NTN+MPQUIC failover simulation"),
            "benchmarks": (self._cmd_benchmarks, "Run automated benchmark summary across active modules"),
            "qkd": (self._cmd_qkd, "Inspect Hybrid ML-KEM-1024 + QKD subsystem interface (v0.2 target)"),
            "bft": (self._cmd_bft, "Inspect BFT quorum (T1420) subsystem interface (v0.3 target)"),
            "kvcache": (self._cmd_kvcache, "Inspect Optical KV-Cache controller interface (v0.4 target)"),
            "history": (self._cmd_history, "Show command history for this CLI session"),
            "exit": (self._cmd_exit, "Exit the OPO interactive terminal cleanly"),
            "quit": (self._cmd_exit, "Alias for exit"),
        }

    def status_bar(self) -> str:
        last_state = (
            str(self.last_failover_result.get("state", "IDLE"))
            if self.last_failover_result
            else "READY"
        )
        bar = f"[OPO v{VERSION} | {self.platform_name} | Link:{last_state} | Cmds:{len(self.history)}]"
        width = get_terminal_width()
        return bar if len(bar) <= width - 6 else f"[OPO v{VERSION} | {last_state}]"

    def prompt_str(self) -> str:
        return f"{self.status_bar()} opo> "

    def dispatch(self, raw_line: str) -> Tuple[int, str]:
        """Parse and execute a single command line; returns (exit_code, formatted_output)."""
        line = raw_line.strip()
        if not line:
            return 0, ""

        try:
            tokens = shlex.split(line)
        except ValueError as exc:
            payload = {"ok": False, "error": f"parse_error: {exc}"}
            return 2, self._format(payload)

        cmd = tokens[0].lower()
        args = tokens[1:]
        self.history.append(line)

        if cmd not in self._commands:
            payload = {
                "ok": False,
                "error": f"unknown_command: '{cmd}'",
                "hint": "Type 'help' to discover available commands.",
            }
            return 127, self._format(payload)

        handler, _ = self._commands[cmd]
        payload = handler(args)
        code = 0 if payload.get("ok", True) else 1
        return code, self._format(payload)

    def run_repl(self, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
        """Run interactive REPL loop until exit/quit or EOF."""
        self.running = True
        use_ansi = enable_ansi_if_supported(stdout)
        width = get_terminal_width()
        rule = "=" * min(width, 66)
        if not self.json_output:
            header = f"OPO v4.0 & RedComm XG+ Interactive CLI Terminal (v{VERSION} / {self.platform_name})"
            if use_ansi:
                stdout.write(f"\033[1;36m{rule}\n{header}\n{rule}\033[0m\n")
            else:
                stdout.write(f"{rule}\n{header}\n{rule}\n")
            stdout.write("Type 'help' for commands, 'failover' to run live sim, or 'exit' to quit.\n")
            stdout.flush()

        last_code = 0
        while self.running:
            if not self.json_output:
                stdout.write(self.prompt_str())
                stdout.flush()
            line = stdin.readline()
            if not line:
                self.running = False
                break
            code, output = self.dispatch(line)
            last_code = code
            if output:
                stdout.write(output + "\n")
                stdout.flush()
        return last_code

    def _format(self, payload: Dict[str, object]) -> str:
        if self.json_output:
            return json.dumps(payload, indent=2)
        lines: List[str] = []
        title = payload.get("title")
        if title:
            lines.append(f"[{title}]")
        for key, val in payload.items():
            if key in ("ok", "title"):
                continue
            if isinstance(val, dict):
                lines.append(f"  {key}:")
                for sub_k, sub_v in val.items():
                    lines.append(f"    - {sub_k}: {sub_v}")
            elif isinstance(val, list):
                lines.append(f"  {key}:")
                for item in val:
                    lines.append(f"    - {item}")
            else:
                lines.append(f"  {key}: {val}")
        return "\n".join(lines)

    def _cmd_help(self, _args: List[str]) -> Dict[str, object]:
        return {
            "ok": True,
            "title": "OPO CLI Commands",
            "commands": {name: desc for name, (_, desc) in self._commands.items()},
        }

    def _cmd_status(self, _args: List[str]) -> Dict[str, object]:
        return {
            "ok": True,
            "title": "OPO v4.0 Software Stack Status",
            "version": VERSION,
            "platform": self.platform_name,
            "state_dir": str(default_state_dir()),
            "terminal_width": get_terminal_width(),
            "status_bar": self.status_bar(),
            "modules": {k: v["stage"] for k, v in self.module_registry.items()},
        }

    def _cmd_failover(self, _args: List[str]) -> Dict[str, object]:
        res = run_benchmark_simulation()
        self.last_failover_result = res
        return {
            "ok": True,
            "title": "RedComm XG+ SCION+NTN+MPQUIC Failover Run",
            "state": res["state"],
            "primary_path": res["primary_path"],
            "backup_path": res["backup_path"],
            "delivery_ratio": res["delivery_ratio"],
            "failover_count": res["failover_count"],
            "switchover_p50_ms": res["switchover_p50_ms"],
            "switchover_p99_ms": res["switchover_p99_ms"],
        }

    def _cmd_benchmarks(self, _args: List[str]) -> Dict[str, object]:
        res = run_benchmark_simulation()
        self.last_failover_result = res
        budget_pass = float(res["switchover_p99_ms"]) < 50.0 and float(res["delivery_ratio"]) >= 0.999
        return {
            "ok": budget_pass,
            "title": "OPO v0.1 Benchmark Report",
            "failover_p99_ms": res["switchover_p99_ms"],
            "failover_budget_ms": 50.0,
            "delivery_ratio": res["delivery_ratio"],
            "packets_sent": res["packets_sent"],
            "packets_dropped": res["packets_dropped"],
            "budget_status": "PASS" if budget_pass else "FAIL",
        }

    def _cmd_qkd(self, _args: List[str]) -> Dict[str, object]:
        return {
            "ok": True,
            "title": "Hybrid ML-KEM-1024 + QKD Module",
            "stage": self.module_registry["qkd"]["stage"],
            "spec": "FIPS 203 ML-KEM-1024 + OPO-QKD-12 HKDF-SHA3-256 session combiner",
            "next_action": "Scheduled for v0.2 implementation with live rotation & KAT tests",
        }

    def _cmd_bft(self, _args: List[str]) -> Dict[str, object]:
        return {
            "ok": True,
            "title": "BFT Quorum (T1420) State Machine",
            "stage": self.module_registry["bft"]["stage"],
            "spec": "3f+1 Byzantine quorum with deterministic fault-injection harness",
            "next_action": "Scheduled for v0.3 implementation",
        }

    def _cmd_kvcache(self, _args: List[str]) -> Dict[str, object]:
        return {
            "ok": True,
            "title": "Optical KV-Cache Fabric Controller",
            "stage": self.module_registry["kvcache"]["stage"],
            "spec": "Optical wavelength/path routing table & telemetry API",
            "next_action": "Scheduled for v0.4 implementation",
        }

    def _cmd_history(self, _args: List[str]) -> Dict[str, object]:
        return {
            "ok": True,
            "title": "Session Command History",
            "entries": list(self.history),
        }

    def _cmd_exit(self, _args: List[str]) -> Dict[str, object]:
        self.running = False
        return {
            "ok": True,
            "title": "OPO CLI Session Closed",
            "commands_executed": len(self.history),
        }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="opo", description="OPO v4.0 & RedComm XG+ Interactive CLI Terminal")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")
    parser.add_argument("command", nargs="*", help="Optional one-shot command (omit for interactive REPL)")
    args = parser.parse_args(argv)

    shell = OpoCliShell(json_output=args.json)
    if args.command:
        code, output = shell.dispatch(" ".join(args.command))
        if output:
            print(output)
        return code
    return shell.run_repl()


if __name__ == "__main__":
    raise SystemExit(main())
