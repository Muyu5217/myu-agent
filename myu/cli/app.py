"""TUI main loop."""

from __future__ import annotations

from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings

from ..agent import Agent, run_turn
from ..config import AgentConfig, load_config
from . import commands
from .render import (
    StreamPrinter,
    console,
    render_banner,
    render_error,
    render_info,
    render_tool_call,
)


def _build_session(history_path: Path) -> PromptSession[str]:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    kb = KeyBindings()

    @kb.add("enter")
    def _(event) -> None:  # type: ignore[no-untyped-def]
        buf = event.current_buffer
        if buf.document.is_cursor_at_the_end:
            # Only accept if buffer is non-empty and cursor is at end — otherwise insert a newline.
            if buf.text.strip():
                buf.validate_and_handle()
                return
        buf.insert_text("\n")

    @kb.add("escape", "enter")
    def _(event) -> None:  # type: ignore[no-untyped-def]
        event.current_buffer.validate_and_handle()

    return PromptSession(
        history=FileHistory(str(history_path)),
        multiline=True,
        key_bindings=kb,
    )


def run(config: AgentConfig | None = None, session_id: str | None = None) -> None:
    cfg = config or load_config()

    # Discover project-level skills (./skills relative to where myu was launched).
    project_skill_dirs = [Path.cwd() / "skills"]

    try:
        agent = Agent.bootstrap(cfg, session_id=session_id, project_skill_dirs=project_skill_dirs)
    except Exception as e:  # noqa: BLE001
        render_error(f"failed to start agent: {e}")
        return

    render_banner(agent.provider.name, agent.provider.model, agent.session_id)

    session = _build_session(cfg.history_file)

    while True:
        try:
            text = session.prompt("\nmyu> ")
        except (EOFError, KeyboardInterrupt):
            console.print()
            break

        text = text.strip()
        if not text:
            continue

        if text.startswith("/"):
            if not commands.dispatch(agent, text):
                break
            continue

        _run_user_turn(agent, text)

    agent.memory.close()
    render_info("bye.")


def _run_user_turn(agent: Agent, text: str) -> None:
    printer = StreamPrinter()

    def on_tool(name: str, args: dict, preview: str) -> None:
        printer.flush()
        render_tool_call(name, args, preview)

    try:
        final = run_turn(agent, text, stream_cb=printer, tool_event_cb=on_tool)
    except KeyboardInterrupt:
        printer.flush()
        render_info("[interrupted]")
        return
    except Exception as e:  # noqa: BLE001
        printer.flush()
        render_error(f"{type(e).__name__}: {e}")
        return

    streamed = printer.flush()
    # If the provider didn't stream (e.g. cfg.stream=False), fall back to final rendering.
    if not streamed.strip() and final.strip():
        printer.render_final(final)
