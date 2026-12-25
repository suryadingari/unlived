"""Build a versioned planning input from one owner's current data."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.engines.scheduler.planner import Calendar, Conflict, Job, Slot
from app.models import FixedCommitment, Goal, ScheduleItem, UserProfile
from app.schemas.lifestyle import Commitment, Routine
from app.services import digital_twin, lifestyle
from app.services.availability import calculate_availability

DAY = timedelta(days=1)
UTC = timezone.utc


def now_utc():
    return datetime.now(UTC)


def minute(t: datetime):
    return int(t.timestamp() // 60)


def at(m: int):
    return datetime.fromtimestamp(m * 60, UTC)


def midnight(day: date, zone: ZoneInfo):
    return minute(datetime.combine(day, datetime.min.time(), zone))


def slot(row: ScheduleItem):
    return Slot(minute(row.start_at), minute(row.end_at),
                (row.goal_id, row.task_key) if row.goal_id else None)


@dataclass
class Context:
    calendar: Calendar
    zone: ZoneInfo
    fingerprint: str
    reservations: list[ScheduleItem]
    replacing: list[ScheduleItem]
    first: int
    boundary: int


def serialize(db: Session, uid: int):
    # Application-specific namespace. Fail fast rather than queue conflicting edits.
    if not db.scalar(select(func.pg_try_advisory_xact_lock(72131, uid))):
        raise Conflict("Another schedule transaction is in progress. Retry after it finishes")
    lifestyle.lock_owner(db, uid)


def build(db: Session, uid: int, start: date, days: int, regenerate: bool) -> Context:
    # The user row serializes schedule writes and the existing lifestyle writes.
    # Goal share locks pair with the existing goal revision/update locks.
    serialize(db, uid)
    profile = db.get(UserProfile, uid)
    if not profile:
        raise HTTPException(409, "Save your timezone and routines first")
    zone = ZoneInfo(profile.timezone)
    now = now_utc()
    today = now.astimezone(zone).date()
    if not today <= start <= today + 31 * DAY:
        raise HTTPException(422, "Start today or within the next 31 days")
    end = start + DAY * (days - 1)
    first, boundary = midnight(start, zone), midnight(end + DAY, zone)
    cutoff = minute(now) + int(bool(now.second or now.microsecond))
    prefs = lifestyle.preferences(db, uid)
    routines = [Routine.model_validate(r) for r in lifestyle.routines(db, uid)]
    events = [Commitment.model_validate(c) for c in db.scalars(
        select(FixedCommitment).filter_by(user_id=uid).order_by(FixedCommitment.id).limit(501))]
    goals = db.scalars(select(Goal).filter_by(user_id=uid).order_by(Goal.id)
                       .with_for_update(read=True)).all()
    active = [g for g in goals if g.status == "active"]
    if len(active) > 40 or len(events) > 500:
        raise HTTPException(422, "Planning limit: 40 active goals and 500 commitments")
    jobs = {}
    for goal in active:
        graph = digital_twin.load(db, uid, goal.id).analysis
        floats = {t.key: t.total_float for t in graph.timings}
        impacts = {b.key: b.affected_count for b in graph.ranked}
        for node in graph.nodes:
            if node.remaining_minutes:
                ref = goal.id, node.key
                jobs[ref] = Job(ref, goal.start_date, goal.deadline, node.remaining_minutes,
                                tuple((goal.id, k) for k in node.unmet), goal.priority,
                                node.priority, node.critical, floats[node.key],
                                impacts.get(node.key, 0), node.status == "in_progress")
        if len(jobs) > 500:
            raise HTTPException(422, "Planning limit: 500 unfinished tasks")

    through = min(max([end] + [g.deadline for g in active]), start + DAY * 365)
    windows = {}
    for i in range((through - start).days + 1):
        d = start + DAY * i
        spans = calculate_availability(d, profile.timezone, routines, events, prefs).windows
        windows[d] = [(max(cutoff, minute(w.start)), minute(w.end)) for w in spans
                      if minute(w.end) > cutoff]

    # Include recent work for break accounting across midnight and across batches.
    existing = db.scalars(select(ScheduleItem).filter_by(user_id=uid, active=True)
                          .where(ScheduleItem.end_at > now - DAY)
                          .order_by(ScheduleItem.start_at).limit(10001)).all()
    if len(existing) > 10000:
        raise HTTPException(422, "Too many reservations for a single projection")
    remove, keep = [], []
    for item in existing:
        block = slot(item)
        if (regenerate and not item.locked and item.execution_status == "planned"
                and max(first, cutoff) <= block.start and block.end <= boundary):
            remove.append(item)
        else:
            keep.append(item)
    for row in keep:
        b = slot(row)
        if b.end <= cutoff or b.start < max(first, cutoff) or b.start >= boundary:
            continue
        local = row.start_at.astimezone(zone).date()
        if not any(a <= b.start and b.end <= z for a, z in windows[local]):
            raise Conflict("A reservation conflicts with availability. Unlock or regenerate it")
        if b.ref and (b.ref not in jobs or not jobs[b.ref].start <= local <= jobs[b.ref].deadline):
            raise Conflict("A reservation conflicts with the active tasks or dates")
    cal = Calendar(start, end, through, windows, prefs.focus_minutes, prefs.break_minutes,
                   jobs, [slot(b) for b in keep], cutoff)
    # Compare semantically relevant inputs; never persist profile or event text in a proposal.
    inputs = [profile.timezone, prefs.model_dump(), [r.model_dump() for r in routines],
              [c.model_dump() for c in events], [(g.id, g.revision) for g in active],
              [(b.id, b.locked, b.start_at, b.end_at, b.execution_status) for b in existing],
              [b.id for b in remove]]
    fingerprint = sha256(json.dumps(inputs, default=str, sort_keys=True).encode()).hexdigest()
    return Context(cal, zone, fingerprint, keep, remove, first, boundary)
