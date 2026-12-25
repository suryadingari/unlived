from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select

from app.engines.scheduler.planner import Conflict, allocate, report, validate
from app.models import DailySchedule, ScheduleItem
from app.schemas.schedule import Daily, Item, Proposal
from app.services import schedule_context as ctx


def batch(db, uid, bid, revision=None):
    ctx.serialize(db, uid)
    days = db.scalars(select(DailySchedule).filter_by(user_id=uid, batch_id=bid)
                      .order_by(DailySchedule.local_date)).all()
    if not days:
        raise HTTPException(404, "Schedule not found")
    if any(d.status != "draft" or (revision is not None and d.revision != revision) for d in days):
        raise Conflict("Schedule already confirmed or revision is stale")
    first = days[0]
    context = ctx.build(db, uid, first.local_date, len(days), first.regenerate)
    if first.snapshot != context.fingerprint:
        raise Conflict("Planning inputs changed. Generate a fresh draft")
    rows = db.scalars(select(ScheduleItem).where(
        ScheduleItem.user_id == uid, ScheduleItem.schedule_id.in_([d.id for d in days]),
        ScheduleItem.superseded_at.is_(None)).order_by(ScheduleItem.start_at)).all()
    return context, days, list(rows)


def view(row, zone):
    item = Item.model_validate(row)
    item.start_at = item.start_at.astimezone(zone)
    item.end_at = item.end_at.astimezone(zone)
    if item.superseded_at:
        item.superseded_at = item.superseded_at.astimezone(ctx.UTC)
    return item


def daily_views(days, rows):
    grouped = defaultdict(list)
    for row in sorted(rows, key=lambda b: b.start_at):
        grouped[row.schedule_id].append(row)
    return [Daily(**{k: getattr(d, k) for k in Daily.model_fields if k not in ("items", "generated_at", "confirmed_at")},
                  generated_at=d.generated_at.astimezone(ctx.UTC),
                  confirmed_at=d.confirmed_at.astimezone(ctx.UTC) if d.confirmed_at else None,
                  items=[view(r, ZoneInfo(d.timezone)) for r in grouped[d.id]]) for d in days]


def history(db, uid, start: date, days: int, include_superseded: bool):
    if start.year >= 9999:
        raise HTTPException(422, "Unsupported date")
    dates = db.scalars(select(DailySchedule).filter_by(user_id=uid, status="confirmed")
                       .where(DailySchedule.local_date >= start,
                              DailySchedule.local_date < start + timedelta(days=days))
                       .order_by(DailySchedule.local_date, DailySchedule.confirmed_at)).all()
    query = select(ScheduleItem).where(ScheduleItem.user_id == uid,
                                      ScheduleItem.schedule_id.in_([d.id for d in dates]))
    if not include_superseded:
        query = query.where(ScheduleItem.active)
    rows = db.scalars(query).all()
    if not include_superseded:
        present = {r.schedule_id for r in rows}
        dates = [d for d in dates if d.id in present]
    return daily_views(dates, rows)


def evaluate(context, blocks):
    cal = context.calendar
    validate(cal, blocks)
    # Only the requested horizon can be activated. Forecast the rest separately.
    extended = replace(cal, fixed=cal.fixed + blocks)
    projection = allocate(extended, after_horizon=True)
    validate(extended, projection)
    return report(cal, blocks, context.boundary, projection)


def describe(context, days, rows, assessment):
    return Proposal(
        batch_id=days[0].batch_id, revision=days[0].revision,
        days=daily_views(days, rows), assessment=assessment,
        reservations=[view(r, context.zone) for r in context.reservations
                      if ctx.minute(r.start_at) < context.boundary and
                      ctx.minute(r.end_at) > max(context.first, context.calendar.now)],
        replacing=[r.id for r in context.replacing],
    )


