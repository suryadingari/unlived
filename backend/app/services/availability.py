"""Minute-resolution capacity, independent of the database and scheduler."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.schemas.lifestyle import (
    Availability, Commitment, Preferences, Routine, Window, span, unique_minutes,
)


def weekly_minutes(routine: Routine) -> set[int]:
    return {(routine.weekday * 1440 + m) % 10080
            for m in span(routine.wake_time, routine.sleep_time)}


def calculate_availability(day: date, zone: str, routines: list[Routine],
                           commitments: list[Commitment], preferences: Preferences) -> Availability:
    yesterday = day - timedelta(days=1)
    eligible: set[int] = set()
    preferred = unique_minutes(preferences.preferred_hours)
    for routine in routines:
        if routine.weekday not in (day.weekday(), yesterday.weekday()):
            continue
        offset = 0 if routine.weekday == day.weekday() else -1440
        blocked = unique_minutes([a for a in routine.intervals if a.kind != "productive"])
        daily = unique_minutes([a for a in routine.intervals if a.kind == "productive"])
        for m in span(routine.wake_time, routine.sleep_time):
            local = m + offset
            if 0 <= local < 1440 and local not in blocked:
                if (not daily or local in daily) and (not preferred or local in preferred):
                    eligible.add(local)

    for item in commitments:
        for anchor, offset in ((day, 0), (yesterday, -1440)):
            if item.weekday == anchor.weekday() or item.on_date == anchor:
                eligible.difference_update(m + offset for m in span(item.start_time, item.end_time))

    # Walk real elapsed minutes so DST gaps disappear and repeated hours retain both offsets.
    tz = ZoneInfo(zone)
    midnight = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)
    windows: list[Window] = []
    total = 0
    step = timedelta(minutes=1)
    for i in range(-1440, 2880):
        instant = midnight + i * step
        local_time = instant.astimezone(tz)
        if local_time.date() != day or local_time.hour * 60 + local_time.minute not in eligible:
            continue
        total += 1
        end = (instant + step).astimezone(tz)
        if windows and windows[-1].end.astimezone(timezone.utc) == instant:
            windows[-1].end = end
        else:
            windows.append(Window(start=local_time, end=end))
    return Availability(day=day, timezone=zone, windows=windows, total_minutes=total)
