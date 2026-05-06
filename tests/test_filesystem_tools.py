"""Tests for Phase 4.3 — Filesystem Tools."""
import asyncio
import os
import pytest
from pathlib import Path
from straw_hats.tools.filesystem import (
    FileReadTool, FileWriteTool, FileEditTool, FileListTool,
    _load_shipignore, _is_ignored,
)


def _run(coro):
    return asyncio.run(coro)


@pytest.fixture
def project_dir(tmp_path):
    """Create a minimal project directory for testing."""
    # Create some files
    (tmp_path / "hello.txt").write_text("Hello, Crew!", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "nested.txt").write_text("nested content", encoding="utf-8")
    return tmp_path


@pytest.fixture
def project_with_ignore(tmp_path):
    """Project with a .shipignore file."""
    (tmp_path / ".shipignore").write_text("secret.txt\n*.log\n", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("top secret", encoding="utf-8")
    (tmp_path / "app.log").write_text("log data", encoding="utf-8")
    (tmp_path / "readme.md").write_text("# Readme", encoding="utf-8")
    return tmp_path


def test_file_read(project_dir):
    tool = FileReadTool(project_dir)
    result = _run(tool.execute(path="hello.txt"))
    assert result.success is True
    assert result.output == "Hello, Crew!"


def test_file_read_not_found(project_dir):
    tool = FileReadTool(project_dir)
    result = _run(tool.execute(path="nonexistent.txt"))
    assert result.success is False
    assert "not found" in result.error.lower()


def test_file_read_shipignore(project_with_ignore):
    tool = FileReadTool(project_with_ignore)
    result = _run(tool.execute(path="secret.txt"))
    assert result.success is False
    assert "shipignore" in result.error.lower()


def test_file_write(project_dir):
    tool = FileWriteTool(project_dir)
    result = _run(tool.execute(path="new_file.txt", content="new content"))
    assert result.success is True
    assert (project_dir / "new_file.txt").read_text() == "new content"


def test_file_write_creates_parents(project_dir):
    tool = FileWriteTool(project_dir)
    result = _run(tool.execute(path="a/b/c/deep.txt", content="deep"))
    assert result.success is True
    assert (project_dir / "a" / "b" / "c" / "deep.txt").read_text() == "deep"


def test_file_write_checkpoint_called(project_dir):
    calls = []
    tool = FileWriteTool(project_dir, checkpoint_fn=lambda label: calls.append(label))
    _run(tool.execute(path="cp_test.txt", content="test"))
    assert len(calls) == 1
    assert "cp_test.txt" in calls[0]


def test_file_edit(project_dir):
    tool = FileEditTool(project_dir)
    result = _run(tool.execute(path="hello.txt", old_text="Crew", new_text="World"))
    assert result.success is True
    assert (project_dir / "hello.txt").read_text() == "Hello, World!"


def test_file_edit_not_found_text(project_dir):
    tool = FileEditTool(project_dir)
    result = _run(tool.execute(path="hello.txt", old_text="MISSING", new_text="X"))
    assert result.success is False
    assert "not found" in result.error.lower()


def test_file_list(project_dir):
    tool = FileListTool(project_dir)
    result = _run(tool.execute())
    assert result.success is True
    assert "hello.txt" in result.output
    assert "sub/" in result.output


def test_file_list_respects_shipignore(project_with_ignore):
    tool = FileListTool(project_with_ignore)
    result = _run(tool.execute())
    assert result.success is True
    assert "readme.md" in result.output
    assert "secret.txt" not in result.output


def test_load_shipignore(project_with_ignore):
    patterns = _load_shipignore(project_with_ignore)
    assert "secret.txt" in patterns
    assert "*.log" in patterns


def test_is_ignored(project_with_ignore):
    patterns = _load_shipignore(project_with_ignore)
    assert _is_ignored(project_with_ignore / "secret.txt", patterns, project_with_ignore) is True
    assert _is_ignored(project_with_ignore / "readme.md", patterns, project_with_ignore) is False
