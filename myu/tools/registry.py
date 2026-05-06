"""Tool registry singleton.

Tools register themselves at import time via :func:`register`. The Agent calls
:meth:`ToolRegistry.list_schemas` when building prompts and :meth:`dispatch`
when executing a model-requested call.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

Handler = Callable[[dict[str, Any], "ToolContext"], str]


@dataclass
class ToolContext:
    """Runtime context passed to handlers — lets tools reach the store, skills, etc.

    Populated by the Agent before dispatching; individual handlers pick out what they need.
    """
    memory: Any = None    # MemoryStore
    skills: Any = None    # SkillRegistry
    cwd: str | None = None


@dataclass
class ToolEntry:
    name: str
    schema: dict[str, Any]   # raw OpenAI function schema (name/description/parameters)
    handler: Handler


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolEntry] = {}
        self._context = ToolContext()

    def register(self, name: str, schema: dict[str, Any], handler: Handler) -> None:
        if "name" not in schema:
            schema = {**schema, "name": name}
        self._tools[name] = ToolEntry(name=name, schema=schema, handler=handler)

    def has(self, name: str) -> bool:
        return name in self._tools

    def names(self) -> list[str]:
        return sorted(self._tools)

    def set_context(self, **kwargs: Any) -> None:
        for k, v in kwargs.items():
            setattr(self._context, k, v)

    def list_schemas(self) -> list[dict[str, Any]]:
        return [{"type": "function", "function": e.schema} for e in self._tools.values()]

    def dispatch(self, name: str, args: dict[str, Any]) -> str:
        entry = self._tools.get(name)
        if entry is None:
            return f"[tool error] unknown tool: {name}"
        try:
            result = entry.handler(args or {}, self._context)
        except Exception as e:   # noqa: BLE001
            return f"[tool error] {type(e).__name__}: {e}"
        if not isinstance(result, str):
            result = str(result)
        return result


# Module-level singleton.
REGISTRY = ToolRegistry()


def register(name: str, schema: dict[str, Any], handler: Handler) -> None:
    REGISTRY.register(name, schema, handler)