def create(db, uid, request, mode):
    context = ctx.build(db, uid, request.start, request.days, mode in ("regenerate", "revise"))
    cal = context.calendar
    if mode == "revise":
        blocks = [ctx.slot(r) for r in context.replacing]
    else:
        blocks = allocate(replace(cal, windows={d: v for d, v in cal.windows.items() if d <= cal.end}))
    if len(blocks) > 2500:
        raise HTTPException(422, "Shorten the requested horizon")
    assessment = evaluate(context, blocks)
    if mode == "feasibility":
        return assessment
    bid, now = uuid4(), ctx.now_utc()
    days = [DailySchedule(id=uuid4(), user_id=uid, batch_id=bid, local_date=d,
                          timezone=context.zone.key, generated_at=now, snapshot=context.fingerprint,
                          regenerate=mode in ("regenerate", "revise"))
            for d in cal.windows if d <= cal.end]
    db.add_all(days)
    db.flush()
    rows = []
    for b in blocks:
        day = ctx.at(b.start).astimezone(context.zone).date()
        gid, key = b.ref or (None, None)
        rows.append(ScheduleItem(
            schedule_id=days[(day - cal.start).days].id, user_id=uid, goal_id=gid, task_key=key,
            kind="task" if b.ref else "break", source="engine", segment=1 if b.ref else None,
            start_at=ctx.at(b.start), end_at=ctx.at(b.end), duration_minutes=b.minutes,
        ))
    order(rows, context)
    db.add_all(rows)
    db.flush()
    result = describe(context, days, rows, assessment)
    db.commit()
    return result


def order(rows, context):
    counts = Counter()
    for row in sorted(list(context.reservations) + rows, key=lambda r: r.start_at):
        if row.goal_id and ctx.minute(row.end_at) > context.calendar.now:
            key = row.goal_id, row.task_key
            counts[key] += 1
            if not row.active:
                row.segment = counts[key]


def review(db, uid, bid, revision=None, *, item_id=None, move=None, confirm=False):
    context, days, rows = batch(db, uid, bid, revision)
    now = ctx.now_utc()
    if item_id:
        row = next((r for r in rows if r.id == item_id), None)
        if not row:
            raise HTTPException(404, "Draft item not found")
        if row.start_at <= now or row.locked or row.execution_status != "planned":
            raise Conflict("Only unprotected future blocks can be edited")
        if move:
            day = move.start_at.astimezone(context.zone).date()
            target = next((d for d in days if d.local_date == day), None)
            if not target:
                raise Conflict("Move within this draft's dates")
            row.schedule_id = target.id
            row.start_at = move.start_at.astimezone(ctx.UTC)
            row.duration_minutes = move.duration_minutes
            row.end_at = row.start_at + timedelta(minutes=row.duration_minutes)
            row.source = "manual"
        else:
            row.superseded_at = now
            rows.remove(row)
        order(rows, context)
        for d in days:
            d.revision += 1
    assessment = evaluate(context, [ctx.slot(r) for r in rows])
    if confirm:
        now = ctx.now_utc()
        if any(r.start_at <= now for r in [*rows, *context.replacing]):
            raise Conflict("A proposed or replaced block has already started")
        for r in context.replacing:
            r.active = False
            r.superseded_at = now
        db.flush()
        for d in days:
            d.status = "confirmed"
            d.confirmed_at = now
            d.revision += 1
        for r in rows:
            r.active = True
        db.flush()
    result = describe(context, days, rows, assessment)
    if item_id or confirm:
        db.commit()
    return result


def lock_item(db, uid, item_id: UUID, data):
    ctx.serialize(db, uid)
    row = db.scalar(select(ScheduleItem).filter_by(id=item_id, user_id=uid, active=True))
    if not row:
        raise HTTPException(404, "Reservation not found")
    day = db.get(DailySchedule, row.schedule_id)
    if (day.revision != data.revision or row.execution_status != "planned"
            or row.start_at <= ctx.now_utc()):
        raise Conflict("Stale revision or item no longer editable")
    row.locked = data.locked
    day.revision += 1
    db.commit()
    return day.revision
