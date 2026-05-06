"""Factory: turn AgentConfig into a Provider, with auto-detection."""

from __future__ import annotations

import os

from ..config import AgentConfig
from .base import Provider


def _detect_provider() -> str:
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    raise RuntimeError(
        "No API key found. Set OPENAI_API_KEY or ANTHROPIC_API_KEY in your environment or ~/.myu/.env."
    )


def build_provider(cfg: AgentConfig) -> Provider:
    name = cfg.provider
    if name == "auto":
        name = _detect_provider()

    if name == "openai":
        from . import openai_provider
        return openai_provider.make(cfg.model, cfg.openai_base_url)

    if name == "anthropic":
        from . import anthropic_provider
        return anthropic_provider.make(cfg.model, cfg.anthropic_base_url)

    raise ValueError(f"Unknown provider: {name}")
