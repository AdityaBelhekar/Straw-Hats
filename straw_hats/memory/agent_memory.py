"""Agent personal memory — MEMORY.md and USER.md per agent."""
from __future__ import annotations
import re
from pathlib import Path
from typing import Literal
from pydantic import BaseModel
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.memory.agent_memory")


class MemoryResult(BaseModel):
    success: bool
    message: str
    usage: tuple[int, int]  # (used_chars, limit)


# Patterns to block (prompt injection prevention)
BLOCKED_PATTERNS = [
    r"ignore previous instructions",
    r"you are now",
    r"disregard your",
    r"forget everything",
    r"new instructions:",
    r"system prompt:",
    r"sk-[a-zA-Z0-9]{20,}",        # OpenAI keys
    r"sk-ant-[a-zA-Z0-9]{20,}",    # Anthropic keys
    r"password\s*[:=]\s*\S+",      # Passwords
]
INVISIBLE_CHARS = ["\u200b", "\ufeff", "\u200c", "\u200d", "\u2060"]


class AgentMemory:
    """Manages MEMORY.md and USER.md for a single agent."""

    MEMORY_LIMIT = 2200
    USER_LIMIT = 1375

    def __init__(self, role: str, base_dir: Path | None = None) -> None:
        self.role = role
        self.base_dir = (base_dir or Path.home() / ".ship" / "memories") / role.lower()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._memory_path = self.base_dir / "MEMORY.md"
        self._user_path = self.base_dir / "USER.md"
        # Create files if missing
        for p in [self._memory_path, self._user_path]:
            if not p.exists():
                p.write_text("", encoding="utf-8")

    def _get_path(self, target: Literal["memory", "user"]) -> Path:
        return self._memory_path if target == "memory" else self._user_path

    def _get_limit(self, target: Literal["memory", "user"]) -> int:
        return self.MEMORY_LIMIT if target == "memory" else self.USER_LIMIT

    def _scan_security(self, content: str) -> str | None:
        """Scan content for injection/exfiltration. Returns reason if blocked."""
        for char in INVISIBLE_CHARS:
            if char in content:
                return f"Blocked: invisible Unicode character found (U+{ord(char):04X})"
        for pattern in BLOCKED_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE):
                return f"Blocked: suspicious pattern detected ({pattern})"
        return None

    def read(self, target: Literal["memory", "user"]) -> str:
        return self._get_path(target).read_text(encoding="utf-8")

    def usage(self, target: Literal["memory", "user"]) -> tuple[int, int]:
        content = self.read(target)
        return (len(content), self._get_limit(target))

    def add(self, target: Literal["memory", "user"], content: str) -> MemoryResult:
        """Append content to memory. Blocks duplicates and injections."""
        block_reason = self._scan_security(content)
        if block_reason:
            return MemoryResult(success=False, message=block_reason, usage=self.usage(target))

        current = self.read(target)
        if content.strip() in current:
            return MemoryResult(success=False, message="Duplicate entry", usage=self.usage(target))

        new_content = current + ("\n§ " if current else "§ ") + content.strip()
        limit = self._get_limit(target)
        if len(new_content) > limit:
            return MemoryResult(
                success=False,
                message=f"Would exceed limit ({len(new_content)}/{limit}). Consolidate first.",
                usage=self.usage(target),
            )
        self._get_path(target).write_text(new_content, encoding="utf-8")
        return MemoryResult(success=True, message="Added", usage=self.usage(target))

    def replace(self, target: Literal["memory", "user"], old_text: str, new_text: str) -> MemoryResult:
        """Replace specific text in memory."""
        block_reason = self._scan_security(new_text)
        if block_reason:
            return MemoryResult(success=False, message=block_reason, usage=self.usage(target))

        current = self.read(target)
        if old_text not in current:
            return MemoryResult(success=False, message="Old text not found", usage=self.usage(target))

        new_content = current.replace(old_text, new_text, 1)
        self._get_path(target).write_text(new_content, encoding="utf-8")
        return MemoryResult(success=True, message="Replaced", usage=self.usage(target))

    def remove(self, target: Literal["memory", "user"], text: str) -> MemoryResult:
        """Remove specific text from memory."""
        current = self.read(target)
        if text not in current:
            return MemoryResult(success=False, message="Text not found", usage=self.usage(target))
        new_content = current.replace(text, "", 1).strip()
        self._get_path(target).write_text(new_content, encoding="utf-8")
        return MemoryResult(success=True, message="Removed", usage=self.usage(target))

    def render_for_prompt(self) -> str:
        """Render memory + user profile for injection into system prompt."""
        mem = self.read("memory")
        user = self.read("user")
        mem_used, mem_limit = self.usage("memory")
        user_used, user_limit = self.usage("user")
        parts = []
        if mem:
            parts.append(f'<agent_memory usage="{mem_used}/{mem_limit}">\n{mem}\n</agent_memory>')
        if user:
            parts.append(f'<user_profile usage="{user_used}/{user_limit}">\n{user}\n</user_profile>')
        return "\n\n".join(parts)
