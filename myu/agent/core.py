"""Agent class — holds the provider, memory, skills, and conversation state."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import AgentConfig
from ..memory import MemoryStore
from ..providers import Provider, ToolCall, build_provider
from ..skills import SkillRegistry
from ..tools import REGISTRY as TOOL_REGISTRY


@dataclass
class Agent:
    config: AgentConfig
    provider: Provider
    memory: MemoryStore
    skills: SkillRegistry
    session_id: str
    messages: list[dict[str, Any]] = field(default_factory=list)
    memory_snapshot: list = field(default_factory=list)
    system_prompt: str = ""

    @classmethod
    def bootstrap(cls, config: AgentConfig, session_id: str | None = None, project_skill_dirs: list[Path] | None = None) -> "Agent":
        provider = build_provider(config)
        memory = MemoryStore(config.state_db)

        search_dirs = [config.user_skills_dir]
        if project_skill_dirs:
            search_dirs.extend(project_skill_dirs)
        search_dirs.extend(Path(p).expanduser() for p in config.extra_skill_dirs)
        skills = SkillRegistry(search_dirs)

        if session_id and memory.session_exists(session_id):
            messages = memory.load_session(session_id)
        else:
            session_id = memory.new_session(title=None, model=provider.model)
            messages = []

        snapshot = memory.recent_memories(config.memory_snapshot_size)
        agent = cls(
            config=config,
            provider=provider,
            memory=memory,
            skills=skills,
            session_id=session_id,
            messages=messages,
            memory_snapshot=snapshot,
        )
        agent.system_prompt = agent._build_system_prompt()

        TOOL_REGISTRY.set_context(memory=memory, skills=skills, cwd=os.getcwd())
        return agent

    def _build_system_prompt(self) -> str:
        parts: list[str] = [self.config.system_prompt.strip()]

        if self.memory_snapshot:
            parts.append("## Long-term memories (read-only snapshot from session start)")
            for m in self.memory_snapshot:
                tag_part = f" [{', '.join(m.tags)}]" if m.tags else ""
                parts.append(f"- #{m.id}{tag_part} {m.content}")

        skill_items = self.skills.all()
        if skill_items:
            parts.append(
                "\n## Available skills (call skill_view to load full instructions)"
            )
            for s in skill_items:
                parts.append(f"- {s.name}: {s.description}")

        return "\n".join(parts)

    def build_context(self) -> list[dict[str, Any]]:
        """Compose the message list for the provider: system prompt + stored messages."""
        return [{"role": "system", "content": self.system_prompt}] + self.messages

    def reset_session(self) -> None:
        self.session_id = self.memory.new_session(title=None, model=self.provider.model)
        self.messages = []
        self.memory_snapshot = self.memory.recent_memories(self.config.memory_snapshot_size)
        self.system_prompt = self._build_system_prompt()

    def switch_session(self, session_id: str) -> bool:
        if not self.memory.session_exists(session_id):
            return False
        self.session_id = session_id
        self.messages = self.memory.load_session(session_id)
        return True

    def refresh_skills(self) -> None:
        self.skills.reload()
        self.system_prompt = self._build_system_prompt()

    # --- persistence helpers used by the loop --------------------------------

    def persist_user(self, content: str) -> None:
        self.memory.append_message(self.session_id, "user", content)

    def persist_assistant(self, content: str, tool_calls: list[ToolCall]) -> None:
        tc_dicts = [_toolcall_to_openai(tc) for tc in tool_calls] if tool_calls else None
        self.memory.append_message(self.session_id, "assistant", content, tool_calls=tc_dicts)

    def persist_tool_result(self, tc_id: str, name: str, content: str) -> None:
        self.memory.append_message(
            self.session_id,
            "tool",
            content,
            tool_call_id=tc_id,
            name=name,
        )


def _toolcall_to_openai(tc: ToolCall) -> dict[str, Any]:
    import json

    return {
        "id": tc.id,
        "type": "function",
        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
    }
