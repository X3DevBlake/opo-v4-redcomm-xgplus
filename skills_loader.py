"""
Open SKILL.md Loader & Lightweight MCP Server Registry Manager (v0.2.0)

Zero-dependency pure Python stdlib module:
- Scans ~/.agents/skills/ and local ./skills/ for SKILL.md files with YAML frontmatter
- Manages mcp_servers.json registry entries safely (zero auto-execution without permission)
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclasses.dataclass
class SkillEntry:
    name: str
    description: str
    path: str
    source: str


def parse_skill_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    """Minimal stdlib YAML frontmatter parser for SKILL.md files."""
    stripped = text.lstrip("\ufeff")
    if not stripped.startswith("---"):
        return {}, stripped
    parts = stripped.split("---", 2)
    if len(parts) < 3:
        return {}, stripped
    raw_meta = parts[1].strip()
    body = parts[2].strip()
    meta: Dict[str, str] = {}
    for line in raw_meta.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        meta[key.strip().lower()] = val.strip().strip('"').strip("'")
    return meta, body


def discover_skills(
    extra_dirs: Optional[List[Path]] = None,
    include_home: bool = True,
) -> List[SkillEntry]:
    """Discover SKILL.md files from ~/.agents/skills/, ./skills/, and optional extra dirs."""
    search_dirs: List[Tuple[str, Path]] = []
    if include_home:
        search_dirs.append(("user_home", Path.home() / ".agents" / "skills"))
    search_dirs.append(("local_workspace", Path.cwd() / "skills"))
    if extra_dirs:
        for d in extra_dirs:
            search_dirs.append(("custom", Path(d)))

    found: Dict[str, SkillEntry] = {}
    for label, base_dir in search_dirs:
        if not base_dir.is_dir():
            continue
        for skill_md in sorted(base_dir.glob("**/SKILL.md")):
            try:
                content = skill_md.read_text(encoding="utf-8")
            except OSError:
                continue
            meta, _ = parse_skill_frontmatter(content)
            name = meta.get("name") or skill_md.parent.name
            desc = meta.get("description") or "No description provided"
            found[name] = SkillEntry(
                name=name,
                description=desc,
                path=str(skill_md),
                source=label,
            )
    return list(found.values())


def generate_skill_proposal(name: str, description: str, rule_body: str) -> str:
    """Create a reviewable SKILL.md proposal string (used by /learn)."""
    safe_name = name.strip().lower().replace(" ", "-")
    return (
        "---\n"
        f"name: {safe_name}\n"
        f"description: {description.strip()}\n"
        "---\n\n"
        f"# {name.strip()}\n\n"
        f"{rule_body.strip()}\n"
    )


class McpRegistry:
    """Safe config manager for mcp_servers.json (never auto-executes server commands)."""

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = Path(config_path) if config_path else Path.cwd() / "mcp_servers.json"

    def load(self) -> Dict[str, Any]:
        if not self.config_path.is_file():
            return {"mcpServers": {}}
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("mcpServers"), dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"mcpServers": {}}

    def save(self, data: Dict[str, Any]) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def list_servers(self) -> Dict[str, Dict[str, Any]]:
        return dict(self.load().get("mcpServers", {}))

    def register_server(
        self,
        name: str,
        command: str,
        args: Optional[List[str]] = None,
        enabled: bool = False,
    ) -> Dict[str, Any]:
        """Add or update an MCP server definition (disabled by default for safety)."""
        data = self.load()
        entry = {
            "command": command,
            "args": list(args or []),
            "enabled": bool(enabled),
            "requires_permission": True,
        }
        data["mcpServers"][name] = entry
        self.save(data)
        return entry

    def remove_server(self, name: str) -> bool:
        data = self.load()
        if name not in data["mcpServers"]:
            return False
        del data["mcpServers"][name]
        self.save(data)
        return True
