"""Team Constitution — project-level rules maintained by the crew."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from pydantic import BaseModel, Field
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.memory.constitution")

class ConstitutionClause(BaseModel):
    id: str
    section: str  # "Stack Decisions", "Coding Standards", etc.
    content: str
    added_by: AgentRole
    added_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AmendmentProposal(BaseModel):
    clause_id: str
    new_content: str
    proposed_by: AgentRole
    reason: str
    status: str = "pending"  # pending, approved, rejected

class TeamConstitution:
    """Project-level constitution at {project_root}/.ship/CONSTITUTION.md."""

    SECTIONS = ["Stack Decisions", "Coding Standards", "Architecture Decisions",
                "Definition of Done", "No-Go Zones"]

    def __init__(self, project_root: Path) -> None:
        self.path = project_root / ".ship" / "CONSTITUTION.md"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clauses: list[ConstitutionClause] = []
        if not self.path.exists():
            self._create_starter()

    def _create_starter(self) -> None:
        """Create starter constitution."""
        content = "# TEAM CONSTITUTION\n\n"
        for section in self.SECTIONS:
            content += f"## {section}\n\n*(No clauses yet)*\n\n"
        self.path.write_text(content, encoding="utf-8")

    def add_clause(self, section: str, content: str, added_by: AgentRole) -> ConstitutionClause:
        clause = ConstitutionClause(
            id=f"C-{len(self._clauses)+1:03d}",
            section=section, content=content, added_by=added_by,
        )
        self._clauses.append(clause)
        self._rewrite()
        return clause

    def propose_amendment(self, clause_id: str, new_content: str,
                          proposed_by: AgentRole, reason: str) -> AmendmentProposal:
        return AmendmentProposal(
            clause_id=clause_id, new_content=new_content,
            proposed_by=proposed_by, reason=reason,
        )

    def read(self) -> str:
        return self.path.read_text(encoding="utf-8") if self.path.exists() else ""

    def _rewrite(self) -> None:
        """Regenerate CONSTITUTION.md from clauses."""
        content = "# TEAM CONSTITUTION\n\n"
        for section in self.SECTIONS:
            content += f"## {section}\n\n"
            section_clauses = [c for c in self._clauses if c.section == section]
            if not section_clauses:
                content += "*(No clauses yet)*\n\n"
            else:
                for c in section_clauses:
                    agent_val = getattr(c.added_by, "value", c.added_by)
                    content += f"- **[{c.id}]** {c.content} *(added by {agent_val})*\n"
                content += "\n"
        self.path.write_text(content, encoding="utf-8")
