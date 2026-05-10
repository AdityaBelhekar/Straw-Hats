"""Fog of War — context scoping per agent role."""
from __future__ import annotations
import fnmatch
from pathlib import Path
from pydantic import BaseModel
from straw_hats.core.agent import BaseAgent
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.fog_of_war")

class FileContent(BaseModel):
    path: str
    content: str
    size: int

class FogOfWarEngine:
    """Filters file context per agent based on their context_scope globs."""

    MAX_FILES = 50
    MAX_TOTAL_BYTES = 100_000  # 100KB per agent

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def get_context_for_agent(
        self, agent: BaseAgent, project_root: Path, task_keywords: list[str] | None = None,
    ) -> list[FileContent]:
        """Return only the files this agent is allowed to see.

        Priority: recently changed > task-keyword matches > other in-scope files.
        Respects MAX_FILES and MAX_TOTAL_BYTES limits.
        """
        if not self.enabled:
            # No fog — return all files (up to limits)
            return self._collect_all(project_root)

        scope_patterns = agent.config.context_scope
        if not scope_patterns:
            scope_patterns = ["**"]

        # Collect matching files
        candidates: list[tuple[Path, int]] = []  # (path, priority_score)
        for f in project_root.rglob("*"):
            if not f.is_file() or ".git" in f.parts or "__pycache__" in f.parts:
                continue
            rel = str(f.relative_to(project_root))
            if any(fnmatch.fnmatch(rel, p) for p in scope_patterns):
                score = 0
                # Boost recently modified files
                try:
                    score += int(f.stat().st_mtime)
                except OSError:
                    pass
                # Boost files matching task keywords
                if task_keywords:
                    for kw in task_keywords:
                        if kw.lower() in rel.lower():
                            score += 1_000_000
                candidates.append((f, score))

        # Sort by priority (highest first), take top N
        candidates.sort(key=lambda x: x[1], reverse=True)

        results = []
        total_bytes = 0
        for f, _ in candidates[:self.MAX_FILES]:
            size = f.stat().st_size
            if total_bytes + size > self.MAX_TOTAL_BYTES:
                continue
            if size > 500_000:  # Skip huge files
                continue
            try:
                content = f.read_text(encoding="utf-8", errors="replace")
                results.append(FileContent(
                    path=str(f.relative_to(project_root)),
                    content=content, size=size,
                ))
                total_bytes += size
            except Exception:
                continue

        log.info(
            f"Fog of War: {agent.display_name} sees {len(results)} files "
            f"({total_bytes / 1024:.1f}KB) out of {len(candidates)} candidates"
        )
        return results

    def _collect_all(self, project_root: Path) -> list[FileContent]:
        """Collect all files when fog is disabled."""
        results = []
        total = 0
        for f in sorted(project_root.rglob("*")):
            if not f.is_file() or ".git" in f.parts:
                continue
            size = f.stat().st_size
            if total + size > self.MAX_TOTAL_BYTES or size > 500_000:
                continue
            try:
                results.append(FileContent(
                    path=str(f.relative_to(project_root)),
                    content=f.read_text(encoding="utf-8", errors="replace"),
                    size=size,
                ))
                total += size
            except Exception:
                continue
            if len(results) >= self.MAX_FILES:
                break
        return results
