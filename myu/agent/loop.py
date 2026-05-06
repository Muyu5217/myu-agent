"""Tool-use loop — drives the agent through an LLM call + tool execution cycle."""

from __future__ import annotations

import json
from typing import Any, Callable

from ..tools import REGISTRY as TOOL_REGISTRY
from .core import Agent, _toolcall_to_openai

StreamCallback = Callable[[str], None]
ToolEventCallback = Callable[[str, dict[str, Any], str], None]   # (name, args, result_preview)


def run_turn(
    agent: Agent,
    user_message: str,
    stream_cb: StreamCallback | None = None,
    tool_event_cb: ToolEventCallback | None = None,
) -> str:
    """Run one user turn: append the message, drive tool-use to exhaustion, return final text.

    The loop exits when the model returns no tool_calls, or when max_iterations is hit.
    All messages (including tool results) are appended to agent.messages AND persisted.
    """
    user_msg = {"role": "user", "content": user_message}
    agent.messages.append(user_msg)
    agent.persist_user(user_message)

    final_text = ""

    for _ in range(agent.config.max_iterations):
        resp = agent.provider.chat(
            messages=agent.build_context(),
            tools=TOOL_REGISTRY.list_schemas(),
            stream_cb=stream_cb if agent.config.stream else None,
        )

        assistant_entry: dict[str, Any] = {"role": "assistant", "content": resp.content or ""}
        if resp.tool_calls:
            assistant_entry["tool_calls"] = [_toolcall_to_openai(tc) for tc in resp.tool_calls]
        agent.messages.append(assistant_entry)
        agent.persist_assistant(resp.content or "", resp.tool_calls)

        if not resp.tool_calls:
            final_text = resp.content or ""
            break

        for tc in resp.tool_calls:
            raw = TOOL_REGISTRY.dispatch(tc.name, tc.arguments)
            truncated = raw[: agent.config.max_tool_result_chars]
            agent.messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": tc.name,
                    "content": truncated,
                }
            )
            agent.persist_tool_result(tc.id, tc.name, truncated)
            if tool_event_cb:
                preview = truncated if len(truncated) <= 400 else truncated[:400] + "…"
                tool_event_cb(tc.name, tc.arguments, preview)
    else:
        final_text = "[reached max iterations — stopping to avoid runaway]"
        agent.messages.append({"role": "assistant", "content": final_text})
        agent.persist_assistant(final_text, [])

    # Auto-title new sessions after the first turn, from the user's first message.
    if len(agent.messages) <= 4:
        title = user_message.splitlines()[0][:60].strip() or "(untitled)"
        agent.memory.set_title(agent.session_id, title)

    return final_text


# Keep json import referenced for tests that import the module.
_ = json
