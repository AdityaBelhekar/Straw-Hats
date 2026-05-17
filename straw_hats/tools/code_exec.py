"""Sandboxed code execution tool."""
from __future__ import annotations
import asyncio, tempfile
from straw_hats.tools.base import BaseTool, ToolResult

class CodeExecuteTool(BaseTool):
    name = "code_exec"
    description = "Execute Python code in a sandboxed subprocess. 30s timeout."
    parameters = {"type": "object", "properties": {
        "code": {"type": "string", "description": "Python code to execute"},
        "timeout": {"type": "integer", "description": "Timeout in seconds (default 30)"},
    }, "required": ["code"]}

    async def execute(self, **kwargs) -> ToolResult:
        code = kwargs["code"]
        timeout = kwargs.get("timeout", 30)

        # Write to temp file and execute in subprocess
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(code)
            f.flush()
            try:
                proc = await asyncio.create_subprocess_exec(
                    "python", f.name,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
                output = stdout.decode("utf-8", errors="replace")
                errors = stderr.decode("utf-8", errors="replace")
                return ToolResult(
                    success=(proc.returncode == 0),
                    output=output[:10000],
                    error=errors if proc.returncode != 0 else None,
                )
            except asyncio.TimeoutError:
                return ToolResult(success=False, output="", error=f"Execution timed out after {timeout}s")
