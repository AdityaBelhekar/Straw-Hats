"""WriteSkillTool — lets agents create SKILL.md files from session experience."""
from __future__ import annotations

import re
from pathlib import Path

from straw_hats.core.logging import get_logger
from straw_hats.tools.base import BaseTool, ToolResult

log = get_logger("straw_hats.tools.write_skill")

# Auto-created skills are namespaced under the agent role that created them
_SKILLS_ROOT = Path.home() / ".ship" / "skills"

# Allowed frontmatter field characters (skill name must be slug-like)
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9\-_.]*$")


class WriteSkillTool(BaseTool):
    """Tool that allows agents to persist learned patterns as SKILL.md files.

    Auto-created skills are stored at:
        ``~/.ship/skills/<agent_role>/<skill_name>.md``

    They carry ``source: auto_created`` and require Captain approval before
    other agents can load them into their context.

    Required trust level: 3 (standard — no Captain approval needed to write,
    but the *resulting skill* still needs approval before broader use).
    """

    name = "write_skill"
    description = (
        "Persist a reusable pattern or knowledge snippet as a SKILL.md file "
        "so it can be loaded in future sessions. "
        "The skill is saved under your agent role's skill directory. "
        "Captain approval is required before other agents can use it."
    )
    parameters = {
        "type": "object",
        "properties": {
            "skill_name": {
                "type": "string",
                "description": (
                    "Slug-style name for the skill (lowercase, hyphens/underscores allowed). "
                    "Example: 'jwt-auth-patterns'"
                ),
            },
            "description": {
                "type": "string",
                "description": "One-line description of what this skill teaches.",
            },
            "roles": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Agent roles that should load this skill. "
                    "Empty list means all agents. "
                    "Example: ['Bosun', 'Surgeon']"
                ),
            },
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Search tags for the skill. Example: ['python', 'jwt', 'auth']",
            },
            "body": {
                "type": "string",
                "description": (
                    "Full markdown content of the skill. Should include: "
                    "when to use, key patterns with code examples, and anti-patterns to avoid."
                ),
            },
            "agent_role": {
                "type": "string",
                "description": "The role of the agent creating this skill (used to namespace the file).",
            },
        },
        "required": ["skill_name", "description", "body", "agent_role"],
    }

    async def execute(  # type: ignore[override]
        self,
        *,
        skill_name: str,
        description: str,
        body: str,
        agent_role: str,
        roles: list[str] | None = None,
        tags: list[str] | None = None,
    ) -> ToolResult:
        """Write a SKILL.md file to the agent's personal skills directory.

        Args:
            skill_name:  Slug-style skill identifier.
            description: One-line summary of what the skill teaches.
            body:        Markdown content of the skill.
            agent_role:  The role of the creating agent (used to namespace).
            roles:       Optional list of agent roles that can use this skill.
            tags:        Optional list of search tags.

        Returns:
            ToolResult with the path of the created file on success.
        """
        # --- Validate skill_name ---
        if not _NAME_RE.match(skill_name):
            return ToolResult(
                success=False,
                output="",
                error=(
                    f"Invalid skill name '{skill_name}'. "
                    "Use lowercase letters, digits, hyphens, or underscores only."
                ),
            )

        # --- Sanitize agent_role for directory name ---
        role_slug = agent_role.lower().replace(" ", "_").replace("-", "_")

        # --- Build output path ---
        skill_dir = _SKILLS_ROOT / role_slug
        try:
            skill_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            return ToolResult(success=False, output="", error=f"Cannot create skill directory: {e}")

        skill_path = skill_dir / f"{skill_name}.md"

        # --- Build SKILL.md content ---
        roles_list = roles or []
        tags_list = tags or []

        roles_yaml = (
            "[" + ", ".join(roles_list) + "]" if roles_list else "[]"
        )
        tags_yaml = (
            "[" + ", ".join(tags_list) + "]" if tags_list else "[]"
        )

        frontmatter = (
            f"---\n"
            f"name: {skill_name}\n"
            f"version: 1.0.0\n"
            f"description: {description}\n"
            f"roles: {roles_yaml}\n"
            f"tags: {tags_yaml}\n"
            f"source: auto_created\n"
            f"created_by: {agent_role}\n"
            f"---\n"
        )

        content = frontmatter + "\n" + body.strip() + "\n"

        # --- Write file ---
        try:
            skill_path.write_text(content, encoding="utf-8")
        except OSError as e:
            return ToolResult(success=False, output="", error=f"Failed to write skill file: {e}")

        log.info(f"Agent '{agent_role}' created skill '{skill_name}' at {skill_path}")

        return ToolResult(
            success=True,
            output=f"Skill '{skill_name}' saved to {skill_path}",
            metadata={
                "path": str(skill_path),
                "skill_name": skill_name,
                "agent_role": agent_role,
                "requires_captain_approval": True,
            },
        )
