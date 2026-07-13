"""Council data models (SHIP_PRD_V2 §8).

These are the first-class records the whole engine passes around. Reports are
parsed tolerantly: models rarely follow an output format perfectly, so parsing
never fails — worst case the whole response becomes the summary.
"""
from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field

# Matches a "[confidence: 0.8]" style annotation in a finding line. Module-level
# so pydantic doesn't treat it as a model private attribute.
_CONF_RE = re.compile(r"confidence[:\s]*([01](?:\.\d+)?)", re.IGNORECASE)


class Claim(BaseModel):
    """A single finding/claim in a research report."""

    statement: str
    confidence: float = 0.5           # 0.0–1.0
    sources: list[str] = Field(default_factory=list)


class Rubric(BaseModel):
    """What a good answer to the objective must contain."""

    criteria: list[str] = Field(default_factory=list)


class CouncilObjective(BaseModel):
    """The Captain's reframing of the user's prompt into a shared objective."""

    original_prompt: str
    objective: str
    rubric: Rubric = Field(default_factory=Rubric)


class ResearchReport(BaseModel):
    """One participant's independent (blind) research output."""

    model: str
    summary: str = ""
    findings: list[Claim] = Field(default_factory=list)
    recommendation: str = ""
    raw: str = ""
    error: str | None = None
    tokens_in: int = 0
    tokens_out: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None

    @classmethod
    def parse(cls, model: str, raw: str) -> "ResearchReport":
        """Parse a model's free-text response into a structured report.

        Recognizes an optional ``SUMMARY:`` / ``FINDINGS:`` / ``RECOMMENDATION:``
        layout with ``[confidence: 0.8]`` annotations, and degrades gracefully:
        anything it can't structure is preserved in ``summary``/``raw``.
        """
        report = cls(model=model, raw=raw)
        text = raw.strip()

        # Detect a provider error sentinel from LiteLLMProvider.
        if text.startswith("[Error"):
            report.error = text
            return report

        summary = _section(text, "SUMMARY")
        recommendation = _section(text, "RECOMMENDATION")
        findings_block = _section(text, "FINDINGS")

        report.summary = summary or (text if not findings_block else "")
        report.recommendation = recommendation

        if findings_block:
            for line in findings_block.splitlines():
                line = line.strip().lstrip("-*•").strip()
                if not line:
                    continue
                conf_match = _CONF_RE.search(line)
                confidence = float(conf_match.group(1)) if conf_match else 0.5
                statement = _CONF_RE.sub("", line)
                statement = statement.strip(" []()").rstrip(" [](),")
                if statement:
                    report.findings.append(
                        Claim(statement=statement, confidence=confidence)
                    )
        return report


class FanOutResult(BaseModel):
    """Outcome of Stage 1 — every participant's report plus cost bookkeeping."""

    council_id: str
    objective: CouncilObjective
    reports: list[ResearchReport] = Field(default_factory=list)
    participants: list[str] = Field(default_factory=list)
    estimated_cost: float = 0.0
    actual_cost: float = 0.0
    aborted: bool = False
    abort_reason: str | None = None

    @property
    def ok_reports(self) -> list[ResearchReport]:
        return [r for r in self.reports if r.ok]


# ---------------------------------------------------------------------------
# Stage 2 — Cross-examination (debate)
# ---------------------------------------------------------------------------

class Challenge(BaseModel):
    """One model's objection to a specific claim."""

    claim: str
    reason: str = ""
    confidence: float = 0.5


class Critique(BaseModel):
    """One model's cross-examination output for a debate round."""

    model: str
    agreements: list[str] = Field(default_factory=list)
    challenges: list[Challenge] = Field(default_factory=list)
    revisions: list[str] = Field(default_factory=list)
    raw: str = ""
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None

    @classmethod
    def parse(cls, model: str, raw: str) -> "Critique":
        """Parse a cross-examination response.

        Expects ``AGREEMENTS:`` / ``CHALLENGES:`` / ``REVISIONS:`` blocks, with
        each challenge as ``<claim> :: <reason> [confidence: 0.x]``. Tolerant:
        missing blocks are simply empty.
        """
        crit = cls(model=model, raw=raw)
        text = (raw or "").strip()
        if text.startswith("[Error"):
            crit.error = text
            return crit

        headers = ("AGREEMENTS", "CHALLENGES", "REVISIONS")
        crit.agreements = _bullets(_block(text, "AGREEMENTS", headers))
        crit.revisions = _bullets(_block(text, "REVISIONS", headers))
        for line in _bullets(_block(text, "CHALLENGES", headers)):
            conf_match = _CONF_RE.search(line)
            confidence = float(conf_match.group(1)) if conf_match else 0.5
            body = _CONF_RE.sub("", line).strip(" []()")
            claim, _, reason = body.partition("::")
            claim = claim.strip()
            if claim:
                crit.challenges.append(
                    Challenge(
                        claim=claim, reason=reason.strip(), confidence=confidence
                    )
                )
        return crit


