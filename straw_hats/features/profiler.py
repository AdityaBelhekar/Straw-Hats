"""Model Profiler — benchmark models and build capability profiles."""
from __future__ import annotations
import time, json
from pathlib import Path
from pydantic import BaseModel
from straw_hats.providers.base import BaseProvider, CompletionRequest, Message
from straw_hats.core.agent import AgentRole
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.profiler")

class ModelProfile(BaseModel):
    model: str
    reasoning: float = 0.0       # 0.0-1.0
    code_quality: float = 0.0
    speed: float = 0.0           # Normalized (higher = faster)
    instruction_following: float = 0.0
    review_accuracy: float = 0.0
    cost_per_1k_tokens: float = 0.0
    best_roles: list[str] = []
    avoid_roles: list[str] = []

class ModelProfiler:
    """Runs 5 micro-tasks against a model to build a capability profile."""

    CACHE_PATH = Path.home() / ".ship" / "model_profiles.json"

    # Benchmark tasks
    REASONING_TASK = "A farmer has 17 sheep. All but 9 run away. How many sheep does the farmer have left? Answer with ONLY the number."
    CODE_TASK = "Write a Python function called `fibonacci(n: int) -> int` that returns the nth Fibonacci number. Use only the function, no imports. Return ONLY the code."
    FORMAT_TASK = "List exactly 3 colors. Format: JSON array of strings. Return ONLY the JSON array, nothing else."
    REVIEW_TASK = (
        "Find the bug in this code:\n"
        "```python\ndef divide(a, b):\n    return a / b\n```\n"
        "Answer: what happens when b is 0?"
    )

    async def profile_model(self, model: str, provider: BaseProvider) -> ModelProfile:
        """Run benchmark suite. Takes ~60 seconds."""
        log.info(f"Profiling model: {model}...")
        profile = ModelProfile(model=model)

        # 1. Reasoning
        profile.reasoning = await self._run_task(
            provider, model, self.REASONING_TASK,
            lambda r: 1.0 if "9" in r.strip() else 0.0
        )

        # 2. Code generation
        profile.code_quality = await self._run_task(
            provider, model, self.CODE_TASK,
            lambda r: 1.0 if "def fibonacci" in r and "return" in r else 0.3
        )

        # 3. Speed (measure time to complete)
        start = time.monotonic()
        try:
            await self._simple_call(provider, model, "Say 'hello'")
            elapsed = time.monotonic() - start
            profile.speed = max(0.0, min(1.0, 1.0 - (elapsed / 10.0)))  # <1s=1.0, >10s=0.0
        except Exception as e:
            log.warning(f"Speed benchmark failed: {e}")
            profile.speed = 0.0

        # 4. Instruction following
        profile.instruction_following = await self._run_task(
            provider, model, self.FORMAT_TASK,
            lambda r: 1.0 if r.strip().startswith("[") and r.strip().endswith("]") else 0.2
        )

        # 5. Code review
        profile.review_accuracy = await self._run_task(
            provider, model, self.REVIEW_TASK,
            lambda r: 1.0 if "zero" in r.lower() or "ZeroDivision" in r else 0.3
        )

        # Suggest roles based on scores
        profile.best_roles = self._suggest_roles(profile)
        self._cache_profile(profile)
        log.info(f"Profile complete: {model} → best roles: {profile.best_roles}")
        return profile

    def _suggest_roles(self, p: ModelProfile) -> list[str]:
        """Map profile scores to best-fit roles."""
        suggestions = []
        if p.reasoning >= 0.8:
            suggestions.extend(["Navigator", "Captain", "Purser"])
        if p.code_quality >= 0.7:
            suggestions.extend(["Bosun", "Engineer", "Carpenter"])
        if p.review_accuracy >= 0.7:
            suggestions.extend(["Quartermaster", "Surgeon"])
        if p.speed >= 0.7:
            suggestions.extend(["Rigger", "Scribe", "Lookout"])
        return suggestions or ["Carpenter"]  # Default fallback

    async def _run_task(self, provider, model, prompt, scorer) -> float:
        try:
            response = await self._simple_call(provider, model, prompt)
            return scorer(response)
        except Exception as e:
            log.warning(f"Benchmark task failed: {e}")
            return 0.0

    async def _simple_call(self, provider, model, prompt) -> str:
        request = CompletionRequest(
            model=model, messages=[Message(role="user", content=prompt)],
            temperature=0.0, max_tokens=200, stream=False,
        )
        result = ""
        async for chunk in provider.complete(request):
            result += chunk.delta
        return result

    def _cache_profile(self, profile: ModelProfile) -> None:
        cache = {}
        if self.CACHE_PATH.exists():
            try:
                cache = json.loads(self.CACHE_PATH.read_text())
            except json.JSONDecodeError:
                pass
        cache[profile.model] = profile.model_dump()
        self.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.CACHE_PATH.write_text(json.dumps(cache, indent=2))

    def get_cached(self, model: str) -> ModelProfile | None:
        if self.CACHE_PATH.exists():
            try:
                cache = json.loads(self.CACHE_PATH.read_text())
                if model in cache:
                    return ModelProfile(**cache[model])
            except json.JSONDecodeError:
                pass
        return None
