"""Config loading — layered YAML + .env."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

MYU_HOME = Path(os.environ.get("MYU_HOME", Path.home() / ".myu"))
DEFAULT_SYSTEM_PROMPT = (
    "You are Myu, a helpful local AI agent. You can call tools to read files, "
    "run shell commands, fetch web pages, manage long-term memory, and load "
    "skills on demand. Prefer concise answers. When a user's request matches a "
    "known skill, call skill_view to load its full instructions before acting."
)


@dataclass
class AgentConfig:
    provider: str = "auto"               # auto | openai | anthropic
    model: str | None = None
    openai_base_url: str | None = None
    anthropic_base_url: str | None = None
    max_iterations: int = 20
    max_tool_result_chars: int = 40_000
    stream: bool = True
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    extra_skill_dirs: list[str] = field(default_factory=list)
    memory_snapshot_size: int = 20

    # Resolved at runtime:
    myu_home: Path = field(default_factory=lambda: MYU_HOME)

    @property
    def state_db(self) -> Path:
        return self.myu_home / "state.db"

    @property
    def history_file(self) -> Path:
        return self.myu_home / "history"

    @property
    def user_skills_dir(self) -> Path:
        return self.myu_home / "skills"


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML mapping at the top level")
    return data


def load_config(project_dir: Path | None = None) -> AgentConfig:
    """Load config from (lowest to highest precedence): defaults, ~/.myu/config.yaml, ./config.yaml.

    Also loads .env files from ~/.myu/.env and ./.env into os.environ.
    """
    MYU_HOME.mkdir(parents=True, exist_ok=True)

    # Load env files — project-level wins because it's loaded last with override=False only for user-level.
    user_env = MYU_HOME / ".env"
    if user_env.exists():
        load_dotenv(user_env, override=False)
    project_dir = project_dir or Path.cwd()
    project_env = project_dir / ".env"
    if project_env.exists():
        load_dotenv(project_env, override=True)

    merged: dict[str, Any] = {}
    merged.update(_load_yaml(MYU_HOME / "config.yaml"))
    merged.update(_load_yaml(project_dir / "config.yaml"))

    known = {f for f in AgentConfig.__dataclass_fields__ if f != "myu_home"}
    kwargs = {k: v for k, v in merged.items() if k in known}

    # Environment overrides for base URLs so users can point at OpenRouter etc.
    if not kwargs.get("openai_base_url") and os.environ.get("OPENAI_BASE_URL"):
        kwargs["openai_base_url"] = os.environ["OPENAI_BASE_URL"]
    if not kwargs.get("anthropic_base_url") and os.environ.get("ANTHROPIC_BASE_URL"):
        kwargs["anthropic_base_url"] = os.environ["ANTHROPIC_BASE_URL"]

    return AgentConfig(**kwargs)
