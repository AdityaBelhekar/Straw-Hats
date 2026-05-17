"""Skill security vetting."""
from __future__ import annotations
import re
from straw_hats.skills.loader import Skill
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.security.skill_vetting")

SUSPICIOUS_PATTERNS = [
    r"exec\s*\(",           # Dynamic code execution
    r"eval\s*\(",           # Dynamic evaluation
    r"subprocess",          # Shell access
    r"os\.system",          # OS commands
    r"requests\.get",       # Network calls
    r"urllib",              # URL fetching
    r"__import__",          # Dynamic imports
    r"open\s*\(.*/etc/",    # Filesystem access outside project
    r"ANTHROPIC_API_KEY",   # Credential access
    r"OPENAI_API_KEY",
    r"sk-[a-zA-Z0-9]",     # API key patterns
]

class SkillVetter:
    """Static analysis of SKILL.md files before installation."""

    def vet(self, skill: Skill) -> tuple[bool, list[str]]:
        """Scan skill for suspicious patterns.
        
        Returns: (is_safe, list_of_warnings)
        """
        warnings = []
        content = skill.body

        for pattern in SUSPICIOUS_PATTERNS:
            matches = re.findall(pattern, content)
            if matches:
                warnings.append(f"Suspicious pattern found: {pattern} ({len(matches)} occurrences)")

        is_safe = len(warnings) == 0
        if not is_safe:
            log.warning(f"Skill '{skill.frontmatter.name}' failed vetting: {warnings}")
        return is_safe, warnings

    def generate_report(self, skill: Skill) -> str:
        """Generate human-readable security report."""
        is_safe, warnings = self.vet(skill)
        if is_safe:
            return f"✅ Skill '{skill.frontmatter.name}' passed security scan."
        lines = [f"⚠ Skill '{skill.frontmatter.name}' has {len(warnings)} warning(s):"]
        for w in warnings:
            lines.append(f"  • {w}")
        lines.append("\nInstall anyway? Use --force to override.")
        return "\n".join(lines)
