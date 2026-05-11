import pytest
from straw_hats.core.agent import AgentRole
from straw_hats.features.mutiny import MutinyEngine, MutinyFlag, MutinyVote, ArbitrationResult

def test_mutiny_flag_creation():
    engine = MutinyEngine()
    flag = MutinyFlag(
        raised_by=AgentRole.NAVIGATOR,
        against=AgentRole.CARPENTER,
        issue="Architecture choice",
        position="Split repos",
        evidence="Simpler for a 2-person team",
        severity="concern"
    )
    
    raised_flag = engine.raise_flag(flag)
    assert raised_flag.id == flag.id
    assert raised_flag.raised_by == AgentRole.NAVIGATOR
    
    active = engine.get_active()
    assert len(active) == 1
    assert active[0].id == flag.id

def test_mutiny_voting():
    engine = MutinyEngine()
    flag = MutinyFlag(
        raised_by=AgentRole.NAVIGATOR,
        against=AgentRole.CARPENTER,
        issue="Monorepo vs Split",
        position="Split repos",
        evidence="Simpler"
    )
    engine.raise_flag(flag)
    
    vote1 = MutinyVote(
        mutiny_id=flag.id,
        voter=AgentRole.BOSUN,
        position="support_mutiny",
        reasoning="I agree with split repos."
    )
    vote2 = MutinyVote(
        mutiny_id=flag.id,
        voter=AgentRole.ENGINEER,
        position="support_captain",
        reasoning="Monorepo is easier for me."
    )
    
    engine.cast_vote(vote1)
    engine.cast_vote(vote2)
    
    tally = engine.tally_votes(flag.id)
    assert tally["support_mutiny"] == 1
    assert tally["support_captain"] == 1
    assert tally["abstain"] == 0

def test_mutiny_resolution():
    engine = MutinyEngine()
    flag = MutinyFlag(
        raised_by=AgentRole.NAVIGATOR,
        against=AgentRole.CARPENTER,
        issue="Monorepo vs Split",
        position="Split repos",
        evidence="Simpler"
    )
    engine.raise_flag(flag)
    
    result = ArbitrationResult(
        mutiny_id=flag.id,
        decision="mutiny_wins",
        winning_position="Split repos",
        decided_by=AgentRole.CAPTAIN,
        reasoning="Navigator makes a solid point."
    )
    
    engine.resolve(flag.id, result)
    
    active = engine.get_active()
    assert len(active) == 0
    assert len(engine._history) == 1
    assert engine._history[0].decision == "mutiny_wins"

def test_render_decision_card():
    engine = MutinyEngine()
    flag = MutinyFlag(
        raised_by=AgentRole.NAVIGATOR,
        against=AgentRole.CARPENTER,
        issue="Monorepo vs Split",
        position="Split repos",
        evidence="Simpler",
        severity="concern"
    )
    card = engine.render_decision_card(flag, captain_position="Monorepo")
    assert "⚡ MUTINY" in card
    assert "Navigator vs Carpenter" in card
    assert "Split repos" in card
    assert "Simpler" in card
    assert "Captain's position: Monorepo" in card
