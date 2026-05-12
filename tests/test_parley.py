import pytest
from straw_hats.core.agent import AgentRole
from straw_hats.features.parley import ParleyManager

def test_parley_start_end():
    manager = ParleyManager()
    assert not manager.is_active
    assert manager.current_agent is None
    
    session = manager.start_parley(AgentRole.BOSUN)
    assert manager.is_active
    assert manager.current_agent == AgentRole.BOSUN
    assert session.agent_role == AgentRole.BOSUN
    
    manager.end_parley()
    assert not manager.is_active
    assert manager.current_agent is None

def test_parley_add_message():
    manager = ParleyManager()
    manager.start_parley(AgentRole.NAVIGATOR)
    
    manager.add_message("user", "What is the DB schema?")
    manager.add_message("agent", "The schema is relational.")
    
    assert len(manager._current.messages) == 2
    assert manager._current.messages[0]["role"] == "user"
    assert manager._current.messages[1]["content"] == "The schema is relational."
