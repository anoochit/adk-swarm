"""LLM Wiki tools for the ADK Agent Swarm's second-brain knowledge base."""

import os
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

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


def _append_log(path: str, summary: str) -> None:
    """Append a change entry to wiki/log.md."""
    root = _get_wiki_root()
    if path == "log.md":
        return
    log_file = root / "log.md"
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    entry = f"- **{timestamp}** | `{path}` — {summary}\n"
    if not log_file.exists():
        log_file.write_text("# Second-Brain Wiki Log\n\n" + entry, encoding="utf-8")
    else:
        with log_file.open("a", encoding="utf-8") as f:
            f.write(entry)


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
    _append_log(path, summary)
    return f"Successfully wrote wiki page '{path}'."


def wiki_delete(path: str, summary: str = "Removed page") -> str:
    """Delete a Markdown page from the second-brain wiki and log the change.

    Refuses to delete wiki metadata pages (`index.md`, `log.md`, `SCHEMA.md`) or paths
    outside the wiki root. Run `wiki_backlinks` first to find pages still linking here.

    Args:
        path: Relative path inside wiki/ (e.g. 'sources/obsolete.md').
        summary: Short description of the change for wiki/log.md.
    """
    target = _resolve_safe_path(path)
    rel = target.relative_to(_get_wiki_root()).as_posix()
    if rel in _META_FILES:
        raise ValueError(f"Refusing to delete wiki metadata page '{path}'.")
    if not target.is_file():
        return f"Error: Wiki page '{path}' not found."
    target.unlink()
    _append_log(rel, summary)
    return f"Successfully deleted wiki page '{path}'."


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


_WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")
_META_FILES = {"index.md", "log.md", "SCHEMA.md"}


def _parse_frontmatter(text: str) -> dict:
    """Parse lightweight YAML frontmatter from a Markdown page."""
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    try:
        data = yaml.safe_load(parts[1])
        return data if isinstance(data, dict) else {}
    except yaml.YAMLError:
        return {}


def _normalize_link_target(raw_target: str) -> str:
    """Normalize a [[wikilink]] target to a lowercase stem/path without .md."""
    cleaned = raw_target.strip().lstrip("/\\")
    if cleaned.lower().endswith(".md"):
        cleaned = cleaned[:-3]
    return cleaned.lower()


def wiki_search(
    query: str = "",
    tag: str = "",
    folder: str = "",
) -> list[dict[str, str]]:
    """Search the second-brain wiki by keyword, tag, and/or folder with ranked results.

    Args:
        query: Optional case-insensitive search string.
        tag: Optional frontmatter tag to filter by (case-insensitive).
        folder: Optional subfolder (e.g. 'concepts', 'entities') to restrict search.
    """
    root = _get_wiki_root()
    base = _resolve_safe_path(folder) if folder else root
    if not base.is_dir():
        return []

    needle = query.strip().lower()
    tag_needle = tag.strip().lower()
    if not needle and not tag_needle:
        return []

    scored: list[tuple[int, dict[str, str]]] = []
    for md_file in sorted(base.rglob("*.md")):
        if not md_file.is_file():
            continue
        text = md_file.read_text(encoding="utf-8", errors="replace")
        rel_path = md_file.relative_to(root).as_posix()
        meta = _parse_frontmatter(text)
        title = str(meta.get("title", "")).strip()
        raw_tags = meta.get("tags") or []
        tags = [str(t).strip() for t in raw_tags] if isinstance(raw_tags, list) else []

        if tag_needle and not any(t.lower() == tag_needle for t in tags):
            continue

        score = 0
        if needle:
            if needle in title.lower():
                score += 10
            if any(needle in t.lower() for t in tags):
                score += 8
            if needle in rel_path.lower():
                score += 6
            if needle in text.lower():
                score += 2
            if score == 0:
                continue
        else:
            score = 1

        snippet = ""
        if needle:
            for line in text.splitlines():
                if needle in line.lower():
                    snippet = line.strip()[:160]
                    break
        if not snippet:
            snippet = title or rel_path

        scored.append((
            score,
            {
                "path": rel_path,
                "title": title or md_file.stem,
                "tags": ", ".join(tags),
                "snippet": snippet,
            },
        ))

    scored.sort(key=lambda item: (-item[0], item[1]["path"]))
    return [item[1] for item in scored]


