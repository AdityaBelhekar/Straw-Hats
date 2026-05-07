"""Tests for Phase 5 — The Charts (Skills System).

Covers:
- SKILL.md parser: frontmatter extraction, no-frontmatter fallback, error handling
- discover_skills: priority (later paths override earlier)
- SkillRegistry: load_all, get_for_agent, search, get, list_all, register
- WriteSkillTool: successful write, invalid name guard
"""
from __future__ import annotations

import textwrap
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from straw_hats.skills.loader import Skill, SkillFrontmatter, discover_skills, parse_skill_file
from straw_hats.skills.registry import SkillRegistry
from straw_hats.tools.write_skill import WriteSkillTool


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def write_skill_file(directory: Path, filename: str, content: str) -> Path:
    """Write a SKILL.md file to a temp directory and return its path."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    path.write_text(content, encoding="utf-8")
    return path


MINIMAL_SKILL_MD = textwrap.dedent("""\
    ---
    name: test-skill
    version: 2.0.0
    description: A test skill for unit tests
    roles: [Bosun, Surgeon]
    tags: [testing, example]
    ---
    # Test Skill Body

    Some content here.
""")

NO_FRONTMATTER_SKILL_MD = "# Just a raw markdown skill\n\nNo YAML frontmatter at all.\n"


# ---------------------------------------------------------------------------
# Sub-Phase 5.1 — loader
# ---------------------------------------------------------------------------

class TestParseSkillFile:
    def test_parse_with_valid_frontmatter(self, tmp_path: Path) -> None:
        """parse_skill_file extracts all frontmatter fields correctly."""
        path = write_skill_file(tmp_path, "test-skill.md", MINIMAL_SKILL_MD)
        skill = parse_skill_file(path, "builtin")

        assert skill is not None
        assert skill.frontmatter.name == "test-skill"
        assert skill.frontmatter.version == "2.0.0"
        assert skill.frontmatter.description == "A test skill for unit tests"
        assert skill.frontmatter.roles == ["Bosun", "Surgeon"]
        assert skill.frontmatter.tags == ["testing", "example"]
        assert "Test Skill Body" in skill.body
        assert skill.source == "builtin"
        assert skill.path == path

    def test_parse_no_frontmatter_falls_back_to_stem(self, tmp_path: Path) -> None:
        """If no --- frontmatter, entire file becomes body and stem becomes name."""
        path = write_skill_file(tmp_path, "my-raw-skill.md", NO_FRONTMATTER_SKILL_MD)
        skill = parse_skill_file(path, "user")

        assert skill is not None
        assert skill.frontmatter.name == "my-raw-skill"
        assert skill.frontmatter.roles == []
        assert "raw markdown skill" in skill.body
        assert skill.source == "user"

    def test_parse_nonexistent_file_returns_none(self, tmp_path: Path) -> None:
        """parse_skill_file returns None (not raises) for a missing file."""
        missing = tmp_path / "ghost.md"
        result = parse_skill_file(missing, "builtin")
        assert result is None

    def test_parse_minimal_frontmatter_defaults(self, tmp_path: Path) -> None:
        """Only 'name' is required in frontmatter — all other fields default gracefully."""
        content = "---\nname: minimal\n---\n# Minimal content\n"
        path = write_skill_file(tmp_path, "minimal.md", content)
        skill = parse_skill_file(path, "workspace")

        assert skill is not None
        assert skill.frontmatter.name == "minimal"
        assert skill.frontmatter.version == "1.0.0"   # default
        assert skill.frontmatter.description == ""     # default
        assert skill.frontmatter.roles == []           # default
        assert skill.frontmatter.tags == []            # default

    def test_parse_source_workspace(self, tmp_path: Path) -> None:
        """Source attribute is propagated correctly."""
        path = write_skill_file(tmp_path, "ws.md", MINIMAL_SKILL_MD)
        skill = parse_skill_file(path, "workspace")
        assert skill is not None
        assert skill.source == "workspace"


class TestDiscoverSkills:
    def test_discover_finds_all_md_files(self, tmp_path: Path) -> None:
        """discover_skills finds every .md file in a directory."""
        write_skill_file(tmp_path, "skill-a.md", MINIMAL_SKILL_MD)
        write_skill_file(
            tmp_path,
            "skill-b.md",
            MINIMAL_SKILL_MD.replace("test-skill", "test-skill-b"),
        )

        skills = discover_skills([(tmp_path, "builtin")])
        assert len(skills) == 2
        names = {s.frontmatter.name for s in skills}
        assert "test-skill" in names
        assert "test-skill-b" in names

    def test_discover_later_path_overrides_earlier(self, tmp_path: Path) -> None:
        """workspace path overrides builtin when skill names collide."""
        builtin_dir = tmp_path / "builtin"
        workspace_dir = tmp_path / "workspace"

        # Same skill name, different description in each source
        builtin_content = MINIMAL_SKILL_MD.replace(
            "A test skill for unit tests", "builtin description"
        )
        workspace_content = MINIMAL_SKILL_MD.replace(
            "A test skill for unit tests", "workspace description"
        )

        write_skill_file(builtin_dir, "test-skill.md", builtin_content)
        write_skill_file(workspace_dir, "test-skill.md", workspace_content)

        skills = discover_skills(
            [(builtin_dir, "builtin"), (workspace_dir, "workspace")]
        )

        assert len(skills) == 1
        assert skills[0].frontmatter.description == "workspace description"
        assert skills[0].source == "workspace"

    def test_discover_skips_nonexistent_path(self, tmp_path: Path) -> None:
        """Non-existent directories are silently skipped."""
        missing = tmp_path / "does_not_exist"
        skills = discover_skills([(missing, "builtin")])
        assert skills == []


# ---------------------------------------------------------------------------
# Sub-Phase 5.1 — registry
# ---------------------------------------------------------------------------

class TestSkillRegistry:
    def _registry_with_skills(self, tmp_path: Path) -> SkillRegistry:
        """Helper: create a registry loaded from a temp directory of test skills."""
        # Write 3 test skills: two role-specific, one universal
        write_skill_file(
            tmp_path,
            "bosun-skill.md",
            "---\nname: bosun-skill\ndescription: Bosun only\nroles: [Bosun]\ntags: [backend]\n---\nBosun content",
        )
        write_skill_file(
            tmp_path,
            "surgeon-skill.md",
            "---\nname: surgeon-skill\ndescription: Surgeon only\nroles: [Surgeon]\ntags: [testing]\n---\nSurgeon content",
        )
        write_skill_file(
            tmp_path,
            "universal-skill.md",
            "---\nname: universal-skill\ndescription: All agents\nroles: []\ntags: [universal, shared]\n---\nUniversal content",
        )

        registry = SkillRegistry()
        # Manually load from our temp directory instead of defaults
        from straw_hats.skills.loader import discover_skills as ds
        for skill in ds([(tmp_path, "builtin")]):
            registry.register(skill)
        return registry

    def test_load_all_loads_builtin_skills(self) -> None:
        """load_all discovers at least the 10 built-in skills shipped with the package."""
        registry = SkillRegistry()
        registry.load_all()
        assert len(registry) >= 10

    def test_get_for_agent_returns_own_and_universal(self, tmp_path: Path) -> None:
        """Bosun gets bosun-specific AND universal (empty roles) skills."""
        registry = self._registry_with_skills(tmp_path)
        bosun_skills = registry.get_for_agent("Bosun")
        names = {s.frontmatter.name for s in bosun_skills}
        assert "bosun-skill" in names
        assert "universal-skill" in names
        assert "surgeon-skill" not in names

    def test_get_for_agent_empty_roles_means_all(self, tmp_path: Path) -> None:
        """Skills with empty roles list are returned for any agent role."""
        registry = self._registry_with_skills(tmp_path)
        skills = registry.get_for_agent("Navigator")  # Navigator has no specific skill here
        names = {s.frontmatter.name for s in skills}
        assert "universal-skill" in names

    def test_search_by_name(self, tmp_path: Path) -> None:
        """search() matches on skill name."""
        registry = self._registry_with_skills(tmp_path)
        results = registry.search("bosun")
        assert any(s.frontmatter.name == "bosun-skill" for s in results)

    def test_search_by_tag(self, tmp_path: Path) -> None:
        """search() matches on tags."""
        registry = self._registry_with_skills(tmp_path)
        results = registry.search("universal")
        assert any(s.frontmatter.name == "universal-skill" for s in results)

    def test_search_by_description(self, tmp_path: Path) -> None:
        """search() matches on description."""
        registry = self._registry_with_skills(tmp_path)
        results = registry.search("surgeon only")
        assert any(s.frontmatter.name == "surgeon-skill" for s in results)

    def test_get_returns_skill_by_name(self, tmp_path: Path) -> None:
        """get() returns the exact skill by name."""
        registry = self._registry_with_skills(tmp_path)
        skill = registry.get("bosun-skill")
        assert skill is not None
        assert skill.frontmatter.name == "bosun-skill"

    def test_get_missing_returns_none(self, tmp_path: Path) -> None:
        """get() returns None for an unknown name."""
        registry = self._registry_with_skills(tmp_path)
        assert registry.get("nonexistent-skill") is None

    def test_list_all_sorted(self, tmp_path: Path) -> None:
        """list_all() returns skills sorted alphabetically by name."""
        registry = self._registry_with_skills(tmp_path)
        skills = registry.list_all()
        names = [s.frontmatter.name for s in skills]
        assert names == sorted(names)


# ---------------------------------------------------------------------------
# Sub-Phase 5.3 — WriteSkillTool
# ---------------------------------------------------------------------------

class TestWriteSkillTool:
    @pytest.mark.asyncio
    async def test_write_skill_creates_file(self, tmp_path: Path) -> None:
        """WriteSkillTool writes a valid SKILL.md and returns the path."""
        tool = WriteSkillTool()

        with patch("straw_hats.tools.write_skill._SKILLS_ROOT", tmp_path):
            result = await tool.execute(
                skill_name="jwt-auth",
                description="JWT authentication patterns",
                body="# JWT Auth\n\nUse short expiry for access tokens.",
                agent_role="Bosun",
                roles=["Bosun", "Powder_Monkey"],
                tags=["jwt", "auth", "security"],
            )

        assert result.success is True
        assert "jwt-auth" in result.output

        created_path = Path(result.metadata["path"])
        assert created_path.exists()

        content = created_path.read_text(encoding="utf-8")
        assert "name: jwt-auth" in content
        assert "source: auto_created" in content
        assert "created_by: Bosun" in content
        assert "JWT Auth" in content

    @pytest.mark.asyncio
    async def test_write_skill_invalid_name_rejected(self, tmp_path: Path) -> None:
        """WriteSkillTool rejects skill names with invalid characters."""
        tool = WriteSkillTool()

        with patch("straw_hats.tools.write_skill._SKILLS_ROOT", tmp_path):
            result = await tool.execute(
                skill_name="Invalid Name With Spaces!",
                description="Bad name",
                body="# Content",
                agent_role="Bosun",
            )

        assert result.success is False
        assert "Invalid skill name" in (result.error or "")

    @pytest.mark.asyncio
    async def test_write_skill_creates_parsed_by_loader(self, tmp_path: Path) -> None:
        """A SKILL.md written by WriteSkillTool can be re-parsed by parse_skill_file."""
        tool = WriteSkillTool()

        with patch("straw_hats.tools.write_skill._SKILLS_ROOT", tmp_path):
            result = await tool.execute(
                skill_name="round-trip-test",
                description="Tests round-trip parsing",
                body="# Round Trip\n\nContent for round-trip test.",
                agent_role="Surgeon",
                tags=["test"],
            )

        assert result.success
        created_path = Path(result.metadata["path"])
        skill = parse_skill_file(created_path, "auto_created")

        assert skill is not None
        assert skill.frontmatter.name == "round-trip-test"
        assert "Round Trip" in skill.body
