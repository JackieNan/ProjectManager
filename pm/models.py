"""Pydantic data models for ProjectManager."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    pending = "pending"
    in_progress = "in_progress"
    done = "done"
    blocked = "blocked"


class TimeLog(BaseModel):
    start: datetime
    end: datetime | None = None
    duration_sec: float = 0


class Task(BaseModel):
    id: str
    title: str
    status: TaskStatus = TaskStatus.pending
    time_logs: list[TimeLog] = Field(default_factory=list)
    total_sec: float = 0
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: datetime | None = None
    blocked_reason: str | None = None

    def active_log(self) -> TimeLog | None:
        """Return the currently-open time log (no end), if any."""
        for log in self.time_logs:
            if log.end is None:
                return log
        return None

    def recalc_total(self) -> None:
        self.total_sec = sum(l.duration_sec for l in self.time_logs)


class DayPlan(BaseModel):
    goal: str = ""
    tasks: list[Task] = Field(default_factory=list)

    def next_id(self) -> str:
        max_n = 0
        for t in self.tasks:
            if t.id.startswith("t"):
                try:
                    max_n = max(max_n, int(t.id[1:]))
                except ValueError:
                    pass
        return f"t{max_n + 1}"


class GlobalConfig(BaseModel):
    projects: dict[str, str] = Field(default_factory=dict)  # name -> path
    project_order: list[str] = Field(default_factory=list)
    default_skin: str = "ascii_clock"
    default_task_duration_min: int = 60
