"""Tests for the Cost & Efficiency Engine (SHIP_PRD_V2 §10)."""
from __future__ import annotations

import pytest

from straw_hats.config.settings import CostConfig
from straw_hats.features.cost import (
    BudgetExceeded,
    CostLedger,
    DifficultyClassifier,
    ModelPrice,
    PriceBook,
    TaskDifficulty,
    estimate_tokens,
)


# ---------------------------------------------------------------------------
# Difficulty classifier
# ---------------------------------------------------------------------------

class TestDifficultyClassifier:
    def setup_method(self) -> None:
        self.clf = DifficultyClassifier()

    def test_trivial_keywords(self) -> None:
        assert self.clf.classify("reformat this JSON") == TaskDifficulty.TRIVIAL
        assert self.clf.classify("rename the variable") == TaskDifficulty.TRIVIAL

    def test_simple_keywords(self) -> None:
        assert self.clf.classify("summarize this article") == TaskDifficulty.SIMPLE

    def test_moderate_keywords(self) -> None:
        assert self.clf.classify("implement a login function") == TaskDifficulty.MODERATE

    def test_hard_keywords(self) -> None:
        assert self.clf.classify("design the system architecture") == TaskDifficulty.HARD
        assert self.clf.classify("compare these three strategies") == TaskDifficulty.HARD

    def test_critical_keywords(self) -> None:
        assert self.clf.classify("is this auth flow secure?") == TaskDifficulty.CRITICAL
        assert self.clf.classify("review this contract clause") == TaskDifficulty.CRITICAL

    def test_security_beats_trivial(self) -> None:
        # "reformat" is trivial, but the security signal dominates.
        assert (
            self.clf.classify("reformat this security policy")
            == TaskDifficulty.CRITICAL
        )

    def test_flags_force_critical(self) -> None:
        assert self.clf.classify("x", is_synthesis=True) == TaskDifficulty.CRITICAL
        assert self.clf.classify("x", is_security=True) == TaskDifficulty.CRITICAL

    def test_length_fallback(self) -> None:
        assert self.clf.classify("hello there") == TaskDifficulty.TRIVIAL
        long = " ".join(["word"] * 40)
        assert self.clf.classify(long) == TaskDifficulty.MODERATE


# ---------------------------------------------------------------------------
# Pricing
# ---------------------------------------------------------------------------

class TestPriceBook:
    def test_estimate_tokens(self) -> None:
        assert estimate_tokens("") == 0
        assert estimate_tokens("a") == 1
        assert estimate_tokens("x" * 40) == 10

    def test_known_model_estimate(self) -> None:
        pb = PriceBook()
        # 1000 in + 1000 out on opus = 0.005 + 0.025
        assert pb.estimate("claude-opus-4-8", 1000, 1000) == pytest.approx(0.030)

    def test_free_local_models(self) -> None:
        pb = PriceBook()
        assert pb.is_free("ollama/llama3.3")
        assert pb.estimate("ollama/llama3.3", 10_000, 10_000) == 0.0

    def test_unknown_model_uses_fallback(self) -> None:
        pb = PriceBook()
        assert pb.estimate("mystery-model", 1000, 0) == pytest.approx(0.001)

    def test_overrides(self) -> None:
        pb = PriceBook(overrides={"x": ModelPrice(input_per_1k=1.0, output_per_1k=2.0)})
        assert pb.estimate("x", 1000, 1000) == pytest.approx(3.0)


# ---------------------------------------------------------------------------
# Ledger
# ---------------------------------------------------------------------------

class TestCostLedger:
    def test_record_and_totals(self) -> None:
        ledger = CostLedger()
        ledger.record("claude-opus-4-8", 1000, 1000, session_id="s1")
        ledger.record("gpt-5-mini", 1000, 1000, session_id="s1")
        assert ledger.total_usd() == pytest.approx(0.030 + 0.0030)
        assert ledger.session_total("s1") == pytest.approx(0.033)
        assert ledger.session_total("s2") == 0.0

    def test_council_total(self) -> None:
        ledger = CostLedger()
        ledger.record("gpt-5", 1000, 1000, council_id="c1")
        ledger.record("gpt-5", 1000, 1000, council_id="c1")
        assert ledger.council_total("c1") == pytest.approx(2 * 0.020)

    def test_savings_tracking(self) -> None:
        ledger = CostLedger()
        # Ran on mini instead of the opus baseline.
        entry = ledger.record(
            "gpt-5-mini", 1000, 1000, baseline_model="claude-opus-4-8"
        )
        assert entry.saved == pytest.approx(0.030 - 0.0030)
        assert ledger.savings_total() == pytest.approx(0.027)

    def test_no_savings_when_same_model(self) -> None:
        ledger = CostLedger()
        entry = ledger.record("gpt-5", 1000, 1000, baseline_model="gpt-5")
        assert entry.saved == 0.0

    def test_per_council_cap_enforcement(self) -> None:
        ledger = CostLedger(config=CostConfig(per_council_cap=0.05))
        ledger.record("gpt-5", 1000, 1000, council_id="c1")  # 0.020
        assert not ledger.council_would_exceed("c1", 0.02)
        assert ledger.council_would_exceed("c1", 0.04)
        with pytest.raises(BudgetExceeded):
            ledger.assert_council_within_cap("c1", 0.04)

    def test_cap_disabled_when_zero(self) -> None:
        ledger = CostLedger(config=CostConfig(per_council_cap=0))
        assert not ledger.council_would_exceed("c1", 9999.0)

    def test_monthly_over_budget(self) -> None:
        ledger = CostLedger(config=CostConfig(monthly_budget=0.01))
        ledger.record("claude-opus-4-8", 1000, 1000)  # 0.030 > 0.01
        assert ledger.monthly_over_budget()

    def test_estimate_council(self) -> None:
        ledger = CostLedger()
        # 2 participants, 1 fan-out + 1 debate round = 2 passes.
        est = ledger.estimate_council(["gpt-5", "gpt-5"], 1000, 1000, rounds=1)
        assert est == pytest.approx(2 * 0.020 * 2)

    def test_plunder_report(self) -> None:
        ledger = CostLedger()
        ledger.record(
            "gpt-5-mini", 1000, 1000,
            baseline_model="claude-opus-4-8", difficulty=TaskDifficulty.TRIVIAL,
        )
        ledger.record("claude-opus-4-8", 1000, 1000, difficulty=TaskDifficulty.CRITICAL)
        report = ledger.plunder_report()
        assert report.call_count == 2
        assert report.routed_cheap_count == 1
        assert report.by_difficulty == {"trivial": 1, "critical": 1}
        assert report.total_saved == pytest.approx(0.027)
        assert set(report.by_model_spend) == {"gpt-5-mini", "claude-opus-4-8"}
