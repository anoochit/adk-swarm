"""Tests for the sandboxed workspace filesystem tools."""

from pathlib import Path

from swarm.tools.filesystem import (
    _get_workspace_root,
    workspace_delete,
    workspace_list,
    workspace_read,
    workspace_search,
    workspace_write,
)


def test_default_workspace_uses_cwd(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("WORKSPACE_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    assert _get_workspace_root() == tmp_path.resolve()


def test_write_read_list_search_delete(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("WORKSPACE_DIR", str(tmp_path))

    write_res = workspace_write("notes/hello.txt", "line one\nline two\nhello world")
    assert "Wrote 'notes/hello.txt'" in write_res

    # overwrite=False should refuse
    no_overwrite = workspace_write("notes/hello.txt", "new", overwrite=False)
    assert "already exists" in no_overwrite

    listed = workspace_list(".", max_depth=3)
    assert "notes/" in listed
    assert "notes/hello.txt" in listed

    read_res = workspace_read("notes/hello.txt", start_line=2, end_line=3)
    assert "2: line two" in read_res
    assert "3: hello world" in read_res
    assert "1: line one" not in read_res

    search_res = workspace_search("HELLO")
    assert "notes/hello.txt:3: hello world" in search_res

    del_res = workspace_delete("notes/hello.txt")
    assert "Deleted 'notes/hello.txt'" in del_res
    assert "not found" in workspace_read("notes/hello.txt")


def test_blocks_path_traversal_and_sensitive_files(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("WORKSPACE_DIR", str(tmp_path))
    (tmp_path / ".env").write_text("SECRET=123", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("[core]", encoding="utf-8")

    assert "escapes the workspace" in workspace_read("../outside.txt")
    assert "escapes the workspace" in workspace_write("../outside.txt", "bad")
    assert "blocked" in workspace_read(".env")
    assert "blocked" in workspace_read(".git/config")
    assert "blocked" in workspace_write(".env.local", "SECRET=456")

    listed = workspace_list(".")
    assert ".env" not in listed
    assert ".git" not in listed