class ContestedPoint(BaseModel):
    """A claim that at least one model disputed — the crux to be voted on."""

    statement: str
    challengers: list[str] = Field(default_factory=list)


class DebateResult(BaseModel):
    """Outcome of Stage 2 — critiques per round + the extracted contested points."""

    council_id: str
    rounds: list[list[Critique]] = Field(default_factory=list)
    contested_points: list[ContestedPoint] = Field(default_factory=list)
    converged: bool = False
    challenge_counts: list[int] = Field(default_factory=list)  # per round
    sycophancy_flag: bool = False  # consensus that only held until pushed

    @property
    def num_rounds(self) -> int:
        return len(self.rounds)


# ---------------------------------------------------------------------------
# Stage 3 — Vote
# ---------------------------------------------------------------------------

class Stance(str, Enum):
    AGREE = "agree"
    DISAGREE = "disagree"
    ABSTAIN = "abstain"


class Vote(BaseModel):
    model: str
    stance: Stance
    rationale: str = ""
    confidence: float = 0.5
    weight: float = 1.0     # capability weight applied during tally


class ContestedOutcome(BaseModel):
    """Tally + resolution for one contested point."""

    point: ContestedPoint
    votes: list[Vote] = Field(default_factory=list)
    agree_weight: float = 0.0
    disagree_weight: float = 0.0
    abstain_weight: float = 0.0
    # Equal-weight counts, shown alongside so users can see if weighting mattered.
    agree_count: int = 0
    disagree_count: int = 0
    abstain_count: int = 0
    consensus: Stance = Stance.ABSTAIN
    dissent: list[str] = Field(default_factory=list)   # models on the losing side


class VoteResult(BaseModel):
    """Outcome of Stage 3 — every contested point resolved."""

    council_id: str
    weighting: str = "capability"     # equal | capability
    outcomes: list[ContestedOutcome] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Stage 4 — Synthesis + the openable output
# ---------------------------------------------------------------------------

class CouncilResult(BaseModel):
    """The final, openable council output (SHIP_PRD_V2 §8.6).

    ``final_answer`` is the single reconciled answer the user sees by default;
    everything else is the "Open the Council" detail: reports, debate, votes,
    the consensus meter, and the preserved dissent.
    """

    council_id: str
    objective: CouncilObjective
    final_answer: str = ""
    consensus_meter: float = 1.0      # 0.0–1.0; higher = stronger agreement
    participants: list[str] = Field(default_factory=list)
    reports: list[ResearchReport] = Field(default_factory=list)
    debate: DebateResult | None = None
    votes: VoteResult | None = None
    dissent: list[str] = Field(default_factory=list)   # preserved minority views
    estimated_cost: float = 0.0
    actual_cost: float = 0.0
    aborted: bool = False
    abort_reason: str | None = None


def consensus_from_votes(outcomes: list[ContestedOutcome]) -> float:
    """Consensus meter: mean decisiveness across contested points.

    No contested points → 1.0 (nothing was disputed). Otherwise each point
    contributes ``winning_weight / (agree + disagree)`` — a knife-edge split is
    0.5, unanimous is 1.0 — and the mean is returned.
    """
    if not outcomes:
        return 1.0
    margins = []
    for o in outcomes:
        decided = o.agree_weight + o.disagree_weight
        if decided <= 0:
            margins.append(0.5)   # everyone abstained — maximal uncertainty
        else:
            margins.append(max(o.agree_weight, o.disagree_weight) / decided)
    return sum(margins) / len(margins)


def _section(text: str, header: str) -> str:
    """Extract a report block under ``HEADER:`` up to the next known header/EOF."""
    return _block(text, header, ("SUMMARY", "FINDINGS", "RECOMMENDATION", "SOURCES"))


def _block(text: str, header: str, headers: tuple[str, ...]) -> str:
    """Extract the block under ``header:`` up to the next header in *headers*/EOF."""
    others = "|".join(h for h in headers if h != header)
    stop = rf"(?=\n\s*(?:{others})\s*:|\Z)" if others else r"(?=\Z)"
    # Only eat inline spaces after the colon — never the newline, or an empty
    # block would swallow the following header.
    pattern = re.compile(
        rf"{header}\s*:[ \t]*(.*?){stop}",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else ""


def _bullets(block: str) -> list[str]:
    """Split a block into non-empty bullet/line items."""
    items = []
    for line in block.splitlines():
        line = line.strip().lstrip("-*•").strip()
        if line:
            items.append(line)
    return items


def normalize_claim(text: str) -> str:
    """Normalize a claim for near-duplicate matching (lowercase, alnum words)."""
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))
