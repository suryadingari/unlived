"""Preliminary minute budgets. No task placement or dependency scheduling."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.models import FixedCommitment, Goal, Task, UserProfile
from app.schemas.goal import Capacity
from app.schemas.lifestyle import Commitment, Routine
from app.services import lifestyle
from app.services.availability import calculate_availability

DAY = timedelta(days=1)


def assess(db, goal, remaining: int):
    uid = goal.user_id
    profile = db.get(UserProfile, uid)
    zone = profile.timezone if profile else "UTC"
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo(zone)).date()
    start = max(today, goal.start_date)
    days = max(0, (goal.deadline - start).days + 1)
    routines = [Routine.model_validate(r) for r in lifestyle.routines(db, uid)]
    prefs = lifestyle.preferences(db, uid)
    commitments = [Commitment.model_validate(c) for c in db.scalars(
        select(FixedCommitment).filter_by(user_id=uid))]
    # Allocate each local day's minutes once, in a consistent order across assessments.
    rows = db.execute(
        select(Goal, func.sum(Task.estimated_minutes))
        .join(Task, Task.goal_id == Goal.id)
        .where(Goal.user_id == uid, Goal.status == "active", Task.status != "completed",
               Goal.deadline >= today, Goal.start_date <= goal.deadline)
        .group_by(Goal.id).order_by(Goal.deadline, Goal.priority.desc(), Goal.id)
    ).all()
    balances = {g.id: minutes for g, minutes in rows}
    other = sum(minutes for g, minutes in rows if g.id != goal.id and g.deadline >= start)
    total = reserved = 0
    patterns = {}
    # At most one 366-day window per overlapping goal, including earlier days
    # which can absorb competing work before the target starts.
    dates = set()
    for item in [goal] + [g for g, _ in rows]:
        first = max(today, item.start_date)
        for i in range((min(item.deadline, goal.deadline) - first).days + 1):
            dates.add(first + DAY * i)
    for day in sorted(dates):
        capacity = calculate_availability(day, zone, routines, commitments, prefs)
        available = capacity.total_minutes
        if day == today:
            available = sum(max(0, int((w.end.astimezone(timezone.utc) -
                              max(now, w.start.astimezone(timezone.utc))).total_seconds() // 60))
                            for w in capacity.windows)
        if day >= start:
            total += available
        for item, _ in rows:
            if item.start_date <= day <= item.deadline:
                used = min(available, balances[item.id])
                balances[item.id] -= used
                if day >= start and item.id != goal.id:
                    reserved += used
                available -= used
        if day >= start:
            patterns.setdefault(day.weekday(), []).append(available)
    free = total - reserved
    deficit = max(0, remaining - free)
    unknown = not profile or not routines or (not remaining and goal.status == "draft")
    assessment = "unknown" if unknown else "insufficient" if deficit else "fits"
    explanation = ("Save a profile, routine and plan to assess capacity." if unknown else
                   f"Short by {deficit} minutes. Reduce scope, extend the deadline or add time."
                   if deficit else "Estimated work fits the preliminary capacity.")
    result = Capacity(remaining_days=days, available_minutes=total, other_active_minutes=other,
                      reserved_minutes=reserved, allocated_minutes=min(remaining, free),
                      free_minutes=free, remaining_minutes=remaining,
                      deficit_minutes=deficit, assessment=assessment, explanation=explanation,
                      limitations=["Estimates only. No task dependencies or session packing.",
                                   "Earlier deadlines, then higher priority, get capacity first.",
                                   "Unconfirmed drafts and overdue competing goals are excluded."])
    # Share only preferred clock ranges. Omit routine labels and private events.
    work_windows = {str(r.weekday): [{"start": a.start.isoformat(timespec="minutes"),
                                      "end": a.end.isoformat(timespec="minutes")}
                                     for a in r.intervals if a.kind == "productive"]
                    for r in routines if any(a.kind == "productive" for a in r.intervals)}
    context = {"weekday_preferences": work_windows,"remaining_days": days, "free_minutes": free, "other_active_minutes": other,
               "average_free_minutes_by_weekday": {k: sum(v) // len(v) for k, v in patterns.items()},
               "preferred_hours": prefs.model_dump(mode="json")["preferred_hours"],
               "focus_minutes": prefs.focus_minutes, "break_minutes": prefs.break_minutes}
    return result, context
