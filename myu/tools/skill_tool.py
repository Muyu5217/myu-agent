"""`skill_list` and `skill_view` — progressive disclosure of skills."""

from __future__ import annotations

from typing import Any

from .registry import ToolContext, register

LIST_SCHEMA = {
    "name": "skill_list",
    "description": "List every available skill with its one-line description. Call this to discover skills, then skill_view to load full instructions for one.",
    "parameters": {"type": "object", "properties": {}, "required": []},
}


def _list(args: dict[str, Any], ctx: ToolContext) -> str:
    if ctx.skills is None:
        return "(no skills registry)"
    skills = ctx.skills.all()
    if not skills:
        return "(no skills installed)"
    return "\n".join(f"- {s.name}: {s.description}" for s in skills)


register("skill_list", LIST_SCHEMA, _list)


VIEW_SCHEMA = {
    "name": "skill_view",
    "description": "Load the full instructions for a specific skill by name. Call this before acting on a user request that matches a known skill.",
    "parameters": {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    },
}


def _view(args: dict[str, Any], ctx: ToolContext) -> str:
    if ctx.skills is None:
        return "(no skills registry)"
    skill = ctx.skills.get(args["name"])
    if skill is None:
        available = ", ".join(s.name for s in ctx.skills.all()) or "(none)"
        return f"[error] unknown skill '{args['name']}'. Available: {available}"
    return f"# skill: {skill.name}\n{skill.description}\n\n{skill.body}"


register("skill_view", VIEW_SCHEMA, _view)
