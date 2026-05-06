"""Tests for Phase 4.2 — Shell Execution Tool."""
import asyncio
import pytest
from straw_hats.tools.shell import ShellExecuteTool, ShellReadonlyTool


def _run(coro):
    return asyncio.run(coro)


def test_shell_exec_simple():
    tool = ShellExecuteTool()
    result = _run(tool.execute(command="python --version"))
    assert result.success is True
    assert "Python" in result.output or "Python" in (result.error or "")


def test_shell_exec_ls():
    tool = ShellExecuteTool()
    result = _run(tool.execute(command="dir" if __import__("os").name == "nt" else "ls"))
    assert result.success is True
    assert len(result.output) > 0


def test_shell_dangerous_blocked():
    tool = ShellExecuteTool()
    result = _run(tool.execute(command="rm -rf /"))
    assert result.success is False
    assert "Blocked" in (result.error or "")


def test_shell_dangerous_blocked_mkfs():
    tool = ShellExecuteTool()
    result = _run(tool.execute(command="mkfs.ext4 /dev/sda1"))
    assert result.success is False
    assert "Blocked" in (result.error or "")


def test_shell_timeout():
    tool = ShellExecuteTool()
    # Use a command that sleeps — will timeout at 1s
    cmd = "ping -n 10 127.0.0.1" if __import__("os").name == "nt" else "sleep 10"
    result = _run(tool.execute(command=cmd, timeout=1))
    assert result.success is False
    assert "timed out" in (result.error or "").lower()


def test_readonly_blocks_write():
    tool = ShellReadonlyTool()
    result = _run(tool.execute(command="rm somefile.txt"))
    assert result.success is False
    assert "readonly" in (result.error or "").lower()


def test_readonly_allows_read():
    tool = ShellReadonlyTool()
    result = _run(tool.execute(command="python --version"))
    assert result.success is True
