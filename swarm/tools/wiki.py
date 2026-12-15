"""LLM Wiki tools for the ADK Agent Swarm's second-brain knowledge base."""

import os
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_WIKI_DIR = Path(__file__).resolve().parent.parent.parent / "wiki"


def _get_wiki_root() -> Path:
    """Return the configured wiki root directory, creating it if needed."""
    root = Path(os.environ.get("SWARM_WIKI_DIR", str(DEFAULT_WIKI_DIR))).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _resolve_safe_path(relative_path: str) -> Path:
    """Resolve a relative path inside the wiki root, rejecting path traversal."""
    root = _get_wiki_root()
    cleaned = relative_path.strip().lstrip("/\\")
    target = (root / cleaned).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"Path '{relative_path}' escapes the wiki directory.")
    return target


def wiki_read(path: str) -> str:
    """Read a Markdown page from the second-brain wiki.

    Args:
        path: Relative path inside wiki/ (e.g. 'index.md', 'concepts/adk.md').
    """
    target = _resolve_safe_path(path)
    if not target.is_file():
        return f"Error: Wiki page '{path}' not found."
    return target.read_text(encoding="utf-8")


def wiki_write(path: str, content: str, summary: str = "Updated page") -> str:
    """Create or update a Markdown page in the second-brain wiki and log the change.

    Args:
        path: Relative path inside wiki/ (e.g. 'concepts/adk_patterns.md').
        content: Full Markdown content to write.
        summary: Short description of the change for wiki/log.md.
    """
    target = _resolve_safe_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")

    root = _get_wiki_root()
    if target != root / "log.md":
        log_file = root / "log.md"
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        entry = f"- **{timestamp}** | `{path}` — {summary}\n"
        if not log_file.exists():
            log_file.write_text("# Second-Brain Wiki Log\n\n" + entry, encoding="utf-8")
        else:
            with log_file.open("a", encoding="utf-8") as f:
                f.write(entry)

    return f"Successfully wrote wiki page '{path}'."


def wiki_list(folder: str = "") -> list[str]:
    """List Markdown pages in the second-brain wiki.

    Args:
        folder: Optional subfolder (e.g. 'concepts', 'entities'). Empty lists all pages.
    """
    root = _get_wiki_root()
    base = _resolve_safe_path(folder) if folder else root
    if not base.is_dir():
        return []
    return sorted(
        p.relative_to(root).as_posix()
        for p in base.rglob("*.md")
        if p.is_file()
    )


def wiki_search(query: str) -> list[dict[str, str]]:
    """Search for a keyword or phrase across all Markdown pages in the wiki.

    Args:
        query: Case-insensitive search string.
    """
    root = _get_wiki_root()
    needle = query.strip().lower()
    if not needle:
        return []

    results: list[dict[str, str]] = []
    for md_file in sorted(root.rglob("*.md")):
        if not md_file.is_file():
            continue
        text = md_file.read_text(encoding="utf-8", errors="replace")
        rel_path = md_file.relative_to(root).as_posix()
        if needle in rel_path.lower() or needle in text.lower():
            snippet = ""
            for line in text.splitlines():
                if needle in line.lower():
                    snippet = line.strip()[:160]
                    break
            results.append({"path": rel_path, "snippet": snippet or rel_path})
    return results
