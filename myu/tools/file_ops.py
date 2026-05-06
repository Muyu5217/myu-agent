"""`file_read`, `file_write`, `file_list` — basic filesystem tools."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from .registry import ToolContext, register

MAX_READ_LINES = 4000
IGNORE_DIR_NAMES = {".git", "node_modules", ".venv", "venv", "__pycache__", ".mypy_cache", "dist", "build"}


# ---- file_read -------------------------------------------------------------

READ_SCHEMA = {
    "name": "file_read",
    "description": "Read a text file. Returns numbered lines. Up to 4000 lines per call; use offset/limit to paginate large files.",
    "parameters": {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Absolute or relative path."},
            "offset": {"type": "integer", "description": "1-based starting line (default 1).", "default": 1},
            "limit": {"type": "integer", "description": "Max lines to return (default 500, max 4000).", "default": 500},
        },
        "required": ["path"],
    },
}


def _read(args: dict[str, Any], ctx: ToolContext) -> str:
    path = _resolve(args["path"], ctx)
    if not path.exists():
        return f"[error] file not found: {path}"
    if not path.is_file():
        return f"[error] not a regular file: {path}"
    offset = max(1, int(args.get("offset", 1)))
    limit = min(MAX_READ_LINES, max(1, int(args.get("limit", 500))))

    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except Exception as e:  # noqa: BLE001
        return f"[error] {type(e).__name__}: {e}"

    end = min(len(lines), offset - 1 + limit)
    chunk = lines[offset - 1 : end]
    numbered = [f"{i + offset:>5}\t{line.rstrip()}" for i, line in enumerate(chunk)]
    total = len(lines)
    header = f"--- {path} (lines {offset}-{offset - 1 + len(chunk)} of {total}) ---\n"
    return header + "\n".join(numbered)


register("file_read", READ_SCHEMA, _read)


# ---- file_write ------------------------------------------------------------

WRITE_SCHEMA = {
    "name": "file_write",
    "description": "Write text content to a file, creating parent directories if needed. Overwrites existing files. Use for new files or full rewrites — prefer terminal+sed for targeted edits.",
    "parameters": {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["path", "content"],
    },
}


def _write(args: dict[str, Any], ctx: ToolContext) -> str:
    path = _resolve(args["path"], ctx)
    content = args["content"]
    path.parent.mkdir(parents=True, exist_ok=True)

    # Atomic write: tmp in same dir + rename.
    fd, tmp_path = tempfile.mkstemp(prefix=".myu-write-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp_path, path)
    except Exception as e:  # noqa: BLE001
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        return f"[error] {type(e).__name__}: {e}"
    return f"[ok] wrote {len(content)} bytes to {path}"


register("file_write", WRITE_SCHEMA, _write)


# ---- file_list -------------------------------------------------------------

LIST_SCHEMA = {
    "name": "file_list",
    "description": "List the contents of a directory. Skips common junk dirs (.git, node_modules, etc.). Not recursive by default.",
    "parameters": {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Directory path (default '.').", "default": "."},
            "recursive": {"type": "boolean", "description": "Recurse into subdirectories.", "default": False},
            "max_entries": {"type": "integer", "default": 500},
        },
        "required": [],
    },
}


def _list(args: dict[str, Any], ctx: ToolContext) -> str:
    path = _resolve(args.get("path", "."), ctx)
    if not path.exists():
        return f"[error] not found: {path}"
    if not path.is_dir():
        return f"[error] not a directory: {path}"
    recursive = bool(args.get("recursive", False))
    cap = int(args.get("max_entries", 500))

    entries: list[str] = []
    if recursive:
        for root, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIR_NAMES]
            rel = Path(root).relative_to(path)
            for d in dirs:
                entries.append(str(rel / d) + "/")
            for fname in files:
                entries.append(str(rel / fname))
            if len(entries) >= cap:
                break
    else:
        for child in sorted(path.iterdir()):
            if child.is_dir() and child.name in IGNORE_DIR_NAMES:
                continue
            entries.append(child.name + ("/" if child.is_dir() else ""))

    entries = entries[:cap]
    body = "\n".join(entries) if entries else "(empty)"
    return f"--- {path} ---\n{body}"


register("file_list", LIST_SCHEMA, _list)


# ---- helpers ---------------------------------------------------------------


def _resolve(p: str, ctx: ToolContext) -> Path:
    path = Path(p).expanduser()
    if not path.is_absolute() and ctx.cwd:
        path = Path(ctx.cwd) / path
    return path
