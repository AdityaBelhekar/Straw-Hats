"""Filesystem tools — read, write, edit, list, search files."""
from __future__ import annotations
from pathlib import Path
import fnmatch
from straw_hats.tools.base import BaseTool, ToolResult
from straw_hats.core.agent import AgentRole
from straw_hats.features.manifest import CargoManifest, ManifestEntry
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.tools.filesystem")


def _load_shipignore(project_root: Path) -> list[str]:
    ignore_file = project_root / ".shipignore"
    if ignore_file.exists():
        return [line.strip() for line in ignore_file.read_text().splitlines() if line.strip() and not line.startswith("#")]
    return []


def _is_ignored(path: Path, patterns: list[str], root: Path) -> bool:
    rel = str(path.relative_to(root))
    return any(fnmatch.fnmatch(rel, p) for p in patterns)


class FileReadTool(BaseTool):
    name = "file_read"
    description = "Read file contents. Max 500KB."
    parameters = {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}

    def __init__(self, project_root: Path) -> None:
        self.root = project_root
        self.ignore = _load_shipignore(project_root)

    async def execute(self, **kwargs) -> ToolResult:
        path = self.root / kwargs["path"]
        if not path.exists():
            return ToolResult(success=False, output="", error=f"File not found: {kwargs['path']}")
        if _is_ignored(path, self.ignore, self.root):
            return ToolResult(success=False, output="", error="File is in .shipignore")
        if path.stat().st_size > 500_000:
            return ToolResult(success=False, output="", error="File exceeds 500KB limit")
        content = path.read_text(encoding="utf-8", errors="replace")
        return ToolResult(success=True, output=content)


class FileWriteTool(BaseTool):
    name = "file_write"
    description = "Write content to a file. Creates parent dirs if needed."
    parameters = {"type": "object", "properties": {
        "path": {"type": "string"}, "content": {"type": "string"},
        "summary": {"type": "string", "description": "1-line summary of what you did"},
        "reasoning": {"type": "string", "description": "Why you did it"},
    }, "required": ["path", "content", "summary", "reasoning"]}

    def __init__(self, project_root: Path, checkpoint_fn=None, manifest: CargoManifest | None = None, agent_role: AgentRole | None = None) -> None:
        self.root = project_root
        self.checkpoint_fn = checkpoint_fn  # Callable to create checkpoint before write
        self.manifest = manifest
        self.agent_role = agent_role

    async def execute(self, **kwargs) -> ToolResult:
        path = self.root / kwargs["path"]
        if not str(path.resolve()).startswith(str(self.root.resolve())):
            return ToolResult(success=False, output="", error="Path outside project root")
        if self.checkpoint_fn:
            self.checkpoint_fn(f"Before writing {kwargs['path']}")
        path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not path.exists()
        path.write_text(kwargs["content"], encoding="utf-8")
        
        if self.manifest and self.agent_role:
            self.manifest.record(ManifestEntry(
                file_path=kwargs["path"],
                agent=self.agent_role,
                action="created" if is_new else "modified",
                summary=kwargs["summary"],
                reasoning=kwargs["reasoning"]
            ))
            
        return ToolResult(success=True, output=f"Written: {kwargs['path']}")


class FileEditTool(BaseTool):
    name = "file_edit"
    description = "Find and replace text in a file."
    parameters = {"type": "object", "properties": {
        "path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"},
        "summary": {"type": "string", "description": "1-line summary of what you did"},
        "reasoning": {"type": "string", "description": "Why you did it"},
    }, "required": ["path", "old_text", "new_text", "summary", "reasoning"]}

    def __init__(self, project_root: Path, checkpoint_fn=None, manifest: CargoManifest | None = None, agent_role: AgentRole | None = None) -> None:
        self.root = project_root
        self.checkpoint_fn = checkpoint_fn
        self.manifest = manifest
        self.agent_role = agent_role

    async def execute(self, **kwargs) -> ToolResult:
        path = self.root / kwargs["path"]
        if not path.exists():
            return ToolResult(success=False, output="", error="File not found")
        content = path.read_text(encoding="utf-8")
        if kwargs["old_text"] not in content:
            return ToolResult(success=False, output="", error="Old text not found in file")
        if self.checkpoint_fn:
            self.checkpoint_fn(f"Before editing {kwargs['path']}")
        new_content = content.replace(kwargs["old_text"], kwargs["new_text"], 1)
        path.write_text(new_content, encoding="utf-8")
        
        if self.manifest and self.agent_role:
            self.manifest.record(ManifestEntry(
                file_path=kwargs["path"],
                agent=self.agent_role,
                action="modified",
                summary=kwargs["summary"],
                reasoning=kwargs["reasoning"]
            ))
            
        return ToolResult(success=True, output=f"Edited: {kwargs['path']}")


class FileListTool(BaseTool):
    name = "file_list"
    description = "List directory contents in tree format."
    parameters = {"type": "object", "properties": {
        "path": {"type": "string", "description": "Directory path (relative to project root)"},
        "max_depth": {"type": "integer", "description": "Max depth (default 3)"},
    }, "required": []}

    def __init__(self, project_root: Path) -> None:
        self.root = project_root
        self.ignore = _load_shipignore(project_root)

    async def execute(self, **kwargs) -> ToolResult:
        rel = kwargs.get("path", ".")
        target = self.root / rel
        max_depth = kwargs.get("max_depth", 3)
        if not target.is_dir():
            return ToolResult(success=False, output="", error="Not a directory")
        lines: list[str] = []
        self._tree(target, "", 0, max_depth, lines)
        return ToolResult(success=True, output="\n".join(lines))

    def _tree(self, path: Path, prefix: str, depth: int, max_d: int, lines: list) -> None:
        if depth >= max_d:
            return
        entries = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name))
        for i, entry in enumerate(entries):
            if _is_ignored(entry, self.ignore, self.root):
                continue
            connector = "└── " if i == len(entries) - 1 else "├── "
            lines.append(f"{prefix}{connector}{entry.name}{'/' if entry.is_dir() else ''}")
            if entry.is_dir():
                ext = "    " if i == len(entries) - 1 else "│   "
                self._tree(entry, prefix + ext, depth + 1, max_d, lines)
