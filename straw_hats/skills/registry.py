"""Skill registry — manages loaded skills and filters by agent role."""
from __future__ import annotations

from pathlib import Path

from straw_hats.core.logging import get_logger
from straw_hats.skills.loader import Skill, discover_skills

log = get_logger("straw_hats.skills.registry")


class SkillRegistry:
    """Central registry for all skills available to the crew.

    Load order (lowest → highest priority):
        1. ``straw_hats/skills/builtin/``  — shipped with the package
        2. ``~/.ship/skills/``             — user-global skills
        3. ``<project>/.ship/skills/``     — workspace-specific skills

    Skills with the same name in a higher-priority path override those
    from lower-priority paths.
    """

    def __init__(self, project_root: Path | None = None) -> None:
        self._skills: dict[str, Skill] = {}
        self.project_root = project_root or Path.cwd()

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load_all(self) -> None:
        """Discover and load all skills from all search paths."""
        builtin_dir = Path(__file__).parent / "builtin"
        user_dir = Path.home() / ".ship" / "skills"
        workspace_dir = self.project_root / ".ship" / "skills"

        # Order: builtin first (lowest priority) → workspace last (highest)
        search_paths: list[tuple[Path, str]] = [
            (builtin_dir, "builtin"),
            (user_dir, "user"),
            (workspace_dir, "workspace"),
        ]

        for skill in discover_skills(search_paths):
            self._skills[skill.frontmatter.name] = skill

        log.info(f"Loaded {len(self._skills)} skills")

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_for_agent(self, agent_role: str) -> list[Skill]:
        """Return skills this agent role can use.

        A skill with an empty ``roles`` list is available to **all** agents.

        Args:
            agent_role: The agent's role string (e.g. ``"Bosun"``).

        Returns:
            List of matching ``Skill`` objects.
        """
        return [
            s
            for s in self._skills.values()
            if not s.frontmatter.roles or agent_role in s.frontmatter.roles
        ]

    def search(self, query: str) -> list[Skill]:
        """Search skills by name, description, or tags (case-insensitive).

        Args:
            query: Free-text search string.

        Returns:
            List of skills matching the query.
        """
        q = query.lower()
        return [
            s
            for s in self._skills.values()
            if q in s.frontmatter.name.lower()
            or q in s.frontmatter.description.lower()
            or any(q in tag.lower() for tag in s.frontmatter.tags)
        ]

    def get(self, name: str) -> Skill | None:
        """Fetch a skill by exact name."""
        return self._skills.get(name)

    def list_all(self) -> list[Skill]:
        """Return all loaded skills sorted alphabetically."""
        return sorted(self._skills.values(), key=lambda s: s.frontmatter.name)

    # ------------------------------------------------------------------
    # Mutation
    # ------------------------------------------------------------------

    def register(self, skill: Skill) -> None:
        """Manually register a skill (e.g. auto-created skills).

        Overwrites any existing skill with the same name.
        """
        self._skills[skill.frontmatter.name] = skill
        log.debug(f"Registered skill '{skill.frontmatter.name}' (source={skill.source})")

    def __len__(self) -> int:
        return len(self._skills)
