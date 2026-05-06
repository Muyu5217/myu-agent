"""OpenAI provider — also covers OpenAI-compatible endpoints (OpenRouter, local, etc.)."""

from __future__ import annotations

import json
import os
from typing import Any

from openai import OpenAI

from .base import Provider, ProviderResponse, StreamCallback, ToolCall


class OpenAIProvider:
    name = "openai"

    def __init__(self, model: str, base_url: str | None = None, api_key: str | None = None):
        self.model = model
        self._client = OpenAI(
            api_key=api_key or os.environ.get("OPENAI_API_KEY"),
            base_url=base_url,
        )

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        stream_cb: StreamCallback | None = None,
    ) -> ProviderResponse:
        kwargs: dict[str, Any] = {"model": self.model, "messages": messages}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        if stream_cb is None:
            resp = self._client.chat.completions.create(**kwargs)
            return _parse_nonstream(resp)

        kwargs["stream"] = True
        kwargs["stream_options"] = {"include_usage": True}
        return _consume_stream(self._client.chat.completions.create(**kwargs), stream_cb)


def _parse_nonstream(resp: Any) -> ProviderResponse:
    choice = resp.choices[0]
    msg = choice.message
    tool_calls: list[ToolCall] = []
    for tc in msg.tool_calls or []:
        try:
            args = json.loads(tc.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {"_raw": tc.function.arguments}
        tool_calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args))

    usage = {}
    if resp.usage:
        usage = {
            "input_tokens": resp.usage.prompt_tokens or 0,
            "output_tokens": resp.usage.completion_tokens or 0,
        }

    return ProviderResponse(
        content=msg.content or "",
        tool_calls=tool_calls,
        finish_reason=choice.finish_reason or "stop",
        usage=usage,
    )


def _consume_stream(stream: Any, stream_cb: StreamCallback) -> ProviderResponse:
    """Consume an OpenAI chat-completion stream, forwarding text deltas to stream_cb."""
    content_parts: list[str] = []
    tool_calls_by_index: dict[int, dict[str, Any]] = {}
    finish_reason = "stop"
    usage: dict[str, int] = {}

    for chunk in stream:
        if getattr(chunk, "usage", None):
            usage = {
                "input_tokens": chunk.usage.prompt_tokens or 0,
                "output_tokens": chunk.usage.completion_tokens or 0,
            }
        if not chunk.choices:
            continue
        choice = chunk.choices[0]
        delta = choice.delta
        if choice.finish_reason:
            finish_reason = choice.finish_reason

        if delta.content:
            content_parts.append(delta.content)
            stream_cb(delta.content)

        for tc_delta in delta.tool_calls or []:
            idx = tc_delta.index
            slot = tool_calls_by_index.setdefault(
                idx, {"id": None, "name": "", "arguments": ""}
            )
            if tc_delta.id:
                slot["id"] = tc_delta.id
            if tc_delta.function:
                if tc_delta.function.name:
                    slot["name"] += tc_delta.function.name
                if tc_delta.function.arguments:
                    slot["arguments"] += tc_delta.function.arguments

    tool_calls: list[ToolCall] = []
    for idx in sorted(tool_calls_by_index):
        slot = tool_calls_by_index[idx]
        try:
            args = json.loads(slot["arguments"] or "{}")
        except json.JSONDecodeError:
            args = {"_raw": slot["arguments"]}
        tool_calls.append(
            ToolCall(id=slot["id"] or f"call_{idx}", name=slot["name"], arguments=args)
        )

    return ProviderResponse(
        content="".join(content_parts),
        tool_calls=tool_calls,
        finish_reason=finish_reason,
        usage=usage,
    )


def make(model: str | None, base_url: str | None = None) -> Provider:
    return OpenAIProvider(model=model or "gpt-4o-mini", base_url=base_url)
