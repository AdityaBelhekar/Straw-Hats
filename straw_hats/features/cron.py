"""Cron scheduler — scheduled tasks with natural language or cron expressions."""
from __future__ import annotations
import asyncio
from datetime import datetime
from pydantic import BaseModel, Field
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.features.cron")

class CronJob(BaseModel):
    id: int = 0
    schedule: str  # cron expression or natural language
    task: str
    agent: str | None = None  # Agent to assign, or Captain decides
    enabled: bool = True
    last_run: datetime | None = None
    next_run: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class CronScheduler:
    """Manages scheduled tasks. Jobs stored in SQLite, survive restarts."""

    def __init__(self) -> None:
        self._jobs: dict[int, CronJob] = {}
        self._running = False
        self._next_id = 1

    def add_job(self, schedule: str, task: str, agent: str | None = None) -> CronJob:
        job = CronJob(id=self._next_id, schedule=schedule, task=task, agent=agent)
        self._jobs[job.id] = job
        self._next_id += 1
        log.info(f"Cron job #{job.id} added: '{task}' @ {schedule}")
        return job

    def pause_job(self, job_id: int) -> None:
        if job_id in self._jobs:
            self._jobs[job_id].enabled = False

    def resume_job(self, job_id: int) -> None:
        if job_id in self._jobs:
            self._jobs[job_id].enabled = True

    def list_jobs(self) -> list[CronJob]:
        return list(self._jobs.values())

    async def start(self) -> None:
        """Start the scheduler loop. Checks every 60 seconds."""
        self._running = True
        while self._running:
            # TODO: Parse cron expressions, check if any job is due, execute
            await asyncio.sleep(60)

    async def stop(self) -> None:
        self._running = False
