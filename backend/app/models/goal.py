from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from .lifestyle import Timestamps


class Goal(Timestamps, Base):
    __tablename__ = "goals"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_goal_owner"),
        Index("ix_goals_owner_state", "user_id", "status", "deadline"),
        CheckConstraint("deadline >= start_date", name="goal_dates"),
        CheckConstraint("priority BETWEEN 1 AND 5", name="goal_priority"),
        CheckConstraint("status IN ('draft','active','completed','archived')", name="goal_state"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str]
    category: Mapped[str] = mapped_column(String(80))
    priority: Mapped[int]
    start_date: Mapped[date]
    deadline: Mapped[date]
    current_level: Mapped[str]
    desired_outcome: Mapped[str]
    success_criteria: Mapped[str]
    status: Mapped[str] = mapped_column(default="draft")
    revision: Mapped[int] = mapped_column(default=1)
    draft: Mapped[dict | None] = mapped_column(JSONB, nullable=True)


class PlanItem(Timestamps):
    goal_id: Mapped[UUID] = mapped_column(ForeignKey("goals.id"), primary_key=True)
    key: Mapped[str] = mapped_column(String(48), primary_key=True)
    title: Mapped[str]
    description: Mapped[str]
    sequence: Mapped[int]
    completion_criteria: Mapped[str]


class Milestone(PlanItem, Base):
    __tablename__ = "milestones"
    __table_args__ = (CheckConstraint("sequence > 0", name="milestone_order"),)


class Task(PlanItem, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        ForeignKeyConstraint(["goal_id", "milestone_key"], ["milestones.goal_id", "milestones.key"]),
        CheckConstraint("credited_minutes BETWEEN 0 AND estimated_minutes", name="task_credit"),
        Index("ix_task_milestone", "goal_id", "milestone_key"),
        CheckConstraint("estimated_minutes > 0 AND sequence > 0", name="task_effort_order"),
        CheckConstraint("priority BETWEEN 1 AND 5", name="task_priority"),
        CheckConstraint("status IN ('pending','in_progress','completed')", name="task_state"),
    )
    milestone_key: Mapped[str] = mapped_column(String(48))
    credited_minutes: Mapped[int] = mapped_column(server_default="0")
    estimated_minutes: Mapped[int]
    priority: Mapped[int]
    status: Mapped[str] = mapped_column(default="pending")


class TaskDependency(Timestamps, Base):
    __tablename__ = "task_dependencies"
    __table_args__ = (
        ForeignKeyConstraint(["goal_id", "task_key"], ["tasks.goal_id", "tasks.key"]),
        ForeignKeyConstraint(["goal_id", "requires_key"], ["tasks.goal_id", "tasks.key"]),
        CheckConstraint("task_key <> requires_key", name="different_tasks"),
        Index("ix_dependency_reverse", "goal_id", "requires_key"),
    )
    goal_id: Mapped[UUID] = mapped_column(primary_key=True)
    task_key: Mapped[str] = mapped_column(String(48), primary_key=True)
    requires_key: Mapped[str] = mapped_column(String(48), primary_key=True)
