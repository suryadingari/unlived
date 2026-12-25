from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.goal import Key, Payload, clean


class Entry(Payload):
    id: UUID
    goal_id: UUID
    task_key: Key
    item_id: UUID | None = None
    outcome: Literal["completed", "partial", "missed", "postponed"]
    actual: int = Field(ge=0, le=1440, strict=True)
    reason: Literal["unspecified", "confusion", "knowledge gap", "missing resources",
                    "overload", "distraction", "low motivation", "unrealistic plan",
                    "external commitment", "interruption", "illness", "rest"] = "unspecified"
    note: str = Field(default="", max_length=500)

    _clean = field_validator("note")(clean)



class ElapsedBlock(Payload):
    id: UUID
    start: datetime
    day: date
    minutes: int


class TaskSummary(Payload):
    goal_id: UUID
    task_key: Key
    title: str
    estimate: int
    available: bool
    completed: bool
    debt: int
    deadline: date
    daily: int
    overdue: bool
    signals: int
    postponed: int
    blocks: list[ElapsedBlock]


class ActivityDay(Payload):
    day: date
    planned: int
    actual: int
    variance: int
    change: int
    debt: int


class HistoryEntry(Payload):
    day: date
    title: str
    planned: int | None
    actual: int
    credit: int
    outcome: str
    note: str
    reason: str
    signal: bool


class ActivityReport(Payload):
    today: date
    tasks: list[TaskSummary]
    completed: int
    elapsed: int
    logged: int
    debt: int
    causes: dict[str, int]
    history: list[HistoryEntry]
    trend: list[ActivityDay]
