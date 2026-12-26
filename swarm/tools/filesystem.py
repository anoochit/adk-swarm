"""Sandboxed workspace filesystem tools for the ADK Agent Swarm."""

import os
from pathlib import Path

_BLOCKED_SEGMENTS = frozenset({".adk", ".git", ".venv", "__pycache__"})
_MAX_READ_LINES = 500


def _get_workspace_root() -> Path:
    """Return the configured workspace root, defaulting to the current working directory."""
    raw = os.environ.get("WORKSPACE_DIR", "").strip()
    return (Path(raw) if raw else Path.cwd()).resolve()


def _is_blocked_path(target: Path, root: Path) -> bool:
    """Return True if any path component relative to root is sensitive or blocked."""
    if target == root:
        return False
    rel_parts = target.relative_to(root).parts
    for part in rel_parts:
        if part in _BLOCKED_SEGMENTS or part == ".env" or part.startswith(".env."):
            return True
    return False


def _resolve_safe_path(relative_path: str) -> Path:
    """Resolve a relative path inside WORKSPACE_DIR, rejecting traversal and sensitive paths."""
    root = _get_workspace_root()
    cleaned = relative_path.strip().lstrip("/\\")
    target = root if cleaned in ("", ".") else (root / cleaned).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"Path '{relative_path}' escapes the workspace directory.")
    if _is_blocked_path(target, root):
        raise ValueError(f"Access to '{relative_path}' is blocked for security reasons.")
    return target


def workspace_list(path: str = ".", max_depth: int = 2) -> str:
    """List files and directories inside the workspace.

    Args:
        path: Relative directory path inside the workspace (default '.').
        max_depth: Maximum directory depth to traverse (1 to 5, default 2).
    """
    try:
        target = _resolve_safe_path(path)
    except ValueError as exc:
        return f"Error: {exc}"

    if not target.exists():
        return f"Error: Path '{path}' not found."
    if not target.is_dir():
        return f"Error: '{path}' is not a directory."

    root = _get_workspace_root()
    depth_limit = max(1, min(max_depth, 5))
    entries: list[str] = []

    def _walk(current: Path, depth: int) -> None:
        if depth > depth_limit:
            return
        try:
            children = sorted(current.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return
        for child in children:
            if _is_blocked_path(child, root):
                continue
            rel = child.relative_to(root).as_posix()
            if child.is_dir():
                entries.append(f"{rel}/")
                _walk(child, depth + 1)
            else:
                entries.append(rel)

    _walk(target, 1)
    if not entries:
        return f"Directory '{path}' is empty."
    return "\n".join(entries)


def workspace_read(path: str, start_line: int = 1, end_line: int | None = None) -> str:
    """Read a text file from the workspace, optionally sliced by 1-based line numbers.

    Args:
        path: Relative file path inside the workspace.
        start_line: 1-based starting line number (default 1).
        end_line: 1-based inclusive ending line number (optional).
    """
    try:
        target = _resolve_safe_path(path)
    except ValueError as exc:
        return f"Error: {exc}"

    if not target.is_file():
        return f"Error: File '{path}' not found."

    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return f"Error: File '{path}' is binary or not valid UTF-8."

    total = len(lines)
    start = max(1, start_line)
    end = total if end_line is None else min(total, end_line)
    if start > total and total > 0:
        return f"Error: start_line {start} exceeds file length ({total} lines)."
    if end < start and total > 0:
        return f"Error: end_line ({end}) is before start_line ({start})."

    if end - start + 1 > _MAX_READ_LINES:
        end = start + _MAX_READ_LINES - 1
        truncated = True
    else:
        truncated = False

    selected = lines[start - 1 : end]
    numbered = [f"{idx}: {line}" for idx, line in enumerate(selected, start=start)]
    if truncated:
        numbered.append(f"... (truncated at {_MAX_READ_LINES} lines; total {total} lines)")
    return "\n".join(numbered)


def workspace_search(query: str, path: str = ".", max_results: int = 30) -> str:
    """Search for a case-insensitive substring across text files in the workspace.

    Args:
        query: Text to search for.
        path: Relative directory or file path to search within (default '.').
        max_results: Maximum number of matching lines to return (default 30).
    """
    if not query:
        return "Error: Search query must not be empty."
    try:
        target = _resolve_safe_path(path)
    except ValueError as exc:
        return f"Error: {exc}"

    if not target.exists():
        return f"Error: Path '{path}' not found."

    root = _get_workspace_root()
    needle = query.lower()
    limit = max(1, min(max_results, 100))
    matches: list[str] = []

    files = [target] if target.is_file() else sorted(target.rglob("*"))
    for file_path in files:
        if not file_path.is_file() or _is_blocked_path(file_path, root):
            continue
        try:
            text = file_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = file_path.relative_to(root).as_posix()
        for line_no, line in enumerate(text.splitlines(), start=1):
            if needle in line.lower():
                matches.append(f"{rel}:{line_no}: {line.strip()}")
                if len(matches) >= limit:
                    return "\n".join(matches)

    if not matches:
        return f"No matches found for '{query}' in '{path}'."
    return "\n".join(matches)


def workspace_write(path: str, content: str, overwrite: bool = True) -> str:
    """Create or update a UTF-8 text file in the workspace.

    Args:
        path: Relative file path inside the workspace.
        content: Full text content to write.
        overwrite: Whether to overwrite an existing file (default True).
    """
    try:
        target = _resolve_safe_path(path)
    except ValueError as exc:
        return f"Error: {exc}"

    if target.exists() and not overwrite:
        return f"Error: File '{path}' already exists and overwrite=False."
    if target.is_dir():
        return f"Error: '{path}' is a directory."

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Wrote '{path}' ({len(content)} chars)."


def workspace_delete(path: str) -> str:
    """Delete a file from the workspace.

    Args:
        path: Relative file path inside the workspace.
    """
    try:
        target = _resolve_safe_path(path)
    except ValueError as exc:
        return f"Error: {exc}"

    if not target.exists():
        return f"Error: File '{path}' not found."
    if target.is_dir():
        return f"Error: '{path}' is a directory; refusing to delete directories."

    target.unlink()
    return f"Deleted '{path}'."
