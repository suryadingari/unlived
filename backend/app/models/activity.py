from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Activity(Base):
    __tablename__ = "activity_logs"
    __table_args__ = (
        ForeignKeyConstraint(["goal_id", "user_id"], ["goals.id", "goals.user_id"]),
        ForeignKeyConstraint(["goal_id", "task_key"], ["tasks.goal_id", "tasks.key"]),
        ForeignKeyConstraint(["item_id", "user_id", "goal_id", "task_key"],
                             ["schedule_items.id", "schedule_items.user_id",
                              "schedule_items.goal_id", "schedule_items.task_key"]),
        Index("ix_activity_owner_day", "user_id", "day"),
        CheckConstraint("actual BETWEEN 0 AND 1440 AND credit >= 0", name="activity_minutes"),
        CheckConstraint("outcome IN ('completed','partial','postponed','missed')", name="activity_state"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    goal_id: Mapped[UUID]
    task_key: Mapped[str] = mapped_column(String(48))
    item_id: Mapped[UUID | None] = mapped_column(unique=True)
    day: Mapped[date]
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str]
    actual: Mapped[int]
    credit: Mapped[int]
    reason: Mapped[str]
    note: Mapped[str] = mapped_column(String(500))
