import pytest
import json
import asyncio
from unittest.mock import patch
from pathlib import Path
from straw_hats.providers.base import BaseProvider, CompletionRequest, CompletionChunk
from straw_hats.features.profiler import ModelProfiler, ModelProfile

class FakeProvider(BaseProvider):
    def __init__(self, behavior="high"):
        self.behavior = behavior
        self.error = False
        
    async def complete(self, request: CompletionRequest):
        if self.error:
            raise Exception("API Error")
            
        prompt = request.messages[0].content
        delta = "unknown"
        
        if self.behavior == "high":
            if "17 sheep" in prompt: delta = "9"
            elif "fibonacci" in prompt: delta = "def fibonacci(n):\n    return n"
            elif "Say 'hello'" in prompt: delta = "hello"
            elif "List exactly 3 colors" in prompt: delta = "[\"red\", \"blue\", \"green\"]"
            elif "Find the bug" in prompt: delta = "ZeroDivisionError"
            elif "four distinct factors" in prompt: delta = "1. cost\n2. scale\n3. speed\n4. team"
            elif "reconciled recommendation" in prompt: delta = "Overall, choose PostgreSQL."
        else: # low
            if "17 sheep" in prompt: delta = "8"
            elif "fibonacci" in prompt: delta = "I don't know"
            elif "Say 'hello'" in prompt: delta = "hello"
            elif "List exactly 3 colors" in prompt: delta = "red blue green"
            elif "Find the bug" in prompt: delta = "It looks fine"
            elif "four distinct factors" in prompt: delta = "1. cost"
            elif "reconciled recommendation" in prompt: delta = "Both are fine."

        yield CompletionChunk(delta=delta)

    async def test_connection(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return ["fake-model"]

@pytest.fixture
def profiler(tmp_path):
    p = ModelProfiler()
    p.CACHE_PATH = tmp_path / "model_profiles.json"
    return p

@pytest.mark.asyncio
async def test_profile_model_high_scores(profiler):
    provider = FakeProvider(behavior="high")
    
    with patch("time.monotonic", side_effect=[0.0, 0.5]):
        profile = await profiler.profile_model("test-model", provider)
        
    assert profile.model == "test-model"
    assert profile.reasoning == 1.0
    assert profile.code_quality == 1.0
    assert profile.instruction_following == 1.0
    assert profile.review_accuracy == 1.0
    assert profile.speed == 0.95
    assert "Navigator" in profile.best_roles
    # v0.2 Council dimensions
    assert profile.research_depth == 1.0
    assert profile.synthesis_quality == 1.0
    assert "captain" in profile.best_for
    assert "judge" in profile.best_for

    cached = profiler.get_cached("test-model")
    assert cached is not None
    assert cached.research_depth == 1.0

@pytest.mark.asyncio
async def test_profile_model_low_scores(profiler):
    provider = FakeProvider(behavior="low")
    
    with patch("time.monotonic", side_effect=[0.0, 5.0]):
        profile = await profiler.profile_model("slow-model", provider)
        
    assert profile.reasoning == 0.0
    assert profile.code_quality == 0.3
    assert profile.speed == 0.5
    assert profile.research_depth == 0.25   # 1 of 4 factors listed
    assert profile.synthesis_quality == 0.3
    assert "Carpenter" in profile.best_roles

@pytest.mark.asyncio
async def test_profile_task_exception(profiler):
    provider = FakeProvider()
    provider.error = True
    
    profile = await profiler.profile_model("error-model", provider)
    
    assert profile.reasoning == 0.0
    assert profile.code_quality == 0.0

def test_cache_logic(profiler):
    profile = ModelProfile(
        model="cached-model",
        reasoning=0.9,
        best_roles=["Purser"]
    )
    profiler._cache_profile(profile)
    cached = profiler.get_cached("cached-model")
    assert cached is not None
    assert cached.reasoning == 0.9


def test_orchestration_score():
    p = ModelProfile(
        model="m", reasoning=1.0, instruction_following=1.0, synthesis_quality=1.0
    )
    assert p.orchestration_score == pytest.approx(1.0)
    weak = ModelProfile(model="w")
    assert weak.orchestration_score == 0.0


def test_select_captain_and_judge():
    profiles = {
        "strong": ModelProfile(
            model="strong", reasoning=0.9, instruction_following=0.9,
            synthesis_quality=0.6,
        ),
        "synthesizer": ModelProfile(
            model="synthesizer", reasoning=0.7, instruction_following=0.7,
            synthesis_quality=0.95,
        ),
    }
    # Captain = highest composite orchestration score.
    assert ModelProfiler.select_captain(profiles) == "strong"
    # Judge = best synthesizer.
    assert ModelProfiler.select_judge(profiles) == "synthesizer"


def test_select_captain_empty():
    assert ModelProfiler.select_captain({}) is None
    assert ModelProfiler.select_judge({}) is None

