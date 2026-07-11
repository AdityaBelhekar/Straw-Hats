"""Crew Engine — decompose → assign → execute (with dependencies) → summarize.

A minimal but real Crew Mode: the Captain plans specialist sub-tasks, each runs
on a fit/cost-chosen model in dependency order, and a task flagged for a
decision can escalate to a Council. Streams the same style of live events as the
Council engine.
"""
from __future__ import annotations

import asyncio
from typing import Awaitable, Callable

from straw_hats.core.logging import get_logger
from straw_hats.features.cost import CostLedger, PriceBook, TaskDifficulty, estimate_tokens
from straw_hats.features.crew.schemas import (
    CrewResult,
    CrewTask,
    TaskStatus,
    parse_plan,
)
from straw_hats.features.profiler import ModelProfile
from straw_hats.providers.base import CompletionRequest, Message
from straw_hats.providers.registry import ProviderRegistry

log = get_logger("straw_hats.features.crew.engine")

_PLAN_SYSTEM = (
    "You are the Captain planning a build task for your crew. Break the mission "
    "into a short ordered list of concrete sub-tasks, each assigned to a "
    "specialist role (Navigator, Bosun, Engineer, Carpenter, Surgeon, "
    "Quartermaster, Scribe, ...). Use dependencies where a task needs another's "
    "output. Mark a task 'escalate' only if it is a hard design DECISION worth a "
    "council debate.\n"
    "Respond as one line per task, exactly:\n"
    "TASK <n> | role: <Role> | needs: <comma-separated task numbers or -> | "
    "[escalate] | <what to do>"
)

# Roles that lead/judge run on the strongest model; others go to cheap-fit.
_LEAD_ROLES = {"captain", "navigator", "quartermaster", "purser"}


