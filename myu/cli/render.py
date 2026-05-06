"""Streaming + tool-event rendering via `rich`."""

from __future__ import annotations

import json
from typing import Any

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

console = Console()


class StreamPrinter:
    """Prints a model's streaming output inline, then re-renders as Markdown at flush."""

    def __init__(self) -> None:
        self._buffer: list[str] = []
        self._any_output = False

    def __call__(self, chunk: str) -> None:
        self._buffer.append(chunk)
        self._any_output = True
        console.print(chunk, end="", highlight=False, markup=False)

    def flush(self) -> str:
        text = "".join(self._buffer)
        self._buffer.clear()
        if self._any_output:
            console.print()  # terminate the streamed line
            self._any_output = False
        return text

    def render_final(self, text: str) -> None:
        """Re-render the accumulated text as Markdown for prettier display."""
        if text.strip():
            console.print(Markdown(text))


def render_tool_call(name: str, args: dict[str, Any], result_preview: str) -> None:
    arg_str = json.dumps(args, ensure_ascii=False)
    if len(arg_str) > 160:
        arg_str = arg_str[:160] + "…"
    header = Text(f"⚙ {name}  ", style="bold cyan")
    header.append(arg_str, style="dim")
    body = result_preview.strip() or "(empty)"
    console.print(Panel.fit(body, title=header, border_style="cyan", title_align="left"))


def render_error(msg: str) -> None:
    console.print(f"[bold red]error:[/bold red] {msg}")


def render_info(msg: str) -> None:
    console.print(f"[dim]{msg}[/dim]")


def render_banner(provider_name: str, model: str, session_id: str) -> None:
    banner = Text("Myu Agent", style="bold magenta")
    banner.append(f"  provider={provider_name} model={model} session={session_id}", style="dim")
    console.print(banner)
    console.print("[dim]type '/help' for commands, Esc-Enter to submit multiline, /q to quit.[/dim]")
