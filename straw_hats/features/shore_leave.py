"""Shore Leave — autonomous background improvement work when crew is idle."""
from __future__ import annotations
import asyncio
from datetime import datetime
from straw_hats.core.agent import AgentRole, AgentStatus
from straw_hats.core.crew import CrewRegistry
from straw_hats.features.bounty_board import BountyBoard, Bounty, BountyStatus
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.shore_leave")

# Predefined Shore Leave tasks per role
SHORE_LEAVE_TASKS: dict[AgentRole, list[str]] = {
    AgentRole.SURGEON: [
        "Scan for untested code paths and write missing unit tests",
        "Check test coverage and add tests for uncovered functions",
        "Look for flaky tests and stabilize them",
    ],
    AgentRole.SCRIBE: [
        "Find functions missing docstrings and add them",
        "Update outdated README sections",
        "Check for TODO comments and document them",
    ],
    AgentRole.QUARTERMASTER: [
        "Scan for code smells and anti-patterns",
        "Find unused imports and dead code",
        "Check naming convention consistency",
    ],
    AgentRole.POWDER_MONKEY: [
        "Audit dependencies for known CVEs",
        "Scan for hardcoded secrets or API keys in code",
        "Check for SQL injection or XSS vulnerabilities",
    ],
    AgentRole.RIGGER: [
        "Check if Docker base images are outdated",
        "Review CI pipeline for optimization opportunities",
        "Validate Dockerfile best practices",
    ],
}

class ShoreLeaveEngine:
    """Monitors crew idle state and triggers autonomous background work."""

    IDLE_THRESHOLD_SECONDS = 300  # 5 minutes before Shore Leave activates

    def __init__(
        self, crew: CrewRegistry, bounty_board: BountyBoard,
        enabled: bool = True, max_tasks: int = 3,
        allowed_agents: list[AgentRole] | None = None,
    ) -> None:
        self.crew = crew
        self.board = bounty_board
        self.enabled = enabled
        self.max_tasks = max_tasks
        self.allowed = allowed_agents or list(SHORE_LEAVE_TASKS.keys())
        self._last_activity: dict[AgentRole, datetime] = {}
        self._running = False

    async def start(self) -> None:
        """Start monitoring for idle agents."""
        if not self.enabled:
            return
        self._running = True
        log.info("Shore Leave engine started")
        while self._running:
            await self._check_idle_agents()
            await asyncio.sleep(60)  # Check every minute

    async def stop(self) -> None:
        self._running = False

    def record_activity(self, role: AgentRole) -> None:
        """Record that an agent was active (resets idle timer)."""
        self._last_activity[role] = datetime.utcnow()

    async def _check_idle_agents(self) -> None:
        now = datetime.utcnow()
        for agent in self.crew.active_agents():
            if agent.role not in self.allowed:
                continue
            if agent.status != AgentStatus.IDLE:
                continue
            last = self._last_activity.get(agent.role, now)
            idle_seconds = (now - last).total_seconds()
            if idle_seconds >= self.IDLE_THRESHOLD_SECONDS:
                await self._start_shore_leave(agent.role)

    async def _start_shore_leave(self, role: AgentRole) -> None:
        """Create Shore Leave bounties for an idle agent."""
        tasks = SHORE_LEAVE_TASKS.get(role, [])
        existing = await self.board.list_bounties(status=BountyStatus.IN_PROGRESS)
        shore_count = sum(1 for b in existing if b.assigned_to == role and b.priority == 5)

        if shore_count >= self.max_tasks:
            return

        for task_desc in tasks[:self.max_tasks - shore_count]:
            bounty = Bounty(
                title=f"[Shore Leave] {task_desc}",
                description=task_desc,
                assigned_to=role,
                status=BountyStatus.IN_PROGRESS,
                priority=5,  # Lowest priority
                tags=["shore_leave"],
            )
            await self.board.add(bounty)
            log.info(f"💤 Shore Leave: {role.value} → {task_desc}")

    def wake_up_all(self) -> None:
        """Cancel Shore Leave when user sends a new mission."""
        self._last_activity.clear()
        log.info("Shore Leave cancelled — crew waking up")
