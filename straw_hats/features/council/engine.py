"""The Council Engine — Stage 1 fan-out (SHIP_PRD_V2 §8.1–8.2).

Frames the user's prompt into a shared objective + rubric, selects participants
under the cost cap, then runs every participant as an independent research agent
**in parallel and blind to one another** so round-1 diversity is genuine.
"""
from __future__ import annotations

import asyncio
import re
import uuid
from typing import TYPE_CHECKING, Awaitable, Callable

from straw_hats.config.settings import CouncilConfig
from straw_hats.core.logging import get_logger
from straw_hats.features.cost import (
    CostLedger,
    PriceBook,
    TaskDifficulty,
    estimate_tokens,
)
from straw_hats.features.council.schemas import (
    ContestedOutcome,
    ContestedPoint,
    CouncilObjective,
    CouncilResult,
    Critique,
    DebateResult,
    FanOutResult,
    ResearchReport,
    Rubric,
    Stance,
    Vote,
    VoteResult,
    consensus_from_votes,
    normalize_claim,
)
from straw_hats.features.council.selection import ParticipantSelector
from straw_hats.features.profiler import ModelProfile
from straw_hats.providers.base import CompletionRequest, Message
from straw_hats.providers.registry import ProviderRegistry

if TYPE_CHECKING:
    from straw_hats.features.council.memory import CouncilStore

log = get_logger("straw_hats.features.council.engine")

_FRAME_SYSTEM = (
    "You are the Captain of a research council. Reframe the user's request into "
    "one precise, self-contained objective the whole council will investigate, "
    "and a short rubric of what a good answer must contain.\n"
    "Respond in exactly this format:\n"
    "OBJECTIVE: <one clear sentence>\n"
    "RUBRIC:\n- <criterion>\n- <criterion>\n- <criterion>"
)

_RESEARCH_SYSTEM = (
    "You are an independent expert researcher on a council. You are working "
    "ALONE and cannot see any other researcher's work — do not speculate about "
    "them. Investigate the objective honestly and thoroughly.\n"
    "Respond in exactly this format:\n"
    "SUMMARY: <one paragraph>\n"
    "FINDINGS:\n- <finding> [confidence: 0.0-1.0]\n- <finding> [confidence: ...]\n"
    "RECOMMENDATION: <one sentence>"
)

_DEBATE_SYSTEM = (
    "You are on a research council reviewing anonymized reports from the other "
    "researchers (identities hidden). Be a rigorous critic: you MUST challenge "
    "at least one specific claim you find weakest — agreeing with everything is "
    "not allowed. Also note anything you would revise in your own view.\n"
    "Respond in exactly this format:\n"
    "AGREEMENTS:\n- <point of agreement>\n"
    "CHALLENGES:\n- <claim you dispute> :: <why it may be wrong> [confidence: 0.x]\n"
    "REVISIONS:\n- <what you now change in your own view>"
)

_DEBATE_REFINE_SYSTEM = (
    "You are on a research council in a LATER debate round. You can see the "
    "anonymized reports AND the challenges already raised so far. Weigh those "
    "challenges honestly.\n"
    "ANTI-SYCOPHANCY RULE: do NOT drop a challenge or switch to agreement just "
    "to reduce friction or match the group. Concede a point only when there is "
    "specific evidence that changes your mind — and say what that evidence is. "
    "If a prior challenge still stands, restate it. Manufacturing consensus is a "
    "failure, not a success.\n"
    "Respond in exactly this format:\n"
    "AGREEMENTS:\n- <point of agreement>\n"
    "CHALLENGES:\n- <claim you dispute> :: <why it may be wrong> [confidence: 0.x]\n"
    "REVISIONS:\n- <what you now change in your own view, with the evidence>"
)

_VOTE_SYSTEM = (
    "You are voting on a single contested claim on a research council. Judge "
    "whether the claim is correct.\n"
    "Respond in exactly this format:\n"
    "VOTE: AGREE|DISAGREE|ABSTAIN\n"
    "RATIONALE: <one sentence>\n"
    "CONFIDENCE: 0.0-1.0"
)

