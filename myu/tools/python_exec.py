"""`python_exec` — run a short Python snippet in an isolated subprocess."""

from __future__ import annotations

import subprocess
import sys
from typing import Any

from .registry import ToolContext, register

SCHEMA = {
    "name": "python_exec",
    "description": "Execute a short Python 3 snippet in a fresh subprocess and return stdout+stderr. State is NOT preserved across calls. Good for quick calculations or one-off transformations.",
    "parameters": {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python source to run."},
            "timeout": {"type": "number", "default": 15},
        },
        "required": ["code"],
    },
}


def _handle(args: dict[str, Any], ctx: ToolContext) -> str:
    code = args["code"]
    timeout = float(args.get("timeout", 15))
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=ctx.cwd,
        )
    except subprocess.TimeoutExpired:
        return f"[timeout after {timeout}s]"
    out = (proc.stdout or "") + (proc.stderr or "")
    prefix = f"[exit {proc.returncode}]\n" if proc.returncode != 0 else ""
    return prefix + out if out else prefix + "(no output)"


register("python_exec", SCHEMA, _handle)
