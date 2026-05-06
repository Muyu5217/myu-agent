# Myu Agent

A lightweight, hackable, self-hosted AI agent. Inspired by [Hermes Agent](https://github.com/NousResearch/hermes-agent) — same core ideas (multi-provider LLM, pluggable tools, SQLite memory, on-demand skills), about one-tenth the code.

## Install

```bash
cd myu-agent
pip install -e .
cp .env.example .env            # put your API key(s) here
```

## Run

```bash
python -m myu
# or just:
myu
```

First launch creates `~/.myu/` with `state.db`, `history`, and an empty `skills/` dir.

## Features

- **Multi-provider LLM**: OpenAI and Anthropic, with a `provider: auto` mode.
- **10 built-in tools**: `terminal`, `file_read`, `file_write`, `file_list`, `web_fetch`, `web_search`, `python_exec`, `memory_add`, `memory_search`, `skill_list`, `skill_view`.
- **SQLite memory**: every message is persisted; cross-session long-term memories with search.
- **Skill system**: Markdown files with YAML frontmatter in `~/.myu/skills/<name>/SKILL.md` or `./skills/<name>/SKILL.md`. The LLM sees only names+descriptions until it calls `skill_view` — progressive disclosure keeps prompts small.
- **TUI**: `prompt_toolkit` + `rich` with slash commands (`/help`, `/model`, `/tools`, `/skills`, `/memory`, `/sessions`, `/new`, `/clear`, `/q`).

## Config

Layered: CLI args ← `./config.yaml` ← `~/.myu/config.yaml` ← defaults. See `config.example.yaml`.

## Architecture

```
myu/
├── agent/        # Agent class + tool-use loop
├── providers/    # OpenAI / Anthropic adapters, Provider protocol
├── tools/        # Registry + built-in tools (one per file)
├── memory/       # SQLite store (sessions / messages / memories)
├── skills/       # Frontmatter + Markdown skill loader
└── cli/          # prompt_toolkit TUI and slash commands
```

Copied from Hermes: OpenAI SDK as the universal wire format with a per-provider `api_mode`, a `ToolRegistry` singleton, frozen memory snapshot for prompt-cache friendliness, two-tier skill disclosure.

Left out on purpose: messaging-platform gateway, RL training, serverless terminals, MCP server, voice, self-evolving skills.

## License

MIT
