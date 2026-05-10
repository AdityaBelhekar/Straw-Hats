import pytest
import pytest_asyncio
import aiosqlite
from pathlib import Path
from straw_hats.features.bounty_board import BountyBoard, Bounty, BountyStatus
from straw_hats.core.agent import AgentRole

@pytest_asyncio.fixture
async def temp_db(tmp_path):
    db_path = tmp_path / "test_state.db"
    board = BountyBoard(db_path=db_path)
    await board.initialize()
    yield board
    await board.close()

@pytest.mark.asyncio
async def test_bounty_crud(temp_db):
    board = temp_db
    
    # 1. Add bounty
    b1 = Bounty(
        title="Setup Auth",
        description="Add JWT auth to API",
        assigned_to=AgentRole.BOSUN,
        priority=1
    )
    b_added = await board.add(b1)
    assert b_added.id == 1
    assert b_added.status == BountyStatus.OPEN
    
    b2 = Bounty(
        title="Design UI",
        assigned_to=AgentRole.ENGINEER
    )
    b2_added = await board.add(b2)
    assert b2_added.id == 2
    
    # 2. Get bounty
    b_get = await board.get(1)
    assert b_get.title == "Setup Auth"
    assert b_get.assigned_to == AgentRole.BOSUN
    
    # 3. List bounties
    all_bounties = await board.list_bounties()
    assert len(all_bounties) == 2
    # Should be sorted by priority (1 then 3)
    assert all_bounties[0].id == 1
    assert all_bounties[1].id == 2
    
    # 4. Assign bounty
    b_assigned = await board.assign(2, AgentRole.ARTISAN)
    assert b_assigned.assigned_to == AgentRole.ARTISAN
    assert b_assigned.status == BountyStatus.IN_PROGRESS
    
    # 5. Complete bounty
    b_completed = await board.complete(1)
    assert b_completed.status == BountyStatus.DONE
    assert b_completed.completed_at is not None
    
    # Check filtering
    open_bounties = await board.list_bounties(status=BountyStatus.OPEN)
    assert len(open_bounties) == 0
    
    in_progress = await board.list_bounties(status=BountyStatus.IN_PROGRESS)
    assert len(in_progress) == 1
    assert in_progress[0].id == 2
    
    done_bounties = await board.list_bounties(status=BountyStatus.DONE)
    assert len(done_bounties) == 1
    assert done_bounties[0].id == 1

@pytest.mark.asyncio
async def test_bounty_tags(temp_db):
    board = temp_db
    
    b = Bounty(title="Bug fix", tags=["bug", "critical"])
    await board.add(b)
    
    b_get = await board.get(1)
    assert b_get.tags == ["bug", "critical"]
