"""Shell execution tools with safety blocklist and timeout."""
from __future__ import annotations
import asyncio
from pathlib import Path
from straw_hats.tools.base import BaseTool, ToolResult
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.tools.shell")

DANGEROUS_COMMANDS = [
    "rm -rf /", "rm -rf /*", "mkfs", "dd if=", ":(){", "fork bomb",
    "sudo rm", "chmod -R 777 /", "> /dev/sda", "mv / ",
]


class ShellExecuteTool(BaseTool):
    name = "shell_exec"
    description = "Run a shell command and return stdout + stderr."
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Shell command to execute"},
            "cwd": {"type": "string", "description": "Working directory (optional)"},
            "timeout": {"type": "integer", "description": "Timeout in seconds (default 30)"},
        },
        "required": ["command"],
    }

    def __init__(self, project_root: Path | None = None) -> None:
        self.project_root = project_root or Path.cwd()

    async def execute(self, **kwargs) -> ToolResult:
        command = kwargs.get("command", "")
        cwd = kwargs.get("cwd", str(self.project_root))
        timeout = kwargs.get("timeout", 30)

        # Safety check
        cmd_lower = command.lower().strip()
        for dangerous in DANGEROUS_COMMANDS:
            if dangerous in cmd_lower:
                return ToolResult(success=False, output="", error=f"Blocked: dangerous command '{dangerous}'")

        try:
            proc = await asyncio.create_subprocess_shell(
                command, cwd=cwd,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                env=None,  # Inherit parent env
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            output = stdout.decode("utf-8", errors="replace")
            err_output = stderr.decode("utf-8", errors="replace")

            # Truncate if too long
            max_chars = 10_000
            if len(output) > max_chars:
                output = output[:max_chars] + f"\n... [truncated, {len(output)} total chars]"

            combined = output + ("\n[STDERR]\n" + err_output if err_output else "")
            return ToolResult(
                success=(proc.returncode == 0), output=combined,
                error=err_output if proc.returncode != 0 else None,
                metadata={"return_code": proc.returncode},
            )
        except asyncio.TimeoutError:
            return ToolResult(success=False, output="", error=f"Command timed out after {timeout}s")
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))


class ShellReadonlyTool(ShellExecuteTool):
    """Read-only shell — blocks modifying commands."""
    name = "shell_readonly"
    description = "Run a read-only shell command (ls, cat, grep, find, etc.)."

    WRITE_COMMANDS = ["rm ", "mv ", "cp ", "mkdir ", "touch ", "chmod ", "chown ",
                      "echo ", "tee ", "sed -i", "truncate", "> ", ">> "]

    async def execute(self, **kwargs) -> ToolResult:
        command = kwargs.get("command", "")
        for wc in self.WRITE_COMMANDS:
            if wc in command.lower():
                return ToolResult(success=False, output="", error="Blocked: write command in readonly mode")
        return await super().execute(**kwargs)
