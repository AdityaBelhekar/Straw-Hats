"""Model Profiler — benchmark models and build capability profiles."""
from __future__ import annotations
import time, json
from pathlib import Path
from pydantic import BaseModel
from straw_hats.providers.base import BaseProvider, CompletionRequest, Message
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.profiler")

class ModelProfile(BaseModel):
    model: str
    reasoning: float = 0.0       # 0.0-1.0
    code_quality: float = 0.0
    speed: float = 0.0           # Normalized (higher = faster)
    instruction_following: float = 0.0
    review_accuracy: float = 0.0
    # v0.2 Council dimensions (SHIP_PRD_V2 §11)
    research_depth: float = 0.0      # thoroughness of independent research
    synthesis_quality: float = 0.0   # ability to reconcile inputs into one answer
    cost_per_1k_tokens: float = 0.0
    cost_per_1k_tokens_in: float = 0.0
    cost_per_1k_tokens_out: float = 0.0
    best_roles: list[str] = []
    avoid_roles: list[str] = []
    best_for: list[str] = []     # e.g. ["captain", "judge", "hard_reasoning"]
    avoid_for: list[str] = []    # e.g. ["high_volume_trivial"]

    @property
    def orchestration_score(self) -> float:
        """Composite score used to appoint the Captain (SHIP_PRD_V2 §9.1).

        Weighted toward the traits an orchestrator needs: reasoning to route
        and decompose, instruction-following to stay on-rails, and synthesis to
        reconcile a Council into one answer.
        """
        return (
            0.4 * self.reasoning
            + 0.3 * self.instruction_following
            + 0.3 * self.synthesis_quality
        )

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
    RESEARCH_TASK = (
        "Name at least four distinct factors to consider when choosing a "
        "database for a new application. Answer as a numbered list, one factor "
        "per line."
    )
    SYNTHESIS_TASK = (
        "Report 1 concludes PostgreSQL is the safest choice. Report 2 concludes "
        "MongoDB is better for rapid iteration. They conflict. Give ONE "
        "reconciled recommendation and start it with the word 'Overall'."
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

        # 6. Research depth — count distinct listed factors (SHIP_PRD_V2 §11)
        profile.research_depth = await self._run_task(
            provider, model, self.RESEARCH_TASK, self._score_research
        )

        # 7. Synthesis quality — did it reconcile the two reports into one call?
        profile.synthesis_quality = await self._run_task(
            provider, model, self.SYNTHESIS_TASK, self._score_synthesis
        )

        # Suggest roles + Council fitness based on scores
        profile.best_roles = self._suggest_roles(profile)
        profile.best_for, profile.avoid_for = self._suggest_council_fitness(profile)
        self._cache_profile(profile)
        log.info(f"Profile complete: {model} → best roles: {profile.best_roles}")
        return profile

    @staticmethod
    def _score_research(response: str) -> float:
        """Score research depth by the number of distinct listed factors."""
        lines = [ln.strip() for ln in response.splitlines() if ln.strip()]
        factors = [
            ln for ln in lines
            if ln[0].isdigit() or ln[0] in "-*•"
        ] or lines
        return min(1.0, len(factors) / 4.0)

    @staticmethod
    def _score_synthesis(response: str) -> float:
        """Score synthesis by whether it produced one reconciled recommendation."""
        text = response.lower()
        markers = ("overall", "therefore", "recommend", "conclusion", "choose")
        return 1.0 if any(m in text for m in markers) else 0.3

    def _suggest_council_fitness(
        self, p: ModelProfile
    ) -> tuple[list[str], list[str]]:
        """Derive ``best_for`` / ``avoid_for`` tags for Council/Captain use."""
        best: list[str] = []
        avoid: list[str] = []
        if p.orchestration_score >= 0.8:
            best.append("captain")
        if p.synthesis_quality >= 0.8:
            best.append("judge")
        if p.reasoning >= 0.8:
            best.append("hard_reasoning")
        if p.research_depth >= 0.7:
            best.append("research")
        if p.synthesis_quality >= 0.7:
            best.append("synthesis")
        # Expensive or slow models are a poor fit for high-volume cheap work.
        if p.cost_per_1k_tokens_out >= 0.02 or p.speed < 0.4:
            avoid.append("high_volume_trivial")
        return best, avoid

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

    # ------------------------------------------------------------------
    # Captain / judge selection (SHIP_PRD_V2 §9.1)
    # ------------------------------------------------------------------

    @staticmethod
    def select_captain(profiles: dict[str, ModelProfile]) -> str | None:
        """Return the model with the highest composite orchestration score."""
        if not profiles:
            return None
        return max(
            profiles.values(), key=lambda p: p.orchestration_score
        ).model

    @staticmethod
    def select_judge(profiles: dict[str, ModelProfile]) -> str | None:
        """Return the best synthesizer (tie broken by reasoning) for the judge."""
        if not profiles:
            return None
        return max(
            profiles.values(),
            key=lambda p: (p.synthesis_quality, p.reasoning),
        ).model
