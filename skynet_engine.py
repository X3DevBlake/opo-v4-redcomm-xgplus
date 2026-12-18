"""
Skynet Full Device Control, Skydive-Parity & Persistent Autonomous Engine (v0.7.0)

Modular, pure-Python stdlib-first automation engine for Android/Termux, Linux, macOS, and Windows:
- Cross-platform OS command builders (honest capability detection when tools are absent):
  * Android/Termux: am start, termux-open, termux-open-url, termux-speech-to-text, adb shell input tap/swipe/text/keyevent
  * Linux: xdg-open, xdotool (click/type/key/window focus)
  * macOS: open -a, osascript (System Events)
  * Windows: cmd /c start, PowerShell UI automation hook
- Structured action schemas: click, type, scroll, swipe, hotkey, screenshot, open_app, open_url, termux_intent, annotate
- OpenAI Skydive-parity subsystems (pure-Python adapters + offline dry-run simulation; live OS/vision APIs require platform bridges):
  1. `ScreenStream`: Continuous timestamped frame-ring buffer (configurable FPS, zero-retention in-memory default)
  2. Mid-session Voice + Text mode switching (`set_input_mode`, `enqueue_early_action`, `drain_action_queue`)
  3. On-screen Overlay / Teach Mode (`annotate`: circle, pointer, highlight, note, clear with custom colors)
  4. Speed Presets (`deliberate`, `balanced`, `fast`) & immediate user-input priority yield (`yield_to_user`)
  5. 2-Tier Safety Monitor (Tier-1 fast policy probe + Tier-2 high-impact review hook) & instant kill switch (`stop()` / `register_escape_press()` double-Esc within 1.0s)
- Safe dry-run default + strict `/permissions trust` AND explicit confirmation gates for live execution
- Persistent Autonomous Loop (Observe -> Decide -> Act -> Learn into `.skynet_memory.json`)
  with configurable max_steps, loop detection, action audit log, and instant kill switch.
"""

from __future__ import annotations

import collections
import datetime as dt
import json
import os
import platform
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple


SPEED_PRESETS: Dict[str, Dict[str, float]] = {
    "deliberate": {"delay_ms": 450.0, "move_duration_ms": 380.0},
    "balanced": {"delay_ms": 180.0, "move_duration_ms": 180.0},
    "fast": {"delay_ms": 40.0, "move_duration_ms": 60.0},
}

OVERLAY_KINDS = ("circle", "pointer", "highlight", "note", "clear")
INPUT_MODES = ("text", "voice")

TIER1_BLOCKED_PATTERNS: Tuple[str, ...] = (
    "rm -rf /",
    "mkfs.",
    "dd if=",
    ":(){ :|:& };:",
    "format c:",
    "del /f /s /q c:\\",
)

TIER2_HIGH_IMPACT_KEYWORDS: Tuple[str, ...] = (
    "send",
    "delete",
    "remove",
    "purchase",
    "checkout",
    "pay",
    "transfer",
    "terminal exec",
    "exec",
    "sudo",
    "uninstall",
)


SKYNET_ACTION_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "click": {"required": ["x", "y"], "types": {"x": (int, float), "y": (int, float), "button": str}},
    "type": {"required": ["text"], "types": {"text": str}},
    "scroll": {"required": ["dx", "dy"], "types": {"dx": (int, float), "dy": (int, float)}},
    "swipe": {"required": ["x1", "y1", "x2", "y2"], "types": {"x1": (int, float), "y1": (int, float), "x2": (int, float), "y2": (int, float)}},
    "hotkey": {"required": ["keys"], "types": {"keys": list}},
    "screenshot": {"required": [], "types": {"label": str}},
    "open_app": {"required": ["app"], "types": {"app": str}},
    "open_url": {"required": ["url"], "types": {"url": str}},
    "termux_intent": {"required": ["action"], "types": {"action": str, "uri": str}},
    "annotate": {
        "required": ["kind"],
        "types": {
            "kind": str,
            "x": (int, float),
            "y": (int, float),
            "w": (int, float),
            "h": (int, float),
            "radius": (int, float),
            "color": str,
            "text": str,
        },
    },
}


