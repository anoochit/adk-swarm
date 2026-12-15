"""Unit tests for the second-brain LLM Wiki tools."""

import pytest

from swarm.tools.wiki import wiki_list, wiki_read, wiki_search, wiki_write


@pytest.fixture
def temp_wiki(tmp_path, monkeypatch):
    monkeypatch.setenv("SWARM_WIKI_DIR", str(tmp_path))
    return tmp_path


def test_wiki_write_read_and_log(temp_wiki):
    msg = wiki_write(
        "concepts/adk_patterns.md",
        "# ADK Patterns\n\nUse [[librarian]] for knowledge synthesis.\n",
        summary="Added ADK patterns page",
    )
    assert "Successfully wrote" in msg

    content = wiki_read("concepts/adk_patterns.md")
    assert "# ADK Patterns" in content

    log_content = wiki_read("log.md")
    assert "concepts/adk_patterns.md" in log_content
    assert "Added ADK patterns page" in log_content


def test_wiki_list_and_search(temp_wiki):
    wiki_write("entities/coordinator.md", "# Coordinator\n\nDispatches tasks.\n", "Added coordinator")
    wiki_write("concepts/wiki_format.md", "# Wiki Format\n\nUses LLM Wiki.\n", "Added format")

    all_pages = wiki_list()
    assert "entities/coordinator.md" in all_pages
    assert "concepts/wiki_format.md" in all_pages
    assert "log.md" in all_pages

    entity_pages = wiki_list("entities")
    assert entity_pages == ["entities/coordinator.md"]

    results = wiki_search("LLM Wiki")
    assert len(results) == 1
    assert results[0]["path"] == "concepts/wiki_format.md"


def test_wiki_path_traversal_blocked(temp_wiki):
    with pytest.raises(ValueError, match="escapes the wiki directory"):
        wiki_read("../secret.txt")
