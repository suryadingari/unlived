from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
                        Index, String, UniqueConstraint, text)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .lifestyle import Timestamps
from app.core.database import Base


class DailySchedule(Timestamps, Base):
    __tablename__ = "daily_schedules"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_schedule_owner"),
        UniqueConstraint("batch_id", "local_date", name="uq_batch_day"),
        Index("ix_schedule_calendar", "user_id", "local_date", "status"),
        CheckConstraint("revision > 0", name="schedule_revision"),
        CheckConstraint("(status='draft' AND confirmed_at IS NULL) OR "
                        "(status='confirmed' AND confirmed_at IS NOT NULL)", name="schedule_state"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    batch_id: Mapped[UUID]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    local_date: Mapped[date]
    timezone: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(default="draft")
    revision: Mapped[int] = mapped_column(default=1)
    regenerate: Mapped[bool]
    snapshot: Mapped[str] = mapped_column(String(64))
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ScheduleItem(Timestamps, Base):
    __tablename__ = "schedule_items"
    __table_args__ = (
        ForeignKeyConstraint(["schedule_id", "user_id"], ["daily_schedules.id", "daily_schedules.user_id"]),
        ForeignKeyConstraint(["goal_id", "user_id"], ["goals.id", "goals.user_id"]),
        ForeignKeyConstraint(["goal_id", "task_key"], ["tasks.goal_id", "tasks.key"]),
        UniqueConstraint("id", "user_id", "goal_id", "task_key", name="uq_item_activity"),
        Index("ix_item_schedule", "schedule_id"),
        Index("ix_item_owner_time", "user_id", "active", "end_at"),
        Index("ix_item_task", "goal_id", "task_key"),
        CheckConstraint("duration_minutes > 0 AND end_at = start_at + "
                        "duration_minutes * interval '1 minute'", name="item_duration"),
        CheckConstraint("(kind='task' AND goal_id IS NOT NULL AND task_key IS NOT NULL "
                        "AND segment IS NOT NULL AND segment>0) OR (kind='break' AND "
                        "goal_id IS NULL AND task_key IS NULL AND segment IS NULL)", name="item_kind"),
        CheckConstraint("execution_status IN ('planned','completed','missed','in_progress')",
                        name="item_execution"),
        CheckConstraint("source IN ('engine','manual')", name="item_source"),
        # Singleton owner ranges use built-in GiST range operators without btree_gist.
        ExcludeConstraint((text("int8range(user_id, user_id, '[]')"), "&&"),
                          (text("tstzrange(start_at, end_at, '[)')"), "&&"),
                          where=text("active"), name="exclusive_active_minutes", using="gist"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    schedule_id: Mapped[UUID]
    user_id: Mapped[int]
    goal_id: Mapped[UUID | None]
    task_key: Mapped[str | None] = mapped_column(String(48))
    kind: Mapped[str]
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int]
    execution_status: Mapped[str] = mapped_column(default="planned")
    source: Mapped[str]
    locked: Mapped[bool] = mapped_column(default=False)
    segment: Mapped[int | None]
    active: Mapped[bool] = mapped_column(default=False)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
