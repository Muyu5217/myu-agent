"""Skill loader — Markdown + YAML frontmatter.

A skill is a directory containing SKILL.md. Frontmatter fields:
  name:         short id, required
  description:  one-line summary, required (shown in system prompt)
  version:      optional
Body is free-form Markdown (instructions, examples) — only surfaced when the LLM
calls skill_view.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import frontmatter


@dataclass
class Skill:
    name: str
    description: str
    body: str
    path: Path
    version: str | None = None


class SkillRegistry:
    def __init__(self, search_dirs: list[Path]):
        self._search_dirs = [d for d in search_dirs if d and d.exists()]
        self._skills: dict[str, Skill] = {}
        self.reload()

    def reload(self) -> None:
        self._skills.clear()
        for base in self._search_dirs:
            for skill_md in base.glob("*/SKILL.md"):
                skill = _parse_skill(skill_md)
                if skill and skill.name not in self._skills:
                    self._skills[skill.name] = skill

    def all(self) -> list[Skill]:
        return sorted(self._skills.values(), key=lambda s: s.name)

    def get(self, name: str) -> Skill | None:
        return self._skills.get(name)


def _parse_skill(path: Path) -> Skill | None:
    try:
        post = frontmatter.load(path)
    except Exception:
        return None
    meta = post.metadata or {}
    name = meta.get("name") or path.parent.name
    description = meta.get("description", "")
    if not name or not description:
        return None
    return Skill(
        name=str(name).strip(),
        description=str(description).strip(),
        body=post.content.strip(),
        path=path,
        version=str(meta["version"]) if "version" in meta else None,
    )
