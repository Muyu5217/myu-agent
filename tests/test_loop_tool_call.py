"""End-to-end-ish test: drive run_turn with a fake provider that issues one tool call."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from myu.agent import Agent, run_turn
from myu.config import AgentConfig
from myu.memory import MemoryStore
from myu.providers.base import ProviderResponse, ToolCall
from myu.skills import SkillRegistry
from myu.tools import REGISTRY as TOOL_REGISTRY


class FakeProvider:
    name = "fake"
    model = "fake-model"

    def __init__(self, responses: list[ProviderResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[list[dict[str, Any]]] = []

    def chat(self, messages, tools, stream_cb=None):  # type: ignore[no-untyped-def]
        self.calls.append(messages)
        return self._responses.pop(0)


def test_tool_call_then_final(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("MYU_HOME", str(tmp_path))

    cfg = AgentConfig(provider="openai", model="fake", myu_home=tmp_path)
    memory = MemoryStore(cfg.state_db)
    skills = SkillRegistry([])
    session_id = memory.new_session(model="fake")
    TOOL_REGISTRY.set_context(memory=memory, skills=skills, cwd=str(tmp_path))

    provider = FakeProvider([
        ProviderResponse(
            content="",
            tool_calls=[ToolCall(id="c1", name="file_write", arguments={"path": str(tmp_path / "a.txt"), "content": "hi"})],
            finish_reason="tool_use",
        ),
        ProviderResponse(content="Done — wrote the file.", finish_reason="stop"),
    ])

    agent = Agent(
        config=cfg,
        provider=provider,
        memory=memory,
        skills=skills,
        session_id=session_id,
    )
    agent.system_prompt = agent._build_system_prompt()

    final = run_turn(agent, "please write hi to a.txt")

    assert final == "Done — wrote the file."
    assert (tmp_path / "a.txt").read_text() == "hi"
    assert len(provider.calls) == 2

    # Persisted history should contain user + assistant(tool_call) + tool(result) + assistant(final).
    persisted = memory.load_session(session_id)
    roles = [m["role"] for m in persisted]
    assert roles == ["user", "assistant", "tool", "assistant"]
    assert persisted[1]["tool_calls"][0]["function"]["name"] == "file_write"
    memory.close()
