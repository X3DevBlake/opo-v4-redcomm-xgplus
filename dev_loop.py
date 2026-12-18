"""
Autonomous Edit-Test-Debug Loop (`/fix` & `/build`) (v0.9.0)

Features:
- Snapshots target files in memory before editing
- Runs `unittest` / configured build commands via safe list args (zero shell injection)
- Parses Python tracebacks cleanly
- Feeds failure context to a fix callback (routed model or offline dry-run callback)
- Automatically rolls back target files if max_iters is exhausted without passing
- Hard-capped retry count (`max_iters`).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


_TRACEBACK_RE = re.compile(r'File "([^"]+)", line (\d+), in ([^\n]+)')


def parse_python_traceback(output: str) -> Dict[str, Any]:
    """Extract structured summary frames and error line from Python test/build output."""
    frames = [
        {"file": m.group(1), "line": int(m.group(2)), "func": m.group(3).strip()}
        for m in _TRACEBACK_RE.finditer(output or "")
    ]
    lines = [ln.strip() for ln in (output or "").splitlines() if ln.strip()]
    summary = lines[-1] if lines else ""
    return {
        "has_traceback": "Traceback (most recent call last):" in (output or "") or bool(frames),
        "frames": frames[-6:],
        "summary": summary,
    }


def snapshot_files(paths: List[Path]) -> Dict[Path, bytes]:
    snaps: Dict[Path, bytes] = {}
    for p in paths:
        rp = Path(p)
        if rp.is_file():
            snaps[rp] = rp.read_bytes()
    return snaps


def restore_snapshots(snaps: Dict[Path, bytes]) -> List[str]:
    restored: List[str] = []
    for p, data in snaps.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        restored.append(str(p))
    return restored


def run_dev_loop(
    workspace_root: Path,
    target_files: List[Path],
    test_command: List[str],
    fix_fn: Optional[Callable[[int, str, Dict[str, Any]], bool]] = None,
    max_iters: int = 3,
    rollback_on_fail: bool = True,
    timeout: int = 30,
) -> Dict[str, Any]:
    """
    Execute bounded edit-test-debug loop with pre-edit snapshotting and auto-rollback.
    `fix_fn(iteration, output_text, parsed_tb) -> bool` returns True if it applied a patch.
    """
    ws = Path(workspace_root).resolve()
    snaps = snapshot_files(target_files)
    history: List[Dict[str, Any]] = []
    cap = max(1, min(int(max_iters), 10))
    passed = False

    for i in range(1, cap + 1):
        try:
            proc = subprocess.run(
                [str(c) for c in test_command],
                cwd=str(ws),
                capture_output=True,
                text=True,
                timeout=max(1, int(timeout)),
                check=False,
            )
            combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            combined = "command timed out"
            rc = -1

        tb = parse_python_traceback(combined)
        step = {
            "iteration": i,
            "returncode": rc,
            "passed": rc == 0,
            "traceback": tb,
        }
        history.append(step)

        if rc == 0:
            passed = True
            break

        if i < cap and fix_fn is not None:
            patched = bool(fix_fn(i, combined, tb))
            step["patch_applied"] = patched
            if not patched:
                break
        else:
            break

    rolled_back: List[str] = []
    if not passed and rollback_on_fail and snaps:
        rolled_back = restore_snapshots(snaps)

    return {
        "ok": passed,
        "passed": passed,
        "iterations": len(history),
        "max_iters": cap,
        "rolled_back": rolled_back,
        "history": history,
    }
