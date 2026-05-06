"""Slash commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..tools import REGISTRY as TOOL_REGISTRY
from .render import console, render_error, render_info

if TYPE_CHECKING:
    from ..agent import Agent


HELP = """
available commands:
  /help                    show this help
  /model <name>            switch model (current session keeps history)
  /tools                   list registered tools
  /skills                  list loaded skills
  /skills reload           rescan skill directories
  /memory [query]          search or list long-term memories
  /sessions                list recent sessions
  /sessions <id>           resume a session
  /new                     start a fresh session
  /clear                   clear in-memory messages (DB keeps history)
  /q, /quit, /exit         exit
""".strip()


def dispatch(agent: "Agent", line: str) -> bool:
    """Return True if the caller should keep looping, False to exit."""
    parts = line.strip().split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd in ("/q", "/quit", "/exit"):
        return False

    if cmd == "/help":
        console.print(HELP)
    elif cmd == "/model":
        _cmd_model(agent, arg)
    elif cmd == "/tools":
        _cmd_tools()
    elif cmd == "/skills":
        _cmd_skills(agent, arg)
    elif cmd == "/memory":
        _cmd_memory(agent, arg)
    elif cmd == "/sessions":
        _cmd_sessions(agent, arg)
    elif cmd == "/new":
        agent.reset_session()
        render_info(f"started new session {agent.session_id}")
    elif cmd == "/clear":
        agent.messages = []
        render_info("cleared in-memory messages (database history preserved)")
    else:
        render_error(f"unknown command: {cmd} (try /help)")

    return True


def _cmd_model(agent: "Agent", arg: str) -> None:
    if not arg:
        render_info(f"current model: {agent.provider.model} (provider={agent.provider.name})")
        return
    agent.provider.model = arg
    render_info(f"switched model to {arg}")


def _cmd_tools() -> None:
    names = TOOL_REGISTRY.names()
    console.print("[bold]registered tools:[/bold]")
    for name in names:
        entry = TOOL_REGISTRY._tools[name]  # type: ignore[attr-defined]  # intentional peek
        desc = entry.schema.get("description", "")
        console.print(f"  [cyan]{name}[/cyan]  [dim]{desc}[/dim]")


def _cmd_skills(agent: "Agent", arg: str) -> None:
    if arg.strip() == "reload":
        agent.refresh_skills()
        render_info("skills reloaded")

    skills = agent.skills.all()
    if not skills:
        render_info("no skills installed (drop SKILL.md files in ~/.myu/skills/<name>/)")
        return
    console.print("[bold]loaded skills:[/bold]")
    for s in skills:
        console.print(f"  [magenta]{s.name}[/magenta]  [dim]{s.description}[/dim]")


def _cmd_memory(agent: "Agent", arg: str) -> None:
    if arg.strip():
        rows = agent.memory.search_memories(arg.strip(), limit=20)
        title = f"search '{arg.strip()}'"
    else:
        rows = agent.memory.recent_memories(limit=20)
        title = "recent memories"
    if not rows:
        render_info("(no memories)")
        return
    console.print(f"[bold]{title}[/bold]")
    for m in rows:
        tag_part = f" [{', '.join(m.tags)}]" if m.tags else ""
        console.print(f"  #{m.id}{tag_part} {m.content}")


def _cmd_sessions(agent: "Agent", arg: str) -> None:
    if arg.strip():
        if agent.switch_session(arg.strip()):
            render_info(f"resumed session {arg.strip()} ({len(agent.messages)} messages)")
        else:
            render_error(f"no such session: {arg.strip()}")
        return

    sessions = agent.memory.list_sessions(limit=20)
    if not sessions:
        render_info("(no sessions)")
        return
    console.print("[bold]recent sessions:[/bold]")
    for s in sessions:
        marker = " *" if s.id == agent.session_id else "  "
        console.print(f"{marker}[green]{s.id}[/green] {s.title or '(untitled)'}  [dim]model={s.model}[/dim]")
