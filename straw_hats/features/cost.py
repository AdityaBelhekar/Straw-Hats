"""Cost & Efficiency Engine (SHIP_PRD_V2 §10).

Three responsibilities:

1. **Difficulty classification** — estimate how hard a task is (trivial →
   critical) so the Captain can route cheap work to cheap models.
2. **Cost ledger** — record every model call's token spend + USD, keep running
   totals per session and per council, and enforce budget caps.
3. **Savings ("plunder") tracking** — when a task runs on a cheaper model
   instead of the flagship, record the delta saved and summarize it.

Pricing here is estimate-only. Providers don't return usage today, so callers
pass token counts (or use :func:`estimate_tokens`); actuals can replace
estimates later without changing this API.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from straw_hats.config.settings import CostConfig
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.cost")


# ---------------------------------------------------------------------------
# Difficulty classification
# ---------------------------------------------------------------------------

class TaskDifficulty(str, Enum):
    """How hard a task is — drives which cost tier of model handles it."""

    TRIVIAL = "trivial"
    SIMPLE = "simple"
    MODERATE = "moderate"
    HARD = "hard"
    CRITICAL = "critical"


# Keyword signals, checked most-severe first. Order matters: a task that says
# "reformat this security policy" is about reformatting, but the CRITICAL
# security signal wins because getting it wrong is expensive.
_CRITICAL_SIGNALS = (
    "security", "vulnerabilit", "exploit", "auth", "cryptograph", "legal",
    "contract", "medical", "diagnos", "financial", "compliance", "is it safe",
    "production incident", "data loss",
)
_HARD_SIGNALS = (
    "architect", "design the", "system design", "trade-off", "tradeoff",
    "strategy", "analyze", "analyse", "compare", "evaluate", "reasoning",
    "prove", "optimi", "scal", "migrat", "research",
)
_MODERATE_SIGNALS = (
    "function", "implement", "refactor", "write a", "build a", "endpoint",
    "explain", "debug", "fix the", "test", "schema",
)
_SIMPLE_SIGNALS = (
    "summar", "shorten", "boilerplate", "list ", "outline", "draft",
    "rephrase", "translate",
)
_TRIVIAL_SIGNALS = (
    "reformat", "format", "rename", "extract", "lowercase", "uppercase",
    "capitalize", "sort ", "count ", "json", "csv", "indent", "prettify",
)


class DifficultyClassifier:
    """Heuristic task-difficulty estimator.

    Deterministic and dependency-free so it's cheap to run on every prompt and
    easy to test. It is intentionally conservative: when signals are absent it
    falls back to length, and unknown-but-long prompts lean ``MODERATE`` rather
    than ``TRIVIAL`` so real work is never under-resourced.
    """

    def classify(
        self,
        task: str,
        *,
        is_synthesis: bool = False,
        is_security: bool = False,
    ) -> TaskDifficulty:
        """Return the estimated :class:`TaskDifficulty` for *task*.

        Args:
            task: The prompt / sub-task text.
            is_synthesis: Force CRITICAL — final Council synthesis is always
                routed to the strongest model (SHIP_PRD_V2 §10.2).
            is_security: Force CRITICAL — security judgments never go cheap.
        """
        if is_synthesis or is_security:
            return TaskDifficulty.CRITICAL

        text = task.lower()

        if any(sig in text for sig in _CRITICAL_SIGNALS):
            return TaskDifficulty.CRITICAL
        if any(sig in text for sig in _HARD_SIGNALS):
            return TaskDifficulty.HARD
        if any(sig in text for sig in _MODERATE_SIGNALS):
            return TaskDifficulty.MODERATE
        if any(sig in text for sig in _TRIVIAL_SIGNALS):
            return TaskDifficulty.TRIVIAL
        if any(sig in text for sig in _SIMPLE_SIGNALS):
            return TaskDifficulty.SIMPLE

        # No keyword signal — fall back to length.
        words = len(text.split())
        if words <= 6:
            return TaskDifficulty.TRIVIAL
        if words <= 20:
            return TaskDifficulty.SIMPLE
        return TaskDifficulty.MODERATE


# ---------------------------------------------------------------------------
# Pricing
# ---------------------------------------------------------------------------

def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token). Never returns 0 for non-empty."""
    if not text:
        return 0
    return max(1, len(text) // 4)


class ModelPrice(BaseModel):
    """USD price per 1,000 tokens, split by direction."""

    input_per_1k: float = 0.0
    output_per_1k: float = 0.0


class PriceBook:
    """Model → price lookup with a safe fallback for unknown models."""

    # A small built-in table; override via config/profiles as needed. Prices are
    # illustrative USD/1k-token figures, not a live feed.
    DEFAULT_PRICES: dict[str, ModelPrice] = {
        "claude-opus-4-8": ModelPrice(input_per_1k=0.005, output_per_1k=0.025),
        "claude-sonnet-5": ModelPrice(input_per_1k=0.003, output_per_1k=0.015),
        "claude-haiku-4-5": ModelPrice(input_per_1k=0.0008, output_per_1k=0.004),
        "gpt-5": ModelPrice(input_per_1k=0.005, output_per_1k=0.015),
        "gpt-5-mini": ModelPrice(input_per_1k=0.0006, output_per_1k=0.0024),
        "gpt-4o-mini": ModelPrice(input_per_1k=0.00015, output_per_1k=0.0006),
        "gemini-3-flash": ModelPrice(input_per_1k=0.0002, output_per_1k=0.0008),
        "gemini-3-pro": ModelPrice(input_per_1k=0.0035, output_per_1k=0.0105),
        "deepseek-v4": ModelPrice(input_per_1k=0.0003, output_per_1k=0.0012),
    }
    # Local/self-hosted models are free at the margin.
    FREE_PREFIXES = ("ollama/", "ollama:", "lmstudio/", "local/", "vllm/")
    UNKNOWN_PRICE = ModelPrice(input_per_1k=0.001, output_per_1k=0.003)

    def __init__(self, overrides: dict[str, ModelPrice] | None = None) -> None:
        self._prices: dict[str, ModelPrice] = dict(self.DEFAULT_PRICES)
        if overrides:
            self._prices.update(overrides)

    def is_free(self, model: str) -> bool:
        return model.lower().startswith(self.FREE_PREFIXES)

    def price_for(self, model: str) -> ModelPrice:
        if self.is_free(model):
            return ModelPrice()
        return self._prices.get(model, self.UNKNOWN_PRICE)

    def estimate(self, model: str, tokens_in: int, tokens_out: int) -> float:
        """USD cost for *tokens_in*/*tokens_out* on *model*."""
        price = self.price_for(model)
        return (
            (tokens_in / 1000.0) * price.input_per_1k
            + (tokens_out / 1000.0) * price.output_per_1k
        )


# ---------------------------------------------------------------------------
# Ledger
# ---------------------------------------------------------------------------

class BudgetExceeded(Exception):
    """Raised when a call would breach a hard budget cap."""


class LedgerEntry(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model: str
    tokens_in: int
    tokens_out: int
    usd: float
    session_id: str | None = None
    council_id: str | None = None
    difficulty: TaskDifficulty | None = None
    # Set when this call ran on a cheaper model than the flagship; used to
    # compute plunder savings.
    baseline_model: str | None = None
    baseline_usd: float = 0.0

    @property
    def saved(self) -> float:
        return max(0.0, self.baseline_usd - self.usd)


class PlunderReport(BaseModel):
    """Savings summary (SHIP_PRD_V2 §10.5)."""

    total_spent: float = 0.0
    total_saved: float = 0.0
    call_count: int = 0
    routed_cheap_count: int = 0            # calls that beat the flagship baseline
    by_difficulty: dict[str, int] = Field(default_factory=dict)
    by_model_spend: dict[str, float] = Field(default_factory=dict)


class AnalyticsReport(BaseModel):
    """Deeper plunder analytics for the dashboard (SHIP_PRD_V2 §10.5, §21).

    Extends the headline :class:`PlunderReport` with efficiency ratios, budget
    burn, token totals, and time/council/difficulty spend breakdowns.
    """

    # Headline figures (mirror PlunderReport for a single fetch).
    total_spent: float = 0.0
    total_saved: float = 0.0
    call_count: int = 0
    routed_cheap_count: int = 0

    # Efficiency ratios (0.0–1.0).
    savings_rate: float = 0.0          # saved / (spent + saved)
    cheap_routed_rate: float = 0.0     # cheap-routed calls / all calls
    avg_cost_per_call: float = 0.0

    # Token totals.
    tokens_in: int = 0
    tokens_out: int = 0

    # Budget burn.
    monthly_budget: float | None = None
    budget_used_pct: float | None = None   # spent / budget (may exceed 1.0)

    # Breakdowns.
    by_model_spend: dict[str, float] = Field(default_factory=dict)
    by_difficulty_spend: dict[str, float] = Field(default_factory=dict)
    by_council_spend: dict[str, float] = Field(default_factory=dict)
    spend_by_day: dict[str, float] = Field(default_factory=dict)  # YYYY-MM-DD → usd


class CostLedger:
    """Append-only record of model spend with budget enforcement.

    In-memory for now; persistence lands with Council Memory (Part 8). The API
    is storage-agnostic so that swap is invisible to callers.
    """

    def __init__(
        self,
        pricebook: PriceBook | None = None,
        config: CostConfig | None = None,
    ) -> None:
        self.pricebook = pricebook or PriceBook()
        self.config = config or CostConfig()
        self._entries: list[LedgerEntry] = []

    # -- recording ---------------------------------------------------------

    def record(
        self,
        model: str,
        tokens_in: int,
        tokens_out: int,
        *,
        session_id: str | None = None,
        council_id: str | None = None,
        difficulty: TaskDifficulty | None = None,
        baseline_model: str | None = None,
    ) -> LedgerEntry:
        """Record a completed model call and return its ledger entry.

        If *baseline_model* is given (the model that *would* have run this work
        by default, e.g. the Captain), the savings versus that model are stored.
        """
        usd = self.pricebook.estimate(model, tokens_in, tokens_out)
        baseline_usd = 0.0
        if baseline_model and baseline_model != model:
            baseline_usd = self.pricebook.estimate(
                baseline_model, tokens_in, tokens_out
            )
        entry = LedgerEntry(
            model=model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            usd=usd,
            session_id=session_id,
            council_id=council_id,
            difficulty=difficulty,
            baseline_model=baseline_model,
            baseline_usd=baseline_usd,
        )
        self._entries.append(entry)
        return entry

    # -- totals ------------------------------------------------------------

    @property
    def entries(self) -> list[LedgerEntry]:
        return list(self._entries)

    def total_usd(self) -> float:
        return sum(e.usd for e in self._entries)

    def session_total(self, session_id: str) -> float:
        return sum(e.usd for e in self._entries if e.session_id == session_id)

    def council_total(self, council_id: str) -> float:
        return sum(e.usd for e in self._entries if e.council_id == council_id)

    def savings_total(self) -> float:
        return sum(e.saved for e in self._entries)

    # -- budgets -----------------------------------------------------------

    def council_would_exceed(self, council_id: str, prospective_usd: float) -> bool:
        """True if adding *prospective_usd* would breach the per-council cap."""
        cap = self.config.per_council_cap
        if cap is None or cap <= 0:
            return False
        return self.council_total(council_id) + prospective_usd > cap

    def assert_council_within_cap(
        self, council_id: str, prospective_usd: float
    ) -> None:
        """Raise :class:`BudgetExceeded` if the per-council cap would break."""
        if self.council_would_exceed(council_id, prospective_usd):
            spent = self.council_total(council_id)
            raise BudgetExceeded(
                f"Council {council_id}: ${spent:.4f} spent + "
                f"${prospective_usd:.4f} would exceed cap "
                f"${self.config.per_council_cap:.2f}"
            )

    def monthly_over_budget(self) -> bool:
        """True if lifetime spend exceeds the soft monthly budget (if set)."""
        budget = self.config.monthly_budget
        return budget is not None and self.total_usd() > budget

    # -- estimation --------------------------------------------------------

    def estimate_council(
        self,
        participants: list[str],
        tokens_in_each: int,
        tokens_out_each: int,
        rounds: int = 1,
    ) -> float:
        """Projected USD for a council before it runs (SHIP_PRD_V2 §10.3).

        Charges each participant for the fan-out plus *rounds* of debate, i.e.
        ``(1 + rounds)`` passes over the same token budget.
        """
        passes = 1 + max(0, rounds)
        return sum(
            self.pricebook.estimate(m, tokens_in_each, tokens_out_each) * passes
            for m in participants
        )

    # -- reporting ---------------------------------------------------------

    def plunder_report(self) -> PlunderReport:
        report = PlunderReport(
            total_spent=self.total_usd(),
            total_saved=self.savings_total(),
            call_count=len(self._entries),
        )
        for e in self._entries:
            if e.saved > 0:
                report.routed_cheap_count += 1
            if e.difficulty is not None:
                key = e.difficulty.value
                report.by_difficulty[key] = report.by_difficulty.get(key, 0) + 1
            report.by_model_spend[e.model] = (
                report.by_model_spend.get(e.model, 0.0) + e.usd
            )
        return report