def validate_skynet_action(action_type: str, params: Dict[str, Any]) -> Tuple[bool, List[str]]:
    kind = action_type.strip().lower()
    if kind not in SKYNET_ACTION_SCHEMAS:
        return False, [f"unsupported action '{action_type}'. Choose from: {', '.join(SKYNET_ACTION_SCHEMAS)}"]
    if not isinstance(params, dict):
        return False, ["params must be a dict"]
    schema = SKYNET_ACTION_SCHEMAS[kind]
    errs: List[str] = []
    for req in schema["required"]:
        if req not in params:
            errs.append(f"missing required param '{req}'")
    for k, expected in schema["types"].items():
        if k in params and not isinstance(params[k], expected):
            errs.append(f"param '{k}' has invalid type {type(params[k]).__name__}")
    if kind == "annotate" and "kind" in params and isinstance(params["kind"], str):
        ov_kind = params["kind"].strip().lower()
        if ov_kind not in OVERLAY_KINDS:
            errs.append(f"unsupported overlay kind '{params['kind']}'. Choose from: {', '.join(OVERLAY_KINDS)}")
    return len(errs) == 0, errs


def evaluate_safety_monitor(
    action_type: str,
    params: Dict[str, Any],
    tier2_reviewer: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    2-Tier Safety Monitor (Skydive parity):
    - Tier 1: Fast deterministic policy probe blocking obvious destructive actions instantly.
    - Tier 2: Reasoning/risk review hook for high-impact actions (send, delete, purchase, exec),
      pausing for explicit user review before executing.
    """
    act = action_type.strip().lower()
    serialized = f"{act} {json.dumps(params, sort_keys=True)}".lower()

    for pat in TIER1_BLOCKED_PATTERNS:
        if pat in serialized:
            return {
                "allowed": False,
                "tier": 1,
                "decision": "blocked",
                "reason": f"Tier-1 policy probe blocked destructive pattern '{pat}'",
            }

    needs_tier2 = any(kw in serialized for kw in TIER2_HIGH_IMPACT_KEYWORDS)
    if needs_tier2:
        if tier2_reviewer is not None:
            review = tier2_reviewer(act, params)
            if not review.get("approved", False):
                return {
                    "allowed": False,
                    "tier": 2,
                    "decision": "pause_for_review",
                    "reason": review.get("reason", "Tier-2 review paused high-impact action"),
                }
            return {
                "allowed": True,
                "tier": 2,
                "decision": "approved_by_reviewer",
                "reason": review.get("reason", "approved"),
            }
        return {
            "allowed": False,
            "tier": 2,
            "decision": "pause_for_review",
            "reason": f"Tier-2 safety monitor paused high-impact action '{act}' for explicit user review",
        }

    return {"allowed": True, "tier": 0, "decision": "allow", "reason": "passed Tier-1 and Tier-2 checks"}


class ScreenStream:
    """
    Continuous timestamped frame-ring buffer (Skydive parity).
    Uses zero-retention in-memory storage by default so frames are never persisted to disk
    unless explicitly opted in (`persist_frames=True`).
    """

    def __init__(
        self,
        max_frames: int = 16,
        fps: float = 2.0,
        zero_retention: bool = True,
        persist_dir: Optional[Path] = None,
    ):
        self.max_frames = max(1, int(max_frames))
        self.fps = max(0.1, min(float(fps), 30.0))
        self.zero_retention = bool(zero_retention)
        self.persist_dir = Path(persist_dir) if persist_dir else None
        self._buffer: Deque[Dict[str, Any]] = collections.deque(maxlen=self.max_frames)
        self._seq = 0
        self.active = False

    def start(self) -> Dict[str, Any]:
        self.active = True
        return {"ok": True, "active": True, "fps": self.fps, "zero_retention": self.zero_retention}

    def stop(self) -> Dict[str, Any]:
        self.active = False
        if self.zero_retention:
            self._buffer.clear()
        return {"ok": True, "active": False, "frames_retained": len(self._buffer)}

    def push_frame(self, label: str = "frame", width: int = 1280, height: int = 720, payload_bytes: int = 0) -> Dict[str, Any]:
        self._seq += 1
        frame = {
            "seq": self._seq,
            "timestamp": time.time(),
            "label": label,
            "width": width,
            "height": height,
            "payload_bytes": payload_bytes,
            "persisted": False,
        }
        if not self.zero_retention and self.persist_dir is not None:
            self.persist_dir.mkdir(parents=True, exist_ok=True)
            meta_file = self.persist_dir / f"frame_{self._seq}.json"
            meta_file.write_text(json.dumps(frame, indent=2) + "\n", encoding="utf-8")
            frame["persisted"] = True
        self._buffer.append(frame)
        return frame

    def latest(self) -> Optional[Dict[str, Any]]:
        return self._buffer[-1] if self._buffer else None

    def snapshot(self) -> List[Dict[str, Any]]:
        return list(self._buffer)

    def clear(self) -> None:
        self._buffer.clear()

    def status(self) -> Dict[str, Any]:
        return {
            "active": self.active,
            "fps": self.fps,
            "max_frames": self.max_frames,
            "buffered_frames": len(self._buffer),
            "zero_retention": self.zero_retention,
            "total_captured": self._seq,
        }


def build_platform_command(target_os: str, action_type: str, params: Dict[str, Any]) -> List[str]:
    """Build the native OS automation command list for Android/Termux, Linux, macOS, or Windows."""
    os_key = target_os.strip().lower()
    act = action_type.strip().lower()

    if act == "annotate":
        return ["skynet-overlay", str(params.get("kind", "highlight")), str(params.get("color", "#00e5ff"))]

    if os_key in ("android", "termux"):
        if act == "open_url":
            return ["termux-open-url", str(params.get("url", ""))]
        if act == "open_app":
            return ["am", "start", "-n", str(params.get("app", ""))]
        if act == "termux_intent":
            cmd = ["am", "start", "-a", str(params.get("action", "android.intent.action.VIEW"))]
            if params.get("uri"):
                cmd += ["-d", str(params["uri"])]
            return cmd
        if act == "click":
            return ["adb", "shell", "input", "tap", str(int(params["x"])), str(int(params["y"]))]
        if act == "swipe":
            return ["adb", "shell", "input", "swipe", str(int(params["x1"])), str(int(params["y1"])), str(int(params["x2"])), str(int(params["y2"]))]
        if act == "type":
            return ["adb", "shell", "input", "text", str(params.get("text", "")).replace(" ", "%s")]
        if act == "hotkey":
            return ["adb", "shell", "input", "keyevent", str((params.get("keys") or ["KEYCODE_HOME"])[0])]
        return ["termux-open", str(params.get("label", "screen"))]

    if os_key == "linux":
        if act == "open_url":
            return ["xdg-open", str(params.get("url", ""))]
        if act == "open_app":
            return [str(params.get("app", ""))]
        if act == "click":
            return ["xdotool", "mousemove", str(int(params["x"])), str(int(params["y"])), "click", "1"]
        if act == "type":
            return ["xdotool", "type", str(params.get("text", ""))]
        if act == "hotkey":
            return ["xdotool", "key", "+".join(str(k) for k in (params.get("keys") or []))]
        return ["scrot", f"{params.get('label', 'screen')}.png"]

    if os_key == "macos":
        if act == "open_url":
            return ["open", str(params.get("url", ""))]
        if act == "open_app":
            return ["open", "-a", str(params.get("app", ""))]
        if act == "type":
            txt = str(params.get("text", "")).replace('"', '\\"')
            return ["osascript", "-e", f'tell application "System Events" to keystroke "{txt}"']
        return ["screencapture", "-x", f"{params.get('label', 'screen')}.png"]

    # Windows
    if act in ("open_url", "open_app"):
        val = str(params.get("url") or params.get("app") or "")
        return ["cmd", "/c", "start", "", val]
    return ["powershell", "-NoProfile", "-Command", f"Write-Output 'skynet:{act}'"]


def detect_platform_capabilities() -> Dict[str, Any]:
    sys_name = platform.system().lower()
    is_termux = bool(os.environ.get("TERMUX_VERSION") or "com.termux" in os.environ.get("PREFIX", ""))
    detected = "termux" if is_termux else ("windows" if sys_name == "windows" else ("macos" if sys_name == "darwin" else "linux"))
    tools = {
        name: bool(shutil.which(name))
        for name in (
            "termux-open-url",
            "termux-speech-to-text",
            "am",
            "adb",
            "xdg-open",
            "xdotool",
            "open",
            "osascript",
            "powershell",
        )
    }
    return {"platform": detected, "available_tools": tools}


class SkynetEngine:
    """Safe, dry-run-default device control, Skydive-parity & persistent autonomous engine."""

    def __init__(
        self,
        log_path: Optional[Path] = None,
        memory_path: Optional[Path] = None,
        is_trusted: Callable[[], bool] = lambda: False,
        dry_run_default: bool = True,
        speed_profile: str = "balanced",
        zero_retention: bool = True,
        stream_fps: float = 2.0,
        tier2_reviewer: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
    ):
        self.log_path = Path(log_path) if log_path else Path.cwd() / "skynet_log.json"
        self.memory_path = Path(memory_path) if memory_path else Path.cwd() / ".skynet_memory.json"
        self.is_trusted = is_trusted
        self.dry_run_default = dry_run_default
        self.zero_retention = bool(zero_retention)
        self.speed_profile = speed_profile if speed_profile in SPEED_PRESETS else "balanced"
        self.input_mode = "text"
        self.tier2_reviewer = tier2_reviewer
        self.stream = ScreenStream(fps=stream_fps, zero_retention=self.zero_retention)
        self.overlays: List[Dict[str, Any]] = []
        self._action_queue: Deque[Tuple[str, Dict[str, Any]]] = collections.deque()
        self._last_esc_ts: Optional[float] = None
        self._user_yield_active = False
        self._stop_event = threading.Event()
        self.running = False

    def stop(self) -> Dict[str, Any]:
        """Instant kill switch for autonomous loop and live frame stream."""
        self._stop_event.set()
        self.running = False
        self.stream.stop()
        return {"ok": True, "stopped": True}

    def register_escape_press(self, timestamp: Optional[float] = None) -> Dict[str, Any]:
        """Double-Esc within 1.0 second triggers instant kill switch."""
        now = time.monotonic() if timestamp is None else float(timestamp)
        if self._last_esc_ts is not None and (now - self._last_esc_ts) <= 1.0:
            self._last_esc_ts = None
            res = self.stop()
            return {**res, "trigger": "double_escape"}
        self._last_esc_ts = now
        return {"ok": True, "stopped": False, "armed": True, "window_s": 1.0}

    def set_speed_profile(self, profile: str) -> Dict[str, Any]:
        key = profile.strip().lower()
        if key not in SPEED_PRESETS:
            return {"ok": False, "error": f"invalid speed profile '{profile}'. Choose from: {', '.join(SPEED_PRESETS)}"}
        self.speed_profile = key
        return {"ok": True, "speed_profile": key, **SPEED_PRESETS[key]}

    def set_input_mode(self, mode: str) -> Dict[str, Any]:
        key = mode.strip().lower()
        if key not in INPUT_MODES:
            return {"ok": False, "error": f"invalid input mode '{mode}'. Choose from: {', '.join(INPUT_MODES)}"}
        self.input_mode = key
        voice_ready = bool(shutil.which("termux-speech-to-text"))
        return {"ok": True, "input_mode": key, "voice_bridge_available": voice_ready}

    def enqueue_early_action(self, action_type: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = params or {}
        valid, errs = validate_skynet_action(action_type, payload)
        if not valid:
            return {"ok": False, "error": "invalid_skynet_action", "details": errs}
        self._action_queue.append((action_type.strip().lower(), payload))
        return {"ok": True, "queued": len(self._action_queue), "action": action_type.strip().lower()}

    def drain_action_queue(self, dry_run: Optional[bool] = None, confirmed: bool = False) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        while self._action_queue:
            if self._stop_event.is_set() or self._user_yield_active:
                break
            act, params = self._action_queue.popleft()
            results.append(self.execute_action(act, params=params, dry_run=dry_run, confirmed=confirmed))
        return results

    def yield_to_user(self, active: bool = True) -> Dict[str, Any]:
        """Immediate user-input priority: pauses queued/autonomous actions whenever user interrupts."""
        self._user_yield_active = bool(active)
        if self._user_yield_active:
            self.running = False
        return {"ok": True, "user_yield_active": self._user_yield_active}

    def annotate(
        self,
        kind: str,
        color: str = "#00e5ff",
        x: Optional[float] = None,
        y: Optional[float] = None,
        w: Optional[float] = None,
        h: Optional[float] = None,
        radius: Optional[float] = None,
        text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """On-screen Overlay / Teach Mode: show the user where to click or highlight a region."""
        ov_kind = kind.strip().lower()
        if ov_kind not in OVERLAY_KINDS:
            return {"ok": False, "error": f"unsupported overlay kind '{kind}'"}
        if ov_kind == "clear":
            self.overlays.clear()
            return {"ok": True, "action": "annotate", "kind": "clear", "active_overlays": 0}
        params: Dict[str, Any] = {"kind": ov_kind, "color": color}
        for k, v in (("x", x), ("y", y), ("w", w), ("h", h), ("radius", radius), ("text", text)):
            if v is not None:
                params[k] = v
        overlay = {
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            **params,
            "mode": "dry_run_overlay",
        }
        self.overlays.append(overlay)
        return {"ok": True, "action": "annotate", "overlay": overlay, "active_overlays": len(self.overlays)}

    def load_log(self) -> List[Dict[str, Any]]:
        if not self.log_path.is_file():
            return []
        try:
            data = json.loads(self.log_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def load_memory(self) -> List[Dict[str, Any]]:
        if not self.memory_path.is_file():
            return []
        try:
            data = json.loads(self.memory_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _append_json(self, path: Path, entry: Dict[str, Any]) -> None:
        rows: List[Dict[str, Any]] = []
        if path.is_file():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    rows = loaded
            except (OSError, json.JSONDecodeError):
                rows = []
        rows.append(entry)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")

    def execute_action(
        self,
        action_type: str,
        params: Optional[Dict[str, Any]] = None,
        dry_run: Optional[bool] = None,
        confirmed: bool = False,
        target_os: Optional[str] = None,
        bypass_safety_for_test: bool = False,
    ) -> Dict[str, Any]:
        payload = params or {}
        if self._user_yield_active:
            return {"ok": False, "error": "yielded_to_user", "note": "User input priority active; resume before acting."}

        valid, errs = validate_skynet_action(action_type, payload)
        if not valid:
            return {"ok": False, "error": "invalid_skynet_action", "details": errs}

        if not bypass_safety_for_test:
            safety = evaluate_safety_monitor(action_type, payload, tier2_reviewer=self.tier2_reviewer)
            if not safety["allowed"]:
                return {
                    "ok": False,
                    "error": f"safety_tier{safety['tier']}_{safety['decision']}",
                    "safety": safety,
                }

        effective_dry_run = self.dry_run_default if dry_run is None else bool(dry_run)
        if not effective_dry_run:
            if not self.is_trusted():
                return {"ok": False, "error": "workspace_not_trusted", "note": "Run /permissions trust first."}
            if not confirmed:
                return {"ok": False, "error": "interactive_confirmation_required", "note": "Explicit confirmation required for live Skynet actions."}

        if action_type.strip().lower() == "annotate":
            return self.annotate(
                kind=str(payload.get("kind", "highlight")),
                color=str(payload.get("color", "#00e5ff")),
                x=payload.get("x"),
                y=payload.get("y"),
                w=payload.get("w"),
                h=payload.get("h"),
                radius=payload.get("radius"),
                text=payload.get("text"),
            )

        os_name = target_os or detect_platform_capabilities()["platform"]
        cmd_preview = build_platform_command(os_name, action_type, payload)
        entry: Dict[str, Any] = {
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "platform": os_name,
            "action": action_type.strip().lower(),
            "params": payload,
            "speed_profile": self.speed_profile,
            "command_preview": cmd_preview,
            "mode": "dry_run" if effective_dry_run else "live_gated",
            "executed": not effective_dry_run,
            "status": "simulated" if effective_dry_run else "adapter_ready",
        }
        self._append_json(self.log_path, entry)
        return {"ok": True, **entry}

    def run_autonomous_loop(
        self,
        goal: str,
        max_steps: int = 3,
        decide_fn: Optional[Callable[[int, str, List[Dict[str, Any]]], Tuple[str, Dict[str, Any], bool]]] = None,
        dry_run: bool = True,
    ) -> Dict[str, Any]:
        """
        Persistent Observe -> Decide -> Act -> Learn loop with max_steps,
        repeated-action loop detection, user-input priority yield, and instant kill switch (`stop()`).
        """
        self._stop_event.clear()
        self.running = True
        self.stream.start()
        steps_run: List[Dict[str, Any]] = []
        seen_signatures: set[str] = set()
        stop_reason = "max_steps_reached"

        try:
            for step in range(1, max(1, int(max_steps)) + 1):
                if self._stop_event.is_set():
                    stop_reason = "kill_switch_stopped"
                    break
                if self._user_yield_active:
                    stop_reason = "yielded_to_user"
                    break

                self.stream.push_frame(label=f"obs_{step}")

                if decide_fn is not None:
                    act_type, params, done = decide_fn(step, goal, steps_run)
                else:
                    act_type = "screenshot" if step == 1 else "type"
                    params = {"label": f"obs_{step}"} if step == 1 else {"text": f"step_{step}"}
                    done = (step >= max_steps)

                sig = json.dumps({"a": act_type, "p": params}, sort_keys=True)
                if sig in seen_signatures:
                    stop_reason = "loop_detected"
                    break
                seen_signatures.add(sig)

                res = self.execute_action(act_type, params=params, dry_run=dry_run, confirmed=False)
                step_rec = {"step": step, "action": act_type, "ok": res["ok"], "mode": res.get("mode")}
                steps_run.append(step_rec)
                self._append_json(
                    self.memory_path,
                    {
                        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                        "goal": goal,
                        "step": step,
                        "action": act_type,
                        "params": params,
                        "outcome_ok": res["ok"],
                    },
                )
                if done:
                    stop_reason = "goal_done"
                    break
        finally:
            self.running = False
            self.stream.stop()

        return {
            "ok": True,
            "goal": goal,
            "steps_executed": len(steps_run),
            "stop_reason": stop_reason,
            "steps": steps_run,
            "memory_entries": len(self.load_memory()),
        }

    def status(self) -> Dict[str, Any]:
        caps = detect_platform_capabilities()
        return {
            "ok": True,
            "running": self.running,
            "dry_run_default": self.dry_run_default,
            "zero_retention": self.zero_retention,
            "speed_profile": self.speed_profile,
            "input_mode": self.input_mode,
            "user_yield_active": self._user_yield_active,
            "active_overlays": len(self.overlays),
            "queued_actions": len(self._action_queue),
            "workspace_trusted": self.is_trusted(),
            "supported_actions": sorted(SKYNET_ACTION_SCHEMAS.keys()),
            "logged_actions": len(self.load_log()),
            "memory_entries": len(self.load_memory()),
            "log_path": str(self.log_path),
            "memory_path": str(self.memory_path),
            "stream": self.stream.status(),
            **caps,
        }
