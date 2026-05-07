"""SKILL.md file parser — extracts frontmatter + body."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.skills.loader")


class SkillFrontmatter(BaseModel):
    """Parsed YAML frontmatter from a SKILL.md file."""

    name: str
    version: str = "1.0.0"
    description: str = ""
    roles: list[str] = []  # Which agent roles can use this skill; empty = all
    tags: list[str] = []


class Skill(BaseModel):
    """A fully-parsed skill document."""

    frontmatter: SkillFrontmatter
    body: str  # The actual skill content (markdown)
    path: Path
    source: Literal["builtin", "user", "workspace", "auto_created"]

    model_config = {"arbitrary_types_allowed": True}


def parse_skill_file(
    path: Path,
    source: Literal["builtin", "user", "workspace", "auto_created"] = "builtin",
) -> Skill | None:
    """Parse a SKILL.md file — extract YAML frontmatter between --- markers + body.

    If the file has no frontmatter, the entire content is treated as the body
    and the filename stem is used as the skill name.

    Args:
        path:   Absolute path to the SKILL.md file.
        source: Where this skill was found (controls priority / display).

    Returns:
        A ``Skill`` instance, or ``None`` if parsing fails.
    """
    try:
        content = path.read_text(encoding="utf-8")
    except OSError as e:
        log.error(f"Cannot read skill file {path}: {e}")
        return None

    try:
        # Match --- frontmatter --- body pattern (DOTALL so . matches newlines)
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)", content, re.DOTALL)
        if not match:
            # No frontmatter — treat entire file as body, use stem as name
            return Skill(
                frontmatter=SkillFrontmatter(name=path.stem),
                body=content.strip(),
                path=path,
                source=source,
            )

        import yaml  # deferred import — yaml is optional dependency

        fm_data = yaml.safe_load(match.group(1))
        if not isinstance(fm_data, dict):
            log.warning(f"Skill {path}: frontmatter did not parse to a dict, skipping")
            return None

        frontmatter = SkillFrontmatter(**fm_data)
        body = match.group(2).strip()
        log.debug(f"Parsed skill '{frontmatter.name}' from {path} (source={source})")
        return Skill(frontmatter=frontmatter, body=body, path=path, source=source)

    except Exception as e:
        log.error(f"Failed to parse skill {path}: {e}")
        return None


def discover_skills(search_paths: list[tuple[Path, str]]) -> list[Skill]:
    """Find all SKILL.md files across multiple search directories.

    Later entries in *search_paths* override earlier ones when two skills
    share the same name — giving workspace > user > builtin priority.

    Args:
        search_paths: List of ``(directory, source_type)`` tuples ordered
                      from *lowest* to *highest* priority.

    Returns:
        List of unique skills (one per name), deduplicated by priority.
    """
    skills: dict[str, Skill] = {}  # name -> skill (later paths win)

    for directory, source in search_paths:
        directory = Path(directory)
        if not directory.exists():
            log.debug(f"Skill search path does not exist, skipping: {directory}")
            continue

        for md_file in sorted(directory.glob("*.md")):
            skill = parse_skill_file(md_file, source)  # type: ignore[arg-type]
            if skill:
                skills[skill.frontmatter.name] = skill
                log.debug(
                    f"Discovered skill '{skill.frontmatter.name}' ({source}) @ {md_file}"
                )

    return list(skills.values())
