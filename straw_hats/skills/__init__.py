"""Skills system — SKILL.md loader, registry, and models."""
from straw_hats.skills.loader import (
    Skill,
    SkillFrontmatter,
    discover_skills,
    parse_skill_file,
)
from straw_hats.skills.registry import SkillRegistry

__all__ = [
    "Skill",
    "SkillFrontmatter",
    "SkillRegistry",
    "discover_skills",
    "parse_skill_file",
]
