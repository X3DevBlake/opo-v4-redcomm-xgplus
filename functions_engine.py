"""
Native Structured Function Calling Engine (v0.4.0)

Pure-Python stdlib-first module providing:
- Canonical JSON-Schema tool definitions translated to provider-native formats:
  * OpenAI / NVIDIA NIM (`tools: [{"type": "function", "function": {...}}]`)
  * Gemini (`function_declarations: [...]`)
  * Anthropic (`tools: [{"name": ..., "input_schema": {...}}]`)
  * Ollama (`/api/chat` `tools` array)
- Strict pure-Python argument validator (required, type, enum, minimum, maximum)
- Parallel multi-tool dispatch (`ThreadPoolExecutor`, capped worker count)
- Malformed-call retry / structured error recovery helper (`max_retries=2`)
- Permission gating for side-effecting tools via `/permissions` trust callback
"""

from __future__ import annotations

import concurrent.futures
import dataclasses
import json
from typing import Any, Callable, Dict, List, Optional, Tuple


@dataclasses.dataclass
class FunctionSpec:
    name: str
    description: str
    parameters: Dict[str, Any]
    handler: Callable[[Dict[str, Any]], Dict[str, Any]]
    requires_permission: bool = False


def validate_arguments(schema: Dict[str, Any], args: Any) -> Tuple[bool, List[str]]:
    """Strict pure-Python JSON-Schema argument validator."""
    errors: List[str] = []
    if not isinstance(args, dict):
        return False, ["arguments must be a JSON object"]

    required = schema.get("required", [])
    for key in required:
        if key not in args:
            errors.append(f"missing required argument: '{key}'")

    props = schema.get("properties", {})
    for key, val in args.items():
        if key not in props:
            continue
        spec = props[key]
        expected_type = spec.get("type")
        if expected_type == "string" and not isinstance(val, str):
            errors.append(f"'{key}' must be string")
        elif expected_type == "integer" and (isinstance(val, bool) or not isinstance(val, int)):
            errors.append(f"'{key}' must be integer")
        elif expected_type == "number" and (isinstance(val, bool) or not isinstance(val, (int, float))):
            errors.append(f"'{key}' must be number")
        elif expected_type == "boolean" and not isinstance(val, bool):
            errors.append(f"'{key}' must be boolean")
        elif expected_type == "array" and not isinstance(val, list):
            errors.append(f"'{key}' must be array")
        elif expected_type == "object" and not isinstance(val, dict):
            errors.append(f"'{key}' must be object")

        if "enum" in spec and val not in spec["enum"]:
            errors.append(f"'{key}' must be one of {spec['enum']}")
        if "minimum" in spec and isinstance(val, (int, float)) and not isinstance(val, bool):
            if val < spec["minimum"]:
                errors.append(f"'{key}' must be >= {spec['minimum']}")
        if "maximum" in spec and isinstance(val, (int, float)) and not isinstance(val, bool):
            if val > spec["maximum"]:
                errors.append(f"'{key}' must be <= {spec['maximum']}")

    return len(errors) == 0, errors


class FunctionsEngine:
    """Provider-agnostic native function-calling registry & parallel dispatcher."""

    def __init__(
        self,
        is_trusted: Callable[[], bool] = lambda: False,
        max_workers: int = 4,
    ):
        self._specs: Dict[str, FunctionSpec] = {}
        self.is_trusted = is_trusted
        self.max_workers = max(1, min(int(max_workers), 8))

    def register(self, spec: FunctionSpec) -> None:
        self._specs[spec.name] = spec

    def list_specs(self) -> List[FunctionSpec]:
        return list(self._specs.values())

    def export_schemas(self, provider: str) -> List[Dict[str, Any]]:
        """Translate registered tool specs into provider-native schema payloads."""
        p = provider.strip().lower()
        out: List[Dict[str, Any]] = []
        for s in self._specs.values():
            if p in ("openai", "nvidia", "ollama"):
                out.append(
                    {
                        "type": "function",
                        "function": {
                            "name": s.name,
                            "description": s.description,
                            "parameters": s.parameters,
                        },
                    }
                )
            elif p == "gemini":
                out.append(
                    {
                        "name": s.name,
                        "description": s.description,
                        "parameters": s.parameters,
                    }
                )
            elif p == "anthropic":
                out.append(
                    {
                        "name": s.name,
                        "description": s.description,
                        "input_schema": s.parameters,
                    }
                )
            else:
                out.append(
                    {
                        "name": s.name,
                        "description": s.description,
                        "parameters": s.parameters,
                    }
                )
        return out

    def dispatch_one(self, call: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and execute a single tool call dict: {id, name, arguments}."""
        call_id = str(call.get("id", "call_0"))
        name = str(call.get("name", "")).strip()
        raw_args = call.get("arguments", {})

        if name not in self._specs:
            return {
                "id": call_id,
                "name": name,
                "ok": False,
                "error": f"unknown_tool: '{name}'",
                "retryable": True,
            }

        spec = self._specs[name]
        if isinstance(raw_args, str):
            try:
                parsed_args = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError as exc:
                return {
                    "id": call_id,
                    "name": name,
                    "ok": False,
                    "error": f"malformed_json_arguments: {exc}",
                    "retryable": True,
                }
        else:
            parsed_args = raw_args

        valid, errors = validate_arguments(spec.parameters, parsed_args)
        if not valid:
            return {
                "id": call_id,
                "name": name,
                "ok": False,
                "error": "schema_validation_failed",
                "details": errors,
                "retryable": True,
            }

        if spec.requires_permission and not self.is_trusted():
            return {
                "id": call_id,
                "name": name,
                "ok": False,
                "error": "permission_denied_untrusted_workspace",
                "retryable": False,
            }

        try:
            result = spec.handler(parsed_args)
            return {"id": call_id, "name": name, "ok": True, "result": result}
        except Exception as exc:
            return {"id": call_id, "name": name, "ok": False, "error": str(exc), "retryable": False}

    def dispatch_parallel(self, calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Execute multiple tool calls concurrently, preserving original order."""
        if not calls:
            return []
        if len(calls) == 1:
            return [self.dispatch_one(calls[0])]
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(self.max_workers, len(calls))) as pool:
            return list(pool.map(self.dispatch_one, calls))

    def execute_with_retry(
        self,
        initial_call: Dict[str, Any],
        repair_fn: Optional[Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]] = None,
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        """Dispatch a tool call with structured error recovery on malformed/invalid calls."""
        current = initial_call
        attempts = 0
        while True:
            attempts += 1
            res = self.dispatch_one(current)
            res["attempts"] = attempts
            if res["ok"] or not res.get("retryable") or repair_fn is None or attempts > max_retries:
                return res
            current = repair_fn(current, res)