class CrewEngine:
    def __init__(
        self,
        registry: ProviderRegistry,
        *,
        captain_model: str,
        cost_ledger: CostLedger | None = None,
        profiles: dict[str, ModelProfile] | None = None,
        pricebook: PriceBook | None = None,
        council_engine=None,   # optional CouncilEngine for escalations
        max_tokens: int = 800,
    ) -> None:
        self.registry = registry
        self.captain_model = captain_model
        self.pricebook = pricebook or (
            cost_ledger.pricebook if cost_ledger else PriceBook()
        )
        self.cost_ledger = cost_ledger or CostLedger(pricebook=self.pricebook)
        self.profiles = profiles or {}
        self.council_engine = council_engine
        self.max_tokens = max_tokens
        self._emit_cb: Callable[[dict], Awaitable[None]] | None = None

    async def _emit(self, event_type: str, **data) -> None:
        if self._emit_cb is not None:
            await self._emit_cb({"type": event_type, **data})

    # ------------------------------------------------------------------

    async def run(
        self,
        prompt: str,
        available_models: list[str] | None = None,
        on_event: Callable[[dict], Awaitable[None]] | None = None,
    ) -> CrewResult:
        self._emit_cb = on_event
        try:
            return await self._run(prompt, available_models)
        finally:
            self._emit_cb = None

    async def _run(
        self, prompt: str, available_models: list[str] | None
    ) -> CrewResult:
        models = (
            available_models
            if available_models is not None
            else self.registry.list_models()
        )
        result = CrewResult(prompt=prompt)
        await self._emit("crew_started", prompt=prompt)

        tasks = await self._plan(prompt)
        if not tasks:
            result.aborted = True
            result.abort_reason = "Could not plan any sub-tasks."
            await self._emit("crew_aborted", reason=result.abort_reason)
            return result

        for t in tasks:
            t.model = self._assign_model(t.role, models)
        result.tasks = tasks
        await self._emit(
            "plan_ready",
            tasks=[
                {"id": t.id, "title": t.title, "role": t.role,
                 "model": t.model, "depends_on": t.depends_on,
                 "escalate": t.escalate}
                for t in tasks
            ],
        )

        await self._execute(tasks, prompt)
        result.escalations = sum(
            1 for t in tasks if t.status is TaskStatus.ESCALATED
        )
        result.summary = await self._summarize(prompt, tasks)
        await self._emit(
            "crew_completed",
            done=sum(1 for t in tasks if t.ok),
            escalations=result.escalations,
            cost=self.cost_ledger.total_usd(),
        )
        return result

    # ------------------------------------------------------------------

    async def _plan(self, prompt: str) -> list[CrewTask]:
        try:
            text, _, _ = await self._complete(
                self.captain_model, _PLAN_SYSTEM, prompt, max_tokens=500
            )
        except Exception as e:  # noqa: BLE001
            log.warning(f"Crew planning failed: {e}")
            return []
        return parse_plan(text)

    def _assign_model(self, role: str, models: list[str]) -> str:
        """Pick a model for a role: lead roles → Captain; others → cheapest."""
        if not models:
            return self.captain_model
        if role.lower() in _LEAD_ROLES:
            return self.captain_model if self.captain_model in models else models[0]
        # Cheapest available model (SHIP_PRD_V2 §10: cheap work → cheap models).
        return min(
            models,
            key=lambda m: (self.pricebook.estimate(m, 1000, self.max_tokens), m),
        )

    async def _execute(self, tasks: list[CrewTask], prompt: str) -> None:
        """Run tasks in dependency order; independent tasks in a level run together."""
        by_id = {t.id: t for t in tasks}
        done: set[int] = set()
        remaining = list(tasks)

        while remaining:
            ready = [
                t for t in remaining
                if all(d in done or d not in by_id for d in t.depends_on)
            ]
            if not ready:  # dependency cycle / dangling — run the rest as-is
                ready = remaining
            await asyncio.gather(*(self._run_task(t, by_id, prompt) for t in ready))
            for t in ready:
                done.add(t.id)
                remaining.remove(t)

    async def _run_task(
        self, task: CrewTask, by_id: dict[int, CrewTask], prompt: str
    ) -> None:
        task.status = TaskStatus.RUNNING
        await self._emit(
            "task_started", id=task.id, role=task.role, model=task.model
        )

        # A flagged decision escalates to a Council when one is available.
        if task.escalate and self.council_engine is not None:
            try:
                council = await self.council_engine.run(task.title)
                task.output = council.final_answer
                task.status = TaskStatus.ESCALATED
                await self._emit(
                    "crew_escalation", id=task.id,
                    council_id=council.council_id,
                    consensus=council.consensus_meter,
                )
                await self._emit("task_completed", id=task.id, ok=True, escalated=True)
                return
            except Exception as e:  # noqa: BLE001 — fall back to direct execution
                log.warning(f"Escalation failed for task {task.id}: {e}")

        context = "\n\n".join(
            f"Output of task {d} ({by_id[d].role}):\n{by_id[d].output}"
            for d in task.depends_on
            if d in by_id and by_id[d].output
        )
        system = (
            f"You are the {task.role} on a development crew. Do your assigned "
            f"sub-task well and concisely. Overall mission: {prompt}"
        )
        user = task.title + (f"\n\nUpstream work:\n{context}" if context else "")
        try:
            text, tin, tout = await self._complete(
                task.model, system, user, max_tokens=self.max_tokens
            )
            if text.strip().startswith("[Error"):
                task.status = TaskStatus.FAILED
                task.error = text.strip()
            else:
                task.output = text.strip()
                task.status = TaskStatus.DONE
            self.cost_ledger.record(
                task.model, tin, tout,
                difficulty=TaskDifficulty.MODERATE, baseline_model=self.captain_model,
            )
        except Exception as e:  # noqa: BLE001
            task.status = TaskStatus.FAILED
            task.error = f"[Error: {e}]"
        await self._emit(
            "task_completed", id=task.id, ok=task.ok, escalated=False
        )

    async def _summarize(self, prompt: str, tasks: list[CrewTask]) -> str:
        deliverables = "\n\n".join(
            f"[{t.role}] {t.title}\n{t.output}" for t in tasks if t.ok and t.output
        )
        if not deliverables:
            return ""
        system = (
            "You are the Captain. Summarize the crew's delivered work into a "
            "short report for the user. Do not invent anything not present."
        )
        user = f"Mission: {prompt}\n\nDelivered:\n{deliverables}"
        try:
            text, tin, tout = await self._complete(
                self.captain_model, system, user, max_tokens=self.max_tokens
            )
            self.cost_ledger.record(
                self.captain_model, tin, tout, difficulty=TaskDifficulty.MODERATE
            )
            return text.strip()
        except Exception as e:  # noqa: BLE001
            log.warning(f"Crew summary failed: {e}")
            return ""

    async def _complete(
        self, model: str, system: str, user: str, *, max_tokens: int
    ) -> tuple[str, int, int]:
        provider = self.registry.get_provider(model)
        request = CompletionRequest(
            model=model,
            messages=[
                Message(role="system", content=system),
                Message(role="user", content=user),
            ],
            temperature=0.4,
            max_tokens=max_tokens,
            stream=False,
        )
        text = ""
        async for chunk in provider.complete(request):
            text += chunk.delta
        return text, estimate_tokens(system) + estimate_tokens(user), estimate_tokens(text)
