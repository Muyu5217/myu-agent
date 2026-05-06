"""Entry point: `python -m myu` or the `myu` console script."""

from __future__ import annotations

import click

from .cli import run
from .config import load_config


@click.command()
@click.option("--session", "session_id", default=None, help="Resume a specific session ID.")
@click.option("--provider", default=None, help="Override provider (auto, openai, anthropic).")
@click.option("--model", default=None, help="Override model name.")
@click.option("--no-stream", is_flag=True, help="Disable streaming output.")
def main(session_id: str | None, provider: str | None, model: str | None, no_stream: bool) -> None:
    """Start the Myu Agent TUI."""
    cfg = load_config()
    if provider:
        cfg.provider = provider
    if model:
        cfg.model = model
    if no_stream:
        cfg.stream = False
    run(cfg, session_id=session_id)


if __name__ == "__main__":
    main()
