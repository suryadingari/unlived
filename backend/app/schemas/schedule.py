from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from app.schemas.goal import Key, Payload, Revision


class Horizon(Payload):
    start: date
    days: int = Field(1, ge=1, le=14, strict=True)


class Move(Revision):
    start_at: AwareDatetime
    duration_minutes: int = Field(ge=1, le=240, strict=True)

    @model_validator(mode="after")
    def minute_precision(self):
        if self.start_at.second or self.start_at.microsecond or not 2 <= self.start_at.year <= 9998:
            raise ValueError("Supply a whole minute with UTC offset")
        return self


class Lock(Revision):
    locked: bool = Field(strict=True)


class Item(Payload):
    id: UUID
    schedule_id: UUID
    goal_id: UUID | None
    task_key: Key | None
    kind: Literal["task", "break"]
    start_at: datetime
    end_at: datetime
    duration_minutes: int
    segment: int | None
    execution_status: str
    source: str
    locked: bool
    active: bool
    superseded_at: datetime | None


class Daily(Payload):
    id: UUID
    batch_id: UUID
    local_date: date
    timezone: str
    revision: int
    status: Literal["draft", "confirmed"]
    generated_at: datetime
    confirmed_at: datetime | None
    items: list[Item]


class Shortfall(Payload):
    goal_id: UUID
    task_key: Key
    minutes: int
    reason: Literal["deadline_passed", "outside_horizon", "reserved_later",
                    "projection_limit", "dependency", "deadline_capacity"]


class Outlook(Payload):
    goal_id: UUID
    deadline: date
    remaining_minutes: int
    deficit_minutes: int | None
    status: Literal["projected_fit", "projected_deficit", "beyond_projection"]


class Assessment(Payload):
    start: date
    end: date
    projected_through: date
    available_minutes: int
    productive_minutes: int
    break_minutes: int
    reserved_minutes: int
    unused_minutes: int
    unscheduled_minutes: int
    unscheduled: list[Shortfall]
    goals: list[Outlook]


class Proposal(Payload):
    batch_id: UUID
    revision: int
    days: list[Daily]
    reservations: list[Item]
    replacing: list[UUID]
    assessment: Assessment
