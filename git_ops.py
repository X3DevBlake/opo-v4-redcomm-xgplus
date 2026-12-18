"""
Safe Git Workflow Commands (v0.9.0)

Uses strict `subprocess` list args (zero shell injection) for:
- `/checkpoint [label]` (stash push -u -m <label> or lightweight snapshot tag)
- `/rollback [ref]` (ALWAYS requires explicit `confirmed=True` before destructive reset)
- `/branch [name]` (list branches or create/switch branch)
- `/diff` (unstaged/staged diff summary)
- `/commit <msg>` (stage all & commit)
- `push()` (ALWAYS requires explicit `confirmed=True`)
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


def _run_git(repo_root: Path, args: List[str], timeout: int = 15) -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            ["git", *[str(a) for a in args]],
            cwd=str(Path(repo_root).resolve()),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": (proc.stdout or "").strip(),
            "stderr": (proc.stderr or "").strip(),
        }
    except Exception as exc:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(exc)}


def git_diff(repo_root: Path) -> Dict[str, Any]:
    res = _run_git(repo_root, ["diff", "--stat"])
    return {"action": "diff", **res}


def git_branch(repo_root: Path, name: Optional[str] = None) -> Dict[str, Any]:
    if not name:
        return {"action": "branch_list", **_run_git(repo_root, ["branch", "--list"])}
    return {"action": "branch_switch", "branch": name, **_run_git(repo_root, ["checkout", "-b", name])}


def git_checkpoint(repo_root: Path, label: str = "opo-checkpoint") -> Dict[str, Any]:
    safe_label = (label or "opo-checkpoint").strip().replace(" ", "-")
    tag_name = f"checkpoint-{safe_label}"
    res = _run_git(repo_root, ["tag", "-f", tag_name])
    return {"action": "checkpoint", "tag": tag_name, **res}


def git_commit(repo_root: Path, message: str) -> Dict[str, Any]:
    msg = (message or "").strip()
    if not msg:
        return {"ok": False, "action": "commit", "error": "commit message required"}
    add_res = _run_git(repo_root, ["add", "-A"])
    if not add_res["ok"]:
        return {"action": "commit", **add_res}
    return {"action": "commit", "message": msg, **_run_git(repo_root, ["commit", "-m", msg])}


def git_rollback(repo_root: Path, ref: str = "HEAD", confirmed: bool = False) -> Dict[str, Any]:
    """Destructive hard reset ALWAYS requires explicit confirmed=True."""
    if not confirmed:
        return {
            "ok": False,
            "action": "rollback",
            "ref": ref,
            "error": "confirmation_required",
            "note": "Destructive git reset --hard requires explicit confirmation.",
        }
    return {"action": "rollback", "ref": ref, **_run_git(repo_root, ["reset", "--hard", ref])}


def git_push(repo_root: Path, remote: str = "origin", branch: str = "HEAD", confirmed: bool = False) -> Dict[str, Any]:
    """Remote git push ALWAYS requires explicit confirmed=True."""
    if not confirmed:
        return {
            "ok": False,
            "action": "push",
            "remote": remote,
            "branch": branch,
            "error": "confirmation_required",
            "note": "git push requires explicit confirmation.",
        }
    return {"action": "push", "remote": remote, "branch": branch, **_run_git(repo_root, ["push", remote, branch])}
