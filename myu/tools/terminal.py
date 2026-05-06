"""`terminal` — run a shell command and return the combined stdout/stderr."""

from __future__ import annotations

import subprocess
from typing import Any

from .registry import ToolContext, register

SCHEMA = {
    "name": "terminal",
    "description": "Run a shell command in bash. Returns combined stdout+stderr with the exit code. Use for inspecting the system, running tests, git, etc. Avoid long-running or interactive commands.",
    "parameters": {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "The shell command to execute."},
            "timeout": {"type": "number", "description": "Timeout in seconds (default 30).", "default": 30},
            "cwd": {"type": "string", "description": "Working directory. Defaults to the session cwd."},
        },
        "required": ["command"],
    },
}


def _handle(args: dict[str, Any], ctx: ToolContext) -> str:
    command = args["command"]
    timeout = float(args.get("timeout", 30))
    cwd = args.get("cwd") or ctx.cwd

    try:
        proc = subprocess.run(
            ["bash", "-lc", command],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"[timeout after {timeout}s]"

    out = (proc.stdout or "") + (proc.stderr or "")
    prefix = f"[exit {proc.returncode}]\n" if proc.returncode != 0 else ""
    return prefix + out if out else prefix + "(no output)"


register("terminal", SCHEMA, _handle)
