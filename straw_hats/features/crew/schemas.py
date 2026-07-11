"""Crew Mode data models."""
from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PLANNED = "planned"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    ESCALATED = "escalated"   # handed to a Council for a decision


class CrewTask(BaseModel):
    id: int
    title: str
    role: str = "Carpenter"
    model: str = ""
    depends_on: list[int] = Field(default_factory=list)
    escalate: bool = False
    status: TaskStatus = TaskStatus.PLANNED
    output: str = ""
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


class CrewResult(BaseModel):
    prompt: str
    tasks: list[CrewTask] = Field(default_factory=list)
    summary: str = ""
    escalations: int = 0
    aborted: bool = False
    abort_reason: str | None = None


_TASK_RE = re.compile(r"^\s*TASK\s+(\d+)\s*\|", re.IGNORECASE)


def parse_plan(text: str) -> list[CrewTask]:
    """Parse the Captain's plan into tasks.

    Expected per line::

        TASK 1 | role: Bosun | needs: - | build the auth API
        TASK 2 | role: Surgeon | needs: 1 | escalate | write and run tests

    Tolerant: unknown segments are ignored; the first unlabeled segment is the
    title; malformed lines are skipped.
    """
    tasks: list[CrewTask] = []
    for line in text.splitlines():
        m = _TASK_RE.match(line)
        if not m:
            continue
        segs = [s.strip() for s in line.split("|")]
        task_id = int(m.group(1))
        role = "Carpenter"
        needs: list[int] = []
        escalate = False
        title = ""
        for seg in segs[1:]:
            low = seg.lower()
            if low.startswith("role:"):
                role = seg.split(":", 1)[1].strip() or role
            elif low.startswith("needs:"):
                needs = [int(n) for n in re.findall(r"\d+", seg.split(":", 1)[1])]
            elif low.startswith("escalate"):
                escalate = "false" not in low
            elif seg and not title:
                title = seg
        if title:
            tasks.append(
                CrewTask(
                    id=task_id,
                    title=title,
                    role=role,
                    depends_on=[n for n in needs if n != task_id],
                    escalate=escalate,
                )
            )
    return tasks
