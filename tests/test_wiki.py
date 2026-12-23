"""Unit tests for the second-brain wiki tools."""

from pathlib import Path

import pytest

from swarm.tools.wiki import (
    wiki_backlinks,
    wiki_delete,
    wiki_lint,
    wiki_list,
    wiki_read,
    wiki_search,
    wiki_write,
)


@pytest.fixture()
def temp_wiki(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point SWARM_WIKI_DIR to an isolated temporary directory."""
    monkeypatch.setenv("SWARM_WIKI_DIR", str(tmp_path))
    return tmp_path


def test_wiki_write_read_list_and_log(temp_wiki: Path) -> None:
    res = wiki_write(
        "concepts/adk.md",
        "---\ntitle: Google ADK\ntags: [adk, framework]\n---\n\nDetails about [[entities/litellm]].\n",
        summary="Created ADK concept page",
    )
    assert "Successfully wrote" in res
    assert "Google ADK" in wiki_read("concepts/adk.md")
    assert "concepts/adk.md" in wiki_list("concepts")
    assert "Created ADK concept page" in wiki_read("log.md")


def test_wiki_search_ranking_and_tag_filter(temp_wiki: Path) -> None:
    wiki_write(
        "entities/alpha.md",
        "---\ntitle: Alpha Service\ntags: [proxy, routing]\n---\n\nBody text.\n",
    )
    wiki_write(
        "concepts/beta.md",
        "---\ntitle: Beta Concept\ntags: [general]\n---\n\nMentions Alpha Service in body.\n",
    )

    results = wiki_search("Alpha Service")
    assert len(results) == 2
    assert results[0]["path"] == "entities/alpha.md"

    tag_results = wiki_search("", tag="proxy")
    assert [r["path"] for r in tag_results] == ["entities/alpha.md"]

    folder_results = wiki_search("Alpha", folder="concepts")
    assert [r["path"] for r in folder_results] == ["concepts/beta.md"]


def test_wiki_backlinks(temp_wiki: Path) -> None:
    wiki_write(
        "entities/9router.md",
        "---\ntitle: 9Router\ntags: [proxy]\n---\n\nLLM proxy.\n",
    )
    wiki_write(
        "concepts/routing.md",
        "---\ntitle: Routing\ntags: [architecture]\n---\n\nUses [[entities/9router|9Router]].\n",
    )
    wiki_write(
        "sources/notes.md",
        "---\ntitle: Notes\ntags: [notes]\n---\n\nUnrelated page.\n",
    )

    assert wiki_backlinks("entities/9router.md") == ["concepts/routing.md"]


def test_wiki_delete(temp_wiki: Path) -> None:
    wiki_write("sources/obsolete.md", "# Obsolete\n", "Added obsolete page")
    msg = wiki_delete("sources/obsolete.md", "Removed obsolete page")
    assert "Successfully deleted" in msg
    assert not (temp_wiki / "sources/obsolete.md").exists()
    assert "Removed obsolete page" in (temp_wiki / "log.md").read_text()
    # missing page is a soft error; metadata pages are refused
    assert "not found" in wiki_delete("sources/missing.md")
    with pytest.raises(ValueError):
        wiki_delete("index.md")


def test_wiki_lint(temp_wiki: Path) -> None:
    wiki_write("index.md", "# Index\n- [[entities/valid]]\n")
    wiki_write(
        "entities/valid.md",
        "---\ntitle: Valid\ntags: [ok]\n---\n\nLinks to [[entities/missing_page]].\n",
    )
    wiki_write("concepts/orphan.md", "No frontmatter and not in index.\n")

    report = wiki_lint()
    assert "concepts/orphan.md" in report["missing_frontmatter"]
    assert "concepts/orphan.md" in report["unindexed_pages"]
    assert "entities/valid.md -> [[entities/missing_page]]" in report["broken_wikilinks"]
