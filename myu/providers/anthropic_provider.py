"""Anthropic provider — translates between OpenAI-style messages/tools and the Messages API."""

from __future__ import annotations

import os
from typing import Any

import anthropic

from .base import Provider, ProviderResponse, StreamCallback, ToolCall


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, model: str, base_url: str | None = None, api_key: str | None = None):
        self.model = model
        kwargs: dict[str, Any] = {"api_key": api_key or os.environ.get("ANTHROPIC_API_KEY")}
        if base_url:
            kwargs["base_url"] = base_url
        self._client = anthropic.Anthropic(**kwargs)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        stream_cb: StreamCallback | None = None,
    ) -> ProviderResponse:
        system_text, converted = _convert_messages(messages)
        converted_tools = [_convert_tool(t) for t in tools] if tools else []

        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": 4096,
            "messages": converted,
        }
        if system_text:
            kwargs["system"] = system_text
        if converted_tools:
            kwargs["tools"] = converted_tools

        if stream_cb is None:
            msg = self._client.messages.create(**kwargs)
            return _parse_message(msg)

        return _consume_stream(self._client, kwargs, stream_cb)


def _convert_tool(openai_tool: dict[str, Any]) -> dict[str, Any]:
    fn = openai_tool["function"]
    return {
        "name": fn["name"],
        "description": fn.get("description", ""),
        "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
    }


def _convert_messages(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Pull out system messages, collapse tool results into user turns, and rewrite tool_calls as tool_use blocks.

    OpenAI message shapes we handle:
      - {"role": "system", "content": "..."}
      - {"role": "user", "content": "..."}
      - {"role": "assistant", "content": "...", "tool_calls": [{"id","type":"function","function":{"name","arguments"}}]}
      - {"role": "tool", "tool_call_id": "...", "name": "...", "content": "..."}
    """
    system_parts: list[str] = []
    converted: list[dict[str, Any]] = []

    for m in messages:
        role = m.get("role")
        if role == "system":
            if m.get("content"):
                system_parts.append(m["content"])
            continue

        if role == "user":
            converted.append({"role": "user", "content": m.get("content", "")})
            continue

        if role == "assistant":
            blocks: list[dict[str, Any]] = []
            if m.get("content"):
                blocks.append({"type": "text", "text": m["content"]})
            for tc in m.get("tool_calls") or []:
                import json as _json

                fn = tc.get("function") or {}
                raw_args = fn.get("arguments", "{}")
                try:
                    args = _json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except Exception:
                    args = {}
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": tc.get("id", ""),
                        "name": fn.get("name", ""),
                        "input": args,
                    }
                )
            if blocks:
                converted.append({"role": "assistant", "content": blocks})
            continue

        if role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": m.get("tool_call_id", ""),
                "content": m.get("content", ""),
            }
            if converted and converted[-1]["role"] == "user" and isinstance(
                converted[-1]["content"], list
            ):
                converted[-1]["content"].append(block)
            else:
                converted.append({"role": "user", "content": [block]})
            continue

    return "\n\n".join(system_parts), converted


def _parse_message(msg: Any) -> ProviderResponse:
    content_parts: list[str] = []
    tool_calls: list[ToolCall] = []
    for block in msg.content:
        btype = getattr(block, "type", None)
        if btype == "text":
            content_parts.append(block.text)
        elif btype == "tool_use":
            tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=dict(block.input or {})))

    finish_reason = "tool_use" if tool_calls else (msg.stop_reason or "stop")
    usage = {}
    if msg.usage:
        usage = {
            "input_tokens": msg.usage.input_tokens or 0,
            "output_tokens": msg.usage.output_tokens or 0,
        }
    return ProviderResponse(
        content="".join(content_parts),
        tool_calls=tool_calls,
        finish_reason=finish_reason,
        usage=usage,
    )


def _consume_stream(client: Any, kwargs: dict[str, Any], stream_cb: StreamCallback) -> ProviderResponse:
    with client.messages.stream(**kwargs) as stream:
        for text in stream.text_stream:
            stream_cb(text)
        final = stream.get_final_message()
    return _parse_message(final)


def make(model: str | None, base_url: str | None = None) -> Provider:
    return AnthropicProvider(model=model or "claude-sonnet-4-5", base_url=base_url)
