import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from straw_hats.providers.registry import ProviderRegistry
from straw_hats.providers.base import BaseProvider
from straw_hats.features.dead_reckoning import DeadReckoningEngine, DegradationLevel

@pytest.fixture
def mock_registry():
    registry = MagicMock(spec=ProviderRegistry)
    return registry

@pytest.fixture
def engine(mock_registry):
    engine = DeadReckoningEngine(mock_registry)
    # Speed up tests by not waiting the full interval if we start the loop
    engine.HEALTH_CHECK_INTERVAL = 0.01 
    return engine

@pytest.mark.asyncio
async def test_check_health_full(engine, mock_registry):
    mock_registry.list_models.return_value = ["model1", "model2", "model3"]
    provider = MagicMock(spec=BaseProvider)
    provider.test_connection = AsyncMock(return_value=True)
    mock_registry.get_provider.return_value = provider
    
    await engine._check_health()
    
    assert engine.level == DegradationLevel.FULL
    assert engine.get_banner() is None

@pytest.mark.asyncio
async def test_check_health_port(engine, mock_registry):
    # No models
    mock_registry.list_models.return_value = []
    
    await engine._check_health()
    
    assert engine.level == DegradationLevel.PORT
    assert "Level 4: PORT" in engine.get_banner()

@pytest.mark.asyncio
async def test_check_health_all_down(engine, mock_registry):
    mock_registry.list_models.return_value = ["model1", "model2"]
    provider = MagicMock(spec=BaseProvider)
    provider.test_connection = AsyncMock(return_value=False)
    mock_registry.get_provider.return_value = provider
    
    await engine._check_health()
    
    assert engine.level == DegradationLevel.PORT
    assert "Models available: 0/2" in engine.get_banner()

@pytest.mark.asyncio
async def test_check_health_captain_only(engine, mock_registry):
    mock_registry.list_models.return_value = ["model1", "model2", "model3"]
    provider_up = MagicMock(spec=BaseProvider)
    provider_up.test_connection = AsyncMock(return_value=True)
    provider_down = MagicMock(spec=BaseProvider)
    provider_down.test_connection = AsyncMock(return_value=False)
    
    def get_provider_side_effect(model):
        if model == "model1":
            return provider_up
        return provider_down
        
    mock_registry.get_provider.side_effect = get_provider_side_effect
    
    await engine._check_health()
    
    assert engine.level == DegradationLevel.CAPTAIN_ONLY
    assert "Level 3: CAPTAIN_ONLY" in engine.get_banner()
    assert "Models available: 1/3" in engine.get_banner()

@pytest.mark.asyncio
async def test_check_health_reduced(engine, mock_registry):
    mock_registry.list_models.return_value = ["m1", "m2", "m3", "m4", "m5"]
    provider_up = MagicMock(spec=BaseProvider)
    provider_up.test_connection = AsyncMock(return_value=True)
    provider_down = MagicMock(spec=BaseProvider)
    provider_down.test_connection = AsyncMock(return_value=False)
    
    def get_provider_side_effect(model):
        if model in ["m1", "m2"]:
            return provider_up
        return provider_down
        
    mock_registry.get_provider.side_effect = get_provider_side_effect
    
    await engine._check_health()
    
    assert engine.level == DegradationLevel.REDUCED
    assert "Level 1: REDUCED" in engine.get_banner()
    assert "Models available: 2/5" in engine.get_banner()

@pytest.mark.asyncio
async def test_check_health_exception_handled(engine, mock_registry):
    mock_registry.list_models.return_value = ["model1"]
    provider = MagicMock(spec=BaseProvider)
    provider.test_connection = AsyncMock(side_effect=Exception("Connection failed"))
    mock_registry.get_provider.return_value = provider
    
    await engine._check_health()
    
    assert engine.level == DegradationLevel.PORT
    assert engine._provider_health["model1"] is False

def test_queue_tasks(engine):
    task1 = {"type": "build", "target": "auth"}
    task2 = {"type": "deploy", "env": "prod"}
    
    engine.queue_task(task1)
    engine.queue_task(task2)
    
    assert len(engine.get_queued_tasks()) == 2
    assert engine.get_queued_tasks() == [task1, task2]

@pytest.mark.asyncio
async def test_start_stop(engine):
    engine._check_health = AsyncMock()
    
    start_task = asyncio.create_task(engine.start())
    
    # Wait for a couple of cycles
    await asyncio.sleep(0.05)
    
    assert engine._running is True
    assert engine._check_health.call_count >= 1
    
    await engine.stop()
    await start_task
    
    assert engine._running is False
