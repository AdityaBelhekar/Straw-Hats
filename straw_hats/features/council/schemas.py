"""Council data models (SHIP_PRD_V2 §8).

These are the first-class records the whole engine passes around. Reports are
parsed tolerantly: models rarely follow an output format perfectly, so parsing
never fails — worst case the whole response becomes the summary.
"""
from __future__ import annotations

import re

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


def _section(text: str, header: str) -> str:
    """Extract the block under ``HEADER:`` up to the next known header/EOF."""
    headers = ("SUMMARY", "FINDINGS", "RECOMMENDATION", "SOURCES")
    others = "|".join(h for h in headers if h != header)
    pattern = re.compile(
        rf"{header}\s*:\s*(.*?)(?=\n\s*(?:{others})\s*:|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else ""