_JUDGE_SYSTEM = (
    "You are the judge of a research council. Using ONLY the researchers' "
    "reports, the debate, and the vote outcomes below, write ONE final answer "
    "for the user. Adopt the consensus, integrate the best-supported points, "
    "explicitly resolve each contested point (state the winning position and "
    "why), and preserve any important minority view in a short caveat.\n"
    "CRITICAL GUARDRAIL: do not introduce any claim that did not appear in the "
    "reports or debate. You reconcile — you do not invent. Do not reward "
    "hedging; prefer substance over caveats."
)


class CouncilEngine:
    """Runs the Council pipeline. Part 5 implements the fan-out stage."""

    def __init__(
        self,
        registry: ProviderRegistry,
        *,
        captain_model: str,
        council: CouncilConfig | None = None,
        cost_ledger: CostLedger | None = None,
        profiles: dict[str, ModelProfile] | None = None,
        pricebook: PriceBook | None = None,
        store: "CouncilStore | None" = None,
        max_tokens: int = 800,
    ) -> None:
        self.registry = registry
        self.captain_model = captain_model
        self.council = council or CouncilConfig()
        self.store = store
        self.pricebook = pricebook or (
            cost_ledger.pricebook if cost_ledger else PriceBook()
        )
        self.cost_ledger = cost_ledger or CostLedger(pricebook=self.pricebook)
        self.profiles = profiles or {}
        self.max_tokens = max_tokens
        self.selector = ParticipantSelector(
            self.council, self.pricebook, self.profiles
        )
        self._nominal_in = 1200  # objective + rubric + format instructions
        # Live-progress hook, set for the duration of run(). One council at a
        # time per engine instance — create a fresh engine per concurrent run.
        self._emit_cb: Callable[[dict], Awaitable[None]] | None = None

    async def _sos(
        self, council_id: str, kind: str, reason: str, actions: list[str]
    ) -> None:
        """Raise an in-app distress signal (SHIP_PRD_V2 §16.3)."""
        log.warning(f"SOS [{kind}] council {council_id}: {reason}")
        await self._emit(
            "sos", council_id, kind=kind, reason=reason, actions=actions
        )

    async def _emit(self, event_type: str, council_id: str, **data) -> None:
        """Forward a live progress event, if a listener is attached.

        Every event carries the running per-council spend so the UI can tick a
        live cost meter against the pre-run estimate.
        """
        if self._emit_cb is not None:
            await self._emit_cb(
                {
                    "type": event_type,
                    "council_id": council_id,
                    "cost": self.cost_ledger.council_total(council_id),
                    **data,
                }
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def convene_fanout(
        self,
        prompt: str,
        available_models: list[str] | None = None,
        council_id: str | None = None,
        seed_hint: str = "",
    ) -> FanOutResult:
        """Frame the objective, pick participants, and run blind research."""
        council_id = council_id or uuid.uuid4().hex[:12]
        models = (
            available_models
            if available_models is not None
            else self.registry.list_models()
        )
        participants = self.selector.select(models)
        objective = await self.frame_objective(prompt, seed_hint=seed_hint)
        await self._emit(
            "objective_framed", council_id,
            objective=objective.objective, rubric=objective.rubric.criteria,
        )

        result = FanOutResult(
            council_id=council_id,
            objective=objective,
            participants=participants,
        )

        if not participants:
            result.aborted = True
            result.abort_reason = "No models available to convene a council."
            await self._sos(
                council_id, "no_models", result.abort_reason,
                ["configure_models"],
            )
            await self._emit("council_aborted", council_id, reason=result.abort_reason)
            return result

        # Cost cap: estimate the fan-out and trim (or abort) to stay under the
        # per-council cap before spending anything (SHIP_PRD_V2 §8.9, §10.3).
        participants, estimate, aborted, reason = self._apply_cost_cap(participants)
        result.participants = participants
        result.estimated_cost = estimate
        if aborted:
            result.aborted = True
            result.abort_reason = reason
            await self._sos(
                council_id, "budget", reason or "Per-council cost cap exceeded.",
                ["raise_budget", "reduce_participants", "abort"],
            )
            await self._emit("council_aborted", council_id, reason=reason)
            return result

        await self._emit(
            "fanout_started", council_id,
            participants=participants, estimated_cost=estimate,
        )
        reports = await asyncio.gather(
            *(self._research(model, objective, council_id) for model in participants)
        )
        result.reports = list(reports)
        result.actual_cost = self.cost_ledger.council_total(council_id)
        log.info(
            f"Council {council_id}: {len(result.ok_reports)}/{len(participants)} "
            f"reports, est ${estimate:.4f} / actual ${result.actual_cost:.4f}"
        )

        # Every participant failed — there's nothing to debate. Distress + abort.
        if not result.ok_reports:
            result.aborted = True
            result.abort_reason = "Every model failed to produce a report."
            await self._sos(
                council_id, "errors", result.abort_reason, ["retry", "abort"]
            )
            await self._emit("council_aborted", council_id, reason=result.abort_reason)
        return result

    async def frame_objective(
        self, prompt: str, seed_hint: str = ""
    ) -> CouncilObjective:
        """Ask the Captain to reframe *prompt* into an objective + rubric.

        *seed_hint* (e.g. a relevant past council's conclusion) is given to the
        Captain as background so councils can compound over time.
        """
        framing_input = prompt
        if seed_hint:
            framing_input = f"{prompt}\n\n[Background]\n{seed_hint}"
        try:
            text, _, _ = await self._complete(
                self.captain_model, _FRAME_SYSTEM, framing_input, max_tokens=400
            )
        except Exception as e:  # noqa: BLE001 — framing must not crash a council
            log.warning(f"Objective framing failed: {e}")
            text = ""

        objective_line = _extract(text, "OBJECTIVE")
        rubric_block = _extract(text, "RUBRIC")
        criteria = [
            ln.strip().lstrip("-*•").strip()
            for ln in rubric_block.splitlines()
            if ln.strip().lstrip("-*•").strip()
        ]
        return CouncilObjective(
            original_prompt=prompt,
            objective=objective_line or prompt,
            rubric=Rubric(criteria=criteria),
        )

    async def cross_examine(
        self, fanout: FanOutResult, rounds: int | None = None
    ) -> DebateResult:
        """Stage 2 — each model critiques the others' anonymized reports.

        Runs up to *rounds* (default ``council.debate_rounds``) passes. Rounds
        after the first are *progressive*: each model sees the challenges raised
        so far and must defend or concede (SHIP_PRD_V2 §8.3).

        Stops early on a genuinely quiet first round. If challenges instead
        *collapse* to zero in a later round, the anti-sycophancy guard runs one
        extra verification round (capped by ``max_debate_rounds``) with a
        stronger "don't cave" prompt: if the challenges stay gone the consensus
        is real; if they resurface, the collapse was sycophantic and the debate
        is flagged.
        """
        rounds = self.council.debate_rounds if rounds is None else rounds
        reports = fanout.ok_reports
        result = DebateResult(council_id=fanout.council_id)

        # Need at least two reports to have a debate, and at least one round.
        if len(reports) < 2 or rounds < 1:
            result.converged = True
            return result

        cap = max(rounds, self.council.max_debate_rounds)
        early_stop = self.council.early_stop_on_consensus
        last_critiques: list[Critique] = []
        limit = rounds       # may grow by one for a verification round
        verified = False
        r = 0
        while r < limit and r < cap:
            prior = self._prior_challenges(last_critiques) if r > 0 else None
            critiques = await asyncio.gather(
                *(
                    self._critique(
                        i, reports, fanout.objective, fanout.council_id, prior=prior
                    )
                    for i in range(len(reports))
                )
            )
            prev_challenges = sum(len(c.challenges) for c in last_critiques if c.ok)
            last_critiques = list(critiques)
            result.rounds.append(last_critiques)
            total_challenges = sum(len(c.challenges) for c in last_critiques if c.ok)
            result.challenge_counts.append(total_challenges)

            if total_challenges == 0:
                if r == 0:
                    # Quiet from the start — genuine independent consensus.
                    if early_stop:
                        result.converged = True
                        break
                elif (
                    self.council.anti_sycophancy
                    and prev_challenges > 0
                    and not verified
                ):
                    # Challenges just collapsed — verify it isn't capitulation
                    # with one extra "don't cave" round.
                    verified = True
                    limit = min(r + 2, cap)
                elif early_stop:
                    result.converged = True
                    break
            elif verified and prev_challenges == 0:
                # The verification round re-surfaced challenges → the prior
                # quiet round was sycophantic capitulation.
                result.sycophancy_flag = True
            r += 1

        result.contested_points = self._extract_contested(last_critiques)
        await self._emit(
            "debate_completed", fanout.council_id,
            rounds=result.num_rounds,
            contested=len(result.contested_points),
            converged=result.converged,
            sycophancy=result.sycophancy_flag,
        )
        return result

    @staticmethod
    def _prior_challenges(critiques: list[Critique]) -> list[str]:
        """Distinct challenge claims raised so far, to seed the next round."""
        seen: dict[str, None] = {}
        for c in critiques:
            if not c.ok:
                continue
            for ch in c.challenges:
                claim = ch.claim.strip()
                if claim:
                    seen.setdefault(claim, None)
        return list(seen)

    async def vote(
        self, fanout: FanOutResult, debate: DebateResult
    ) -> VoteResult:
        """Stage 3 — participants vote on each contested point (SHIP_PRD_V2 §8.4)."""
        weighting = self.council.vote_weighting
        result = VoteResult(council_id=fanout.council_id, weighting=weighting)
        voters = [r.model for r in fanout.ok_reports]

        for point in debate.contested_points:
            votes = await asyncio.gather(
                *(
                    self._cast_vote(model, point, fanout.objective, fanout.council_id)
                    for model in voters
                )
            )
            result.outcomes.append(self._tally(point, list(votes), weighting))
        await self._emit(
            "vote_completed", fanout.council_id, contested=len(result.outcomes)
        )
        return result

    @property
    def judge_model(self) -> str:
        """The model that writes the synthesis (Captain by default, §8.5)."""
        configured = self.council.judge
        if configured and configured != "captain":
            return configured
        return self.captain_model

    async def synthesize(
        self,
        fanout: FanOutResult,
        debate: DebateResult,
        votes: VoteResult,
    ) -> str:
        """Stage 4 — the judge reconciles everything into one final answer."""
        user = _synthesis_user(fanout, debate, votes)
        try:
            text, tokens_in, tokens_out = await self._complete(
                self.judge_model, _JUDGE_SYSTEM, user, max_tokens=self.max_tokens
            )
        except Exception as e:  # noqa: BLE001
            log.warning(f"Synthesis failed: {e}")
            return ""

        self.cost_ledger.record(
            self.judge_model, tokens_in, tokens_out,
            council_id=fanout.council_id, difficulty=TaskDifficulty.CRITICAL,
        )
        return text.strip()

    async def run(
        self,
        prompt: str,
        available_models: list[str] | None = None,
        council_id: str | None = None,
        seed_from_memory: bool = True,
        on_event: Callable[[dict], Awaitable[None]] | None = None,
    ) -> CouncilResult:
        """Run the whole pipeline: fan-out → debate → vote → synthesis.

        If a store is attached and *seed_from_memory* is set, the Captain is
        seeded with relevant past councils; the finished council is persisted.
        *on_event*, if given, receives live progress events for each stage
        (used by the sidecar to stream council state to the UI).
        """
        self._emit_cb = on_event
        try:
            return await self._run(
                prompt, available_models, council_id, seed_from_memory
            )
        finally:
            self._emit_cb = None

    async def _run(
        self,
        prompt: str,
        available_models: list[str] | None,
        council_id: str | None,
        seed_from_memory: bool,
    ) -> CouncilResult:
        seed_hint = ""
        if self.store is not None and seed_from_memory:
            try:
                seed_hint = await self.store.seed_context(prompt)
            except Exception as e:  # noqa: BLE001 — seeding is best-effort
                log.warning(f"Council seeding failed: {e}")

        fanout = await self.convene_fanout(
            prompt, available_models, council_id, seed_hint=seed_hint
        )
        result = CouncilResult(
            council_id=fanout.council_id,
            objective=fanout.objective,
            participants=fanout.participants,
            reports=fanout.reports,
            estimated_cost=fanout.estimated_cost,
            actual_cost=fanout.actual_cost,
        )
        if fanout.aborted:
            result.aborted = True
            result.abort_reason = fanout.abort_reason
            return result

        debate = await self.cross_examine(fanout)
        votes = await self.vote(fanout, debate)
        await self._emit("synthesis_started", fanout.council_id)
        final_answer = await self.synthesize(fanout, debate, votes)

        result.debate = debate
        result.votes = votes
        result.final_answer = final_answer
        result.consensus_meter = consensus_from_votes(votes.outcomes)
        result.dissent = _dissent_log(votes)
        if debate.sycophancy_flag:
            result.dissent.insert(
                0,
                "⚠ Anti-sycophancy: an early consensus collapsed under pressure — "
                "challenges resurfaced when the council was pushed. Treat the "
                "agreement as soft.",
            )
        result.actual_cost = self.cost_ledger.council_total(fanout.council_id)
        log.info(
            f"Council {fanout.council_id} done: consensus "
            f"{result.consensus_meter:.0%}, {len(votes.outcomes)} contested, "
            f"${result.actual_cost:.4f}"
        )
        await self._emit(
            "council_completed", fanout.council_id,
            consensus_meter=result.consensus_meter,
            actual_cost=result.actual_cost,
        )

        if self.store is not None:
            try:
                await self.store.save(result)
            except Exception as e:  # noqa: BLE001 — persistence must not lose the answer
                log.warning(f"Council persistence failed: {e}")
        return result

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _apply_cost_cap(
        self, participants: list[str]
    ) -> tuple[list[str], float, bool, str | None]:
        """Trim participants (most expensive first) to fit the per-council cap."""
        cap = self.council.max_cost_per_council

        def est(models: list[str]) -> float:
            return sum(
                self.pricebook.estimate(m, self._nominal_in, self.max_tokens)
                for m in models
            )

        kept = list(participants)
        if not cap or cap <= 0:
            return kept, est(kept), False, None

        while est(kept) > cap and len(kept) > 1:
            costliest = max(
                kept,
                key=lambda m: self.pricebook.estimate(
                    m, self._nominal_in, self.max_tokens
                ),
            )
            kept.remove(costliest)
            log.info(f"Cost cap: dropping {costliest} to stay under ${cap:.2f}")

        estimate = est(kept)
        if estimate > cap:
            return (
                kept,
                estimate,
                True,
                f"Estimated ${estimate:.4f} exceeds per-council cap ${cap:.2f}.",
            )
        return kept, estimate, False, None

    async def _research(
        self, model: str, objective: CouncilObjective, council_id: str
    ) -> ResearchReport:
        """Run one blind research agent and record its cost."""
        user = _research_prompt(objective)
        try:
            text, tokens_in, tokens_out = await self._complete(
                model, _RESEARCH_SYSTEM, user, max_tokens=self.max_tokens
            )
        except Exception as e:  # noqa: BLE001 — one model failing must not sink the council
            log.warning(f"Research failed for {model}: {e}")
            report = ResearchReport(model=model, error=f"[Error: {e}]")
            await self._emit("report_completed", council_id, model=model, ok=False)
            return report

        report = ResearchReport.parse(model, text)
        report.tokens_in = tokens_in
        report.tokens_out = tokens_out
        self.cost_ledger.record(
            model,
            tokens_in,
            tokens_out,
            council_id=council_id,
            difficulty=TaskDifficulty.HARD,
            baseline_model=self.captain_model,
        )
        await self._emit("report_completed", council_id, model=model, ok=True)
        return report

    async def _critique(
        self,
        index: int,
        reports: list[ResearchReport],
        objective: CouncilObjective,
        council_id: str,
        prior: list[str] | None = None,
    ) -> Critique:
        """Run one model's cross-examination over its peers' anonymized reports.

        When *prior* challenges are supplied (rounds after the first), the model
        gets the stronger anti-sycophancy prompt plus the challenges raised so
        far, so it must defend or concede rather than restart from scratch.
        """
        model = reports[index].model
        peers = [
            _anon_block(k + 1, r)
            for k, r in enumerate(reports)
            if k != index
        ]
        user = (
            f"OBJECTIVE: {objective.objective}\n\n"
            "Anonymized reports from the other researchers:\n\n"
            + "\n\n".join(peers)
        )
        system = _DEBATE_SYSTEM
        if prior:
            system = _DEBATE_REFINE_SYSTEM
            challenges_block = "\n".join(f"- {c}" for c in prior)
            user += (
                "\n\nCHALLENGES RAISED SO FAR (defend or concede each, with "
                f"evidence):\n{challenges_block}"
            )
        try:
            text, tokens_in, tokens_out = await self._complete(
                model, system, user, max_tokens=self.max_tokens
            )
        except Exception as e:  # noqa: BLE001
            log.warning(f"Cross-examination failed for {model}: {e}")
            return Critique(model=model, error=f"[Error: {e}]")

        self.cost_ledger.record(
            model, tokens_in, tokens_out,
            council_id=council_id, difficulty=TaskDifficulty.HARD,
            baseline_model=self.captain_model,
        )
        return Critique.parse(model, text)

    def _extract_contested(
        self, critiques: list[Critique]
    ) -> list[ContestedPoint]:
        """Group challenges into deduped contested points (SHIP_PRD_V2 §8.9)."""
        groups: list[dict] = []
        for crit in critiques:
            if not crit.ok:
                continue
            for challenge in crit.challenges:
                norm = normalize_claim(challenge.claim)
                if not norm:
                    continue
                tokens = set(norm.split())
                match = None
                for g in groups:
                    if (
                        norm == g["norm"]
                        or _jaccard(tokens, g["tokens"]) >= 0.8
                        or _containment(tokens, g["tokens"]) >= 0.9
                    ):
                        match = g
                        break
                if match:
                    match["challengers"].add(crit.model)
                else:
                    groups.append(
                        {
                            "norm": norm,
                            "tokens": tokens,
                            "statement": challenge.claim,
                            "challengers": {crit.model},
                        }
                    )
        return [
            ContestedPoint(
                statement=g["statement"],
                challengers=sorted(g["challengers"]),
            )
            for g in groups
        ]

    async def _cast_vote(
        self,
        model: str,
        point: ContestedPoint,
        objective: CouncilObjective,
        council_id: str,
    ) -> Vote:
        """One model's vote on one contested point."""
        user = f"CLAIM: {point.statement}\nOBJECTIVE: {objective.objective}"
        try:
            text, tokens_in, tokens_out = await self._complete(
                model, _VOTE_SYSTEM, user, max_tokens=150
            )
        except Exception as e:  # noqa: BLE001
            log.warning(f"Vote failed for {model}: {e}")
            return Vote(model=model, stance=Stance.ABSTAIN, rationale=f"[Error: {e}]")

        self.cost_ledger.record(
            model, tokens_in, tokens_out,
            council_id=council_id, difficulty=TaskDifficulty.MODERATE,
            baseline_model=self.captain_model,
        )
        return self._parse_vote(model, text)

    def _parse_vote(self, model: str, text: str) -> Vote:
        stance = Stance.ABSTAIN
        vote_line = _extract_any(text, "VOTE").upper()
        if "DISAGREE" in vote_line:
            stance = Stance.DISAGREE
        elif "AGREE" in vote_line:
            stance = Stance.AGREE
        conf = _extract_any(text, "CONFIDENCE")
        try:
            confidence = float(re.search(r"[01](?:\.\d+)?", conf).group())
        except (AttributeError, ValueError):
            confidence = 0.5
        weight = self._weight_for(model)
        return Vote(
            model=model,
            stance=stance,
            rationale=_extract_any(text, "RATIONALE"),
            confidence=confidence,
            weight=weight,
        )

    def _weight_for(self, model: str) -> float:
        """Capability weight for a voter — reasoning score, else neutral 0.5.

        Equal weighting collapses to 1.0 per vote regardless of this value.
        """
        profile = self.profiles.get(model)
        if profile is None:
            return 0.5
        return max(0.05, profile.reasoning)

    def _tally(
        self, point: ContestedPoint, votes: list[Vote], weighting: str
    ) -> ContestedOutcome:
        outcome = ContestedOutcome(point=point, votes=votes)
        for v in votes:
            w = 1.0 if weighting == "equal" else v.weight
            if v.stance is Stance.AGREE:
                outcome.agree_weight += w
                outcome.agree_count += 1
            elif v.stance is Stance.DISAGREE:
                outcome.disagree_weight += w
                outcome.disagree_count += 1
            else:
                outcome.abstain_weight += w
                outcome.abstain_count += 1

        if outcome.agree_weight > outcome.disagree_weight:
            outcome.consensus = Stance.AGREE
            losing = Stance.DISAGREE
        elif outcome.disagree_weight > outcome.agree_weight:
            outcome.consensus = Stance.DISAGREE
            losing = Stance.AGREE
        else:
            outcome.consensus = Stance.ABSTAIN  # tie — no clear consensus
            losing = None
        if losing is not None:
            outcome.dissent = [v.model for v in votes if v.stance is losing]
        return outcome

    async def _complete(
        self, model: str, system: str, user: str, *, max_tokens: int
    ) -> tuple[str, int, int]:
        """Non-streaming completion → (text, tokens_in, tokens_out)."""
        provider = self.registry.get_provider(model)
        request = CompletionRequest(
            model=model,
            messages=[
                Message(role="system", content=system),
                Message(role="user", content=user),
            ],
            temperature=0.3,
            max_tokens=max_tokens,
            stream=False,
        )
        text = ""
        async for chunk in provider.complete(request):
            text += chunk.delta
        tokens_in = estimate_tokens(system) + estimate_tokens(user)
        tokens_out = estimate_tokens(text)
        return text, tokens_in, tokens_out


def _research_prompt(objective: CouncilObjective) -> str:
    parts = [f"OBJECTIVE: {objective.objective}"]
    if objective.rubric.criteria:
        rubric = "\n".join(f"- {c}" for c in objective.rubric.criteria)
        parts.append(f"A good answer must address:\n{rubric}")
    return "\n\n".join(parts)


def _extract(text: str, header: str) -> str:
    """Grab the block under ``HEADER:`` up to the next OBJECTIVE/RUBRIC or EOF."""
    others = "OBJECTIVE|RUBRIC"
    others = "|".join(h for h in others.split("|") if h != header)
    pattern = re.compile(
        rf"{header}\s*:\s*(.*?)(?=\n\s*(?:{others})\s*:|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(text or "")
    return match.group(1).strip() if match else ""


def _extract_any(text: str, header: str) -> str:
    """Grab the value after ``HEADER:`` up to the next ALL-CAPS header or EOF."""
    pattern = re.compile(
        rf"{header}\s*:\s*(.*?)(?=\n\s*[A-Z]{{3,}}\s*:|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(text or "")
    return match.group(1).strip() if match else ""


def _anon_block(label_num: int, report: ResearchReport) -> str:
    """Render a report as an anonymized block for cross-examination."""
    lines = [f"Report {label_num}:"]
    if report.summary:
        lines.append(f"SUMMARY: {report.summary}")
    if report.findings:
        lines.append("FINDINGS:")
        lines.extend(f"- {c.statement}" for c in report.findings)
    if report.recommendation:
        lines.append(f"RECOMMENDATION: {report.recommendation}")
    return "\n".join(lines)


def _synthesis_user(
    fanout: FanOutResult, debate: DebateResult, votes: VoteResult
) -> str:
    """Assemble the judge's context from reports, debate, and vote outcomes."""
    parts = [f"OBJECTIVE: {fanout.objective.objective}"]
    if fanout.objective.rubric.criteria:
        parts.append(
            "RUBRIC:\n"
            + "\n".join(f"- {c}" for c in fanout.objective.rubric.criteria)
        )

    parts.append("REPORTS:")
    for k, r in enumerate(fanout.ok_reports, start=1):
        block = [f"Report {k}:"]
        if r.summary:
            block.append(f"  summary: {r.summary}")
        if r.recommendation:
            block.append(f"  recommendation: {r.recommendation}")
        for c in r.findings:
            block.append(f"  - {c.statement} (confidence {c.confidence:.1f})")
        parts.append("\n".join(block))

    if votes.outcomes:
        parts.append("CONTESTED POINTS (with the council's vote):")
        for o in votes.outcomes:
            line = (
                f"- {o.point.statement} → {o.consensus.value} "
                f"(agree {o.agree_count}, disagree {o.disagree_count}, "
                f"abstain {o.abstain_count})"
            )
            if o.dissent:
                line += f"; dissent: {', '.join(o.dissent)}"
            parts.append(line)
    else:
        parts.append("CONTESTED POINTS: none — the council did not disagree.")

    return "\n\n".join(parts)


def _dissent_log(votes: VoteResult) -> list[str]:
    """Preserve minority positions across all contested points (§8.6)."""
    log_lines: list[str] = []
    for o in votes.outcomes:
        if o.consensus is Stance.ABSTAIN and o.votes:
            log_lines.append(f"No consensus on: {o.point.statement}")
        elif o.dissent:
            losing = (
                "disagreed" if o.consensus is Stance.AGREE else "agreed"
            )
            log_lines.append(
                f"{', '.join(o.dissent)} {losing} on: {o.point.statement}"
            )
    return log_lines


def _jaccard(a: set[str], b: set[str]) -> float:
    """Jaccard similarity of two token sets (0.0 if either is empty)."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _containment(a: set[str], b: set[str]) -> float:
    """Overlap relative to the smaller set — catches a short claim fully inside
    a longer near-duplicate (0.0 if either is empty)."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))
