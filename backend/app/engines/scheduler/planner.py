"""Pure single-person minute allocation. Times are UTC half-open minute offsets."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from app.schemas.schedule import Assessment, Outlook, Shortfall

Ref = tuple[UUID, str]


@dataclass(frozen=True)
class Job:
    ref: Ref
    start: date
    deadline: date
    effort: int
    parents: tuple[Ref, ...]
    goal_priority: int
    priority: int
    critical: bool
    total_float: int
    descendants: int
    in_progress: bool


@dataclass(frozen=True)
class Slot:
    start: int
    end: int
    ref: Ref | None

    @property
    def minutes(self):
        return self.end - self.start


class Conflict(ValueError):
    pass


@dataclass
class Calendar:
    start: date
    end: date
    through: date
    windows: dict[date, list[tuple[int, int]]]
    focus: int
    rest: int
    jobs: dict[Ref, Job]
    fixed: list[Slot]
    now: int


def chunks(cal: Calendar):
    """Split availability at reservations. Never join across dates."""
    ordered = sorted(cal.fixed, key=lambda x: x.start)
    i = 0
    for day in sorted(cal.windows):
        for first, last in cal.windows[day]:
            while i < len(ordered) and ordered[i].end <= first:
                i += 1
            j = i
            cursor = first
            while j < len(ordered) and ordered[j].start < last:
                b = ordered[j]
                if b.start > cursor:
                    yield day, cursor, b.start
                cursor = max(cursor, b.end)
                j += 1
            if cursor < last:
                yield day, cursor, last


def validate(cal: Calendar, proposed: list[Slot]):
    """Independent chronological replay, including reservations beyond the draft."""
    totals = Counter()
    fixed_ids = {id(s) for s in cal.fixed}
    previous = last_work = None
    run = 0
    by_start = {a: (b, d) for d, windows in cal.windows.items() for a, b in windows}
    from bisect import bisect_right
    starts = sorted(by_start)
    for b in sorted(cal.fixed + proposed, key=lambda x: x.start):
        fixed = id(b) in fixed_ids
        if b.minutes <= 0 or (previous is not None and previous > b.start):
            raise Conflict("Overlapping or empty blocks")
        previous = b.end
        position = bisect_right(starts, b.start) - 1
        day = None
        if position >= 0:
            limit, day = by_start[starts[position]]
            if b.end > limit:
                day = None
        if not fixed and (not day or b.start < cal.now):
            raise Conflict("Block outside available time")
        if b.ref is None:
            if not fixed and b.minutes != cal.rest:
                raise Conflict("Break length must match preferences")
            continue
        if last_work is None or b.start - last_work >= cal.rest:
            run = 0
        run += b.minutes
        last_work = b.end
        if b.end <= cal.now:
            continue
        if run > cal.focus and b.start >= cal.now:
            raise Conflict("Focus limit exceeded. Leave a full break")
        if b.ref not in cal.jobs:
            if fixed:
                continue
            raise Conflict("Task is unavailable")
        job = cal.jobs[b.ref]
        if not fixed and not job.start <= day <= job.deadline:
            raise Conflict("Work must stay within goal dates")
        if b.start >= cal.now and any(totals[p] < cal.jobs[p].effort for p in job.parents):
            raise Conflict("A prerequisite is not projected to finish first")
        totals[b.ref] += b.minutes
        if totals[b.ref] > job.effort:
            raise Conflict("Reserved work exceeds remaining effort")


def allocate(cal: Calendar, *, after_horizon=False) -> list[Slot]:
    """Reserve existing effort up front. Parent release waits for its last block."""
    left = {k: j.effort for k, j in cal.jobs.items()}
    releases = defaultdict(int)
    used = Counter()
    booked = sorted((b for b in cal.fixed if b.ref), key=lambda b: b.start)
    for b in booked:
        if b.end > cal.now and b.ref in left:
            left[b.ref] -= b.minutes
            releases[b.ref] = max(releases[b.ref], b.end)
            used[b.ref[0]] += b.minutes
    windows = [(d, a, z) for d, a, z in chunks(cal) if not after_horizon or d > cal.end]
    capacity = Counter()
    for d, a, z in windows:
        capacity[d] += z - a
    results = []
    last, run, i = None, 0, 0
    for day, cursor, limit in windows:
        while i < len(booked) and booked[i].end <= cursor:
            b = booked[i]
            if last is None or b.start - last >= cal.rest:
                run = 0
            run += b.minutes
            last = b.end
            i += 1
        # Leave a recovery gap before fixed work unless it fits the same session.
        stop = limit
        if i < len(booked) and booked[i].start - limit < cal.rest:
            stop = min(stop, booked[i].start - cal.rest)
        for_deadline = {}
        while cursor < stop:
            if last is None or cursor - last >= cal.rest:
                run = 0
            if run >= cal.focus:
                if cursor + cal.rest >= stop:
                    break
                results.append(Slot(cursor, cursor + cal.rest, None))
                cursor += cal.rest
                run = 0
            available = []
            workload = Counter()
            for k, job in cal.jobs.items():
                if left[k] <= 0 or not job.start <= day <= job.deadline:
                    continue
                workload[k[0]] += left[k]
                if all(left[p] <= 0 and releases[p] <= cursor for p in job.parents):
                    available.append(job)
            if not available:
                break

            def rank(j):
                gid, key = j.ref
                if j.deadline not in for_deadline:
                    for_deadline[j.deadline] = sum(m for d, m in capacity.items()
                                                   if day <= d <= j.deadline)
                slack = for_deadline[j.deadline] - workload[gid]
                return (j.deadline, used[gid], slack, -j.goal_priority, not j.critical,
                        j.total_float, -j.descendants, not j.in_progress, -j.priority, gid, key)

            job = min(available, key=rank)
            k = job.ref
            take = min(left[k], cal.focus - run, stop - cursor)
            results.append(Slot(cursor, cursor + take, k))
            if len(results) > 20000:
                raise Conflict("Too many segments. Increase focus duration or reduce workload")
            cursor += take
            run += take
            last = cursor
            releases[k] = max(releases[k], cursor)
            used[k[0]] += take
            left[k] -= take
    # No trailing break unless it separates two work sessions.
    result = []
    following = None
    for block in reversed(results):
        if block.ref:
            following = block.start
        elif following != block.end:
            continue
        result.append(block)
    return result[::-1]


def report(cal: Calendar, proposed: list[Slot], boundary: int, projection: list[Slot]) -> Assessment:
    booked, future, projected = Counter(), Counter(), Counter()
    work = breaks = reserved = total = 0
    windows = [(a, b) for day, spans in cal.windows.items() if day <= cal.end for a, b in spans]
    total = sum(b - a for a, b in windows)
    for block in cal.fixed + proposed:
        if block.ref and block.end > cal.now:
            if block.end <= boundary:
                booked[block.ref] += block.minutes
            else:
                future[block.ref] += block.minutes
    for block in cal.fixed:
        reserved += sum(max(0, min(block.end, b) - max(block.start, a)) for a, b in windows)
    for block in proposed:
        if block.ref:
            work += block.minutes
        else:
            breaks += block.minutes
    for block in projection:
        if block.ref:
            projected[block.ref] += block.minutes
    needs, deficits, deadlines = Counter(), Counter(), {}
    missing = []
    for k, j in cal.jobs.items():
        gid, key = k
        deadlines[gid] = j.deadline
        needs[gid] += j.effort
        left = j.effort - booked[k]
        if left <= 0:
            continue
        for count, reason in [(future[k], "reserved_later"), (projected[k], "outside_horizon")]:
            if count:
                missing.append(Shortfall(goal_id=gid, task_key=key, minutes=count, reason=reason))
                left -= count
        if left:
            deficits[gid] += left
            blocked = any(booked[p] + future[p] + projected[p] < cal.jobs[p].effort for p in j.parents)
            reason = ("deadline_passed" if j.deadline < cal.start else
                      "projection_limit" if j.deadline > cal.through else
                      "dependency" if blocked else "deadline_capacity")
            missing.append(Shortfall(goal_id=gid, task_key=key, minutes=left, reason=reason))
    outlook = []
    for gid, due in deadlines.items():
        unknown = due > cal.through and deficits[gid] > 0
        outlook.append(Outlook(goal_id=gid, deadline=due, remaining_minutes=needs[gid],
                               deficit_minutes=None if unknown else deficits[gid],
                               status="beyond_projection" if unknown else
                               "projected_deficit" if deficits[gid] else "projected_fit"))
    return Assessment(start=cal.start, end=cal.end, projected_through=cal.through,
                      available_minutes=total, productive_minutes=work, break_minutes=breaks,
                      reserved_minutes=reserved, unused_minutes=total-work-breaks-reserved,
                      unscheduled_minutes=sum(x.minutes for x in missing),
                      unscheduled=missing, goals=outlook)