def wiki_backlinks(path: str) -> list[str]:
    """Find all wiki pages that link to the given page via [[wikilinks]].

    Args:
        path: Relative path inside wiki/ (e.g. 'entities/9router.md').
    """
    root = _get_wiki_root()
    target = _resolve_safe_path(path)
    rel_target = target.relative_to(root).as_posix() if target.exists() else path.strip().lstrip("/\\")
    target_no_ext = _normalize_link_target(rel_target)
    target_stem = Path(target_no_ext).name

    target_title = ""
    if target.is_file():
        meta = _parse_frontmatter(target.read_text(encoding="utf-8", errors="replace"))
        target_title = str(meta.get("title", "")).strip().lower()

    backlinks: list[str] = []
    for md_file in sorted(root.rglob("*.md")):
        if not md_file.is_file():
            continue
        rel_path = md_file.relative_to(root).as_posix()
        if rel_path == rel_target:
            continue
        text = md_file.read_text(encoding="utf-8", errors="replace")
        for match in _WIKILINK_RE.findall(text):
            norm = _normalize_link_target(match)
            if norm in {target_no_ext, target_stem} or (target_title and norm == target_title):
                backlinks.append(rel_path)
                break
    return backlinks


_TYPE_BY_FOLDER = {
    "entities": "entity",
    "concepts": "concept",
    "sources": "source",
    "syntheses": "synthesis",
}


def wiki_graph() -> dict:
    """Build a node/link graph of all wiki pages from [[wikilinks]] for the dashboard.

    Returns:
        {"nodes": [...], "edges": [{"source", "target"}...], "broken": ["src -> [[link]]"...]}
    """
    root = _get_wiki_root()
    nodes: list[dict] = []
    texts: dict[str, str] = {}
    id_by_norm: dict[str, str] = {}
    id_by_title: dict[str, str] = {}

    for md_file in sorted(root.rglob("*.md")):
        if not md_file.is_file():
            continue
        rel = md_file.relative_to(root).as_posix()
        node_id = rel[:-3] if rel.endswith(".md") else rel
        text = md_file.read_text(encoding="utf-8", errors="replace")
        texts[node_id] = text
        meta = _parse_frontmatter(text)
        raw_tags = meta.get("tags") or []
        tags = [str(t).strip() for t in raw_tags] if isinstance(raw_tags, list) else []
        folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
        nodes.append({
            "id": node_id,
            "path": rel,
            "title": str(meta.get("title") or md_file.stem),
            "type": _TYPE_BY_FOLDER.get(folder, "meta"),
            "tags": tags,
            "updated_at": str(meta.get("updated_at") or ""),
        })
        id_by_norm[_normalize_link_target(rel)] = node_id
        id_by_norm[Path(node_id).name] = node_id
        title = str(meta.get("title") or "").strip().lower()
        if title:
            id_by_title.setdefault(title, node_id)

    edges: list[dict] = []
    seen: set[tuple[str, str]] = set()
    broken: list[str] = []
    for source, text in texts.items():
        for match in _WIKILINK_RE.findall(text):
            norm = _normalize_link_target(match)
            target = (
                id_by_norm.get(norm)
                or id_by_norm.get(Path(norm).name)
                or id_by_title.get(norm)
            )
            if target is None:
                broken.append(f"{source} -> [[{match}]]")
                continue
            if target == source:
                continue
            key = (source, target)
            if key not in seen:
                seen.add(key)
                edges.append({"source": source, "target": target})
    return {"nodes": nodes, "edges": edges, "broken": broken}


def wiki_lint() -> dict[str, list[str]]:
    """Audit the second-brain wiki for missing frontmatter, unindexed pages, and broken [[wikilinks]]."""
    root = _get_wiki_root()
    all_pages = [p for p in sorted(root.rglob("*.md")) if p.is_file()]
    known_targets: set[str] = set()
    for p in all_pages:
        rel = p.relative_to(root).as_posix()
        no_ext = _normalize_link_target(rel)
        known_targets.add(no_ext)
        known_targets.add(Path(no_ext).name)
        meta = _parse_frontmatter(p.read_text(encoding="utf-8", errors="replace"))
        title = str(meta.get("title", "")).strip().lower()
        if title:
            known_targets.add(title)

    index_file = root / "index.md"
    index_text = index_file.read_text(encoding="utf-8", errors="replace") if index_file.is_file() else ""
    index_links = {_normalize_link_target(m) for m in _WIKILINK_RE.findall(index_text)}

    missing_frontmatter: list[str] = []
    unindexed_pages: list[str] = []
    broken_wikilinks: list[str] = []

    for p in all_pages:
        rel = p.relative_to(root).as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")
        if rel not in _META_FILES:
            if not _parse_frontmatter(text):
                missing_frontmatter.append(rel)
            no_ext = _normalize_link_target(rel)
            if no_ext not in index_links and Path(no_ext).name not in index_links and rel not in index_text:
                unindexed_pages.append(rel)

        for match in _WIKILINK_RE.findall(text):
            norm = _normalize_link_target(match)
            if norm not in known_targets:
                broken_wikilinks.append(f"{rel} -> [[{match}]]")

    return {
        "missing_frontmatter": missing_frontmatter,
        "unindexed_pages": unindexed_pages,
        "broken_wikilinks": broken_wikilinks,
    }
