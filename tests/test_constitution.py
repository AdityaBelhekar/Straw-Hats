import pytest
from pathlib import Path
from straw_hats.core.agent import AgentRole
from straw_hats.memory.constitution import TeamConstitution, ConstitutionClause

def test_constitution_starter_creation(tmp_path: Path):
    constitution = TeamConstitution(project_root=tmp_path)
    assert constitution.path.exists()
    content = constitution.read()
    assert "# TEAM CONSTITUTION" in content
    assert "## Stack Decisions" in content
    assert "## Coding Standards" in content

def test_constitution_add_clause(tmp_path: Path):
    constitution = TeamConstitution(project_root=tmp_path)
    clause = constitution.add_clause(
        section="Stack Decisions",
        content="Use Python 3.11+",
        added_by=AgentRole.NAVIGATOR
    )
    
    assert clause.id == "C-001"
    assert clause.section == "Stack Decisions"
    
    content = constitution.read()
    assert "- **[C-001]** Use Python 3.11+" in content
    assert "Navigator" in content

def test_propose_amendment(tmp_path: Path):
    constitution = TeamConstitution(project_root=tmp_path)
    proposal = constitution.propose_amendment(
        clause_id="C-001",
        new_content="Use Python 3.12+",
        proposed_by=AgentRole.CARPENTER,
        reason="Better features"
    )
    
    assert proposal.clause_id == "C-001"
    assert proposal.status == "pending"
    assert proposal.proposed_by == AgentRole.CARPENTER
