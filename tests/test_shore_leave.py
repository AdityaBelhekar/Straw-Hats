import asyncio
from datetime import datetime, timedelta
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from straw_hats.core.agent import AgentRole, AgentStatus
from straw_hats.core.crew import CrewRegistry
from straw_hats.features.bounty_board import BountyBoard, Bounty, BountyStatus
from straw_hats.features.shore_leave import ShoreLeaveEngine, SHORE_LEAVE_TASKS

@pytest_asyncio.fixture
async def temp_db(tmp_path):
    db_path = tmp_path / "test_state.db"
    board = BountyBoard(db_path=db_path)
    await board.initialize()
    yield board
    await board.close()

@pytest.fixture
def mock_crew():
    crew = MagicMock(spec=CrewRegistry)
    return crew

@pytest.mark.asyncio
async def test_shore_leave_basic(temp_db, mock_crew):
    # Setup mock active agent
    agent = MagicMock()
    agent.role = AgentRole.SURGEON
    agent.status = AgentStatus.IDLE
    mock_crew.active_agents.return_value = [agent]
    
    engine = ShoreLeaveEngine(crew=mock_crew, bounty_board=temp_db)
    
    # Force idle time
    engine._last_activity[AgentRole.SURGEON] = datetime.utcnow() - timedelta(seconds=301)
    
    await engine._check_idle_agents()
    
    # Check bounties
    bounties = await temp_db.list_bounties()
    assert len(bounties) > 0
    assert bounties[0].assigned_to == AgentRole.SURGEON
    assert bounties[0].priority == 5
    assert "shore_leave" in bounties[0].tags

@pytest.mark.asyncio
async def test_shore_leave_not_idle(temp_db, mock_crew):
    agent = MagicMock()
    agent.role = AgentRole.SURGEON
    agent.status = AgentStatus.WORKING
    mock_crew.active_agents.return_value = [agent]
    
    engine = ShoreLeaveEngine(crew=mock_crew, bounty_board=temp_db)
    engine._last_activity[AgentRole.SURGEON] = datetime.utcnow() - timedelta(seconds=400)
    
    await engine._check_idle_agents()
    bounties = await temp_db.list_bounties()
    assert len(bounties) == 0

@pytest.mark.asyncio
async def test_shore_leave_max_tasks(temp_db, mock_crew):
    agent = MagicMock()
    agent.role = AgentRole.SURGEON
    agent.status = AgentStatus.IDLE
    mock_crew.active_agents.return_value = [agent]
    
    engine = ShoreLeaveEngine(crew=mock_crew, bounty_board=temp_db, max_tasks=1)
    engine._last_activity[AgentRole.SURGEON] = datetime.utcnow() - timedelta(seconds=400)
    
    await engine._check_idle_agents()
    bounties = await temp_db.list_bounties()
    assert len(bounties) == 1
    
    # Next check should not add more bounties because max_tasks=1
    engine._last_activity[AgentRole.SURGEON] = datetime.utcnow() - timedelta(seconds=400)
    await engine._check_idle_agents()
    bounties = await temp_db.list_bounties()
    assert len(bounties) == 1

def test_wake_up_all(mock_crew):
    engine = ShoreLeaveEngine(crew=mock_crew, bounty_board=MagicMock())
    engine.record_activity(AgentRole.SURGEON)
    engine.record_activity(AgentRole.SCRIBE)
    
    assert len(engine._last_activity) == 2
    engine.wake_up_all()
    assert len(engine._last_activity) == 0
