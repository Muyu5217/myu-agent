"""`memory_add` and `memory_search` — expose long-term memory to the model."""

from __future__ import annotations

from typing import Any

from .registry import ToolContext, register

ADD_SCHEMA = {
    "name": "memory_add",
    "description": "Save a fact or preference to long-term memory (persists across sessions). Use for user preferences, recurring project context, conclusions worth remembering. Keep entries short (one fact per call).",
    "parameters": {
        "type": "object",
        "properties": {
            "content": {"type": "string", "description": "The fact or note to remember."},
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional tags for retrieval.",
            },
        },
        "required": ["content"],
    },
}


def _add(args: dict[str, Any], ctx: ToolContext) -> str:
    if ctx.memory is None:
        return "[error] memory store unavailable"
    tags = args.get("tags") or []
    if not isinstance(tags, list):
        tags = []
    mid = ctx.memory.add_memory(args["content"], tags)
    return f"[ok] saved memory #{mid}"


register("memory_add", ADD_SCHEMA, _add)


SEARCH_SCHEMA = {
    "name": "memory_search",
    "description": "Search long-term memory by substring (content or tag). Returns up to `limit` matches ordered by recency.",
    "parameters": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "limit": {"type": "integer", "default": 10},
        },
        "required": ["query"],
    },
}


def _search(args: dict[str, Any], ctx: ToolContext) -> str:
    if ctx.memory is None:
        return "[error] memory store unavailable"
    rows = ctx.memory.search_memories(args["query"], int(args.get("limit", 10)))
    if not rows:
        return "(no matches)"
    out = []
    for m in rows:
        tag_part = f" [{', '.join(m.tags)}]" if m.tags else ""
        out.append(f"#{m.id}{tag_part} {m.content}")
    return "\n".join(out)


register("memory_search", SEARCH_SCHEMA, _search)
