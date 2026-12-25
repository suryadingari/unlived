from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from .user import User


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class UserProfile(Timestamps, Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    user: Mapped[User] = relationship()
    occupation: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(128))
    preferred_language: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(String(2000))
    onboarding_completed: Mapped[bool] = mapped_column(default=False, server_default="false")


class UserPreferences(Timestamps, Base):
    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint("focus_minutes BETWEEN 1 AND 240", name="ck_focus_duration"),
        CheckConstraint("break_minutes BETWEEN 1 AND 120", name="ck_break_duration"),
        CheckConstraint("autonomy IN ('manual','suggest','internal')", name="ck_autonomy"),
        CheckConstraint("require_approval OR autonomy = 'internal'", name="ck_approval"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    preferred_hours: Mapped[list[dict]] = mapped_column(JSONB)
    distractions: Mapped[list[str]] = mapped_column(JSONB)
    focus_minutes: Mapped[int]
    break_minutes: Mapped[int]
    motivation_style: Mapped[str] = mapped_column(String(80))
    notifications: Mapped[dict] = mapped_column(JSONB)
    autonomy: Mapped[str] = mapped_column(String(16), server_default="manual")
    require_approval: Mapped[bool] = mapped_column(server_default="true")


class DailyRoutine(Timestamps, Base):
    __tablename__ = "daily_routines"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_routine_day"),
        CheckConstraint("wake_time <> sleep_time", name="ck_routine_times"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    weekday: Mapped[int] = mapped_column(primary_key=True)
    wake_time: Mapped[time]
    sleep_time: Mapped[time]
    intervals: Mapped[list[dict]] = mapped_column(JSONB)


class FixedCommitment(Timestamps, Base):
    __tablename__ = "fixed_commitments"
    __table_args__ = (
        CheckConstraint("(weekday IS NULL) <> (on_date IS NULL)", name="ck_commitment_repeat"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_commitment_day"),
        CheckConstraint("start_time <> end_time", name="ck_commitment_times"),
        Index("ix_commitment_week", "user_id", "weekday"),
        Index("ix_commitment_date", "user_id", "on_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(String(2000))
    category: Mapped[str] = mapped_column(String(80))
    weekday: Mapped[int | None]
    on_date: Mapped[date | None]
    start_time: Mapped[time]
    end_time: Mapped[time]
