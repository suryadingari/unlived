"""Replay planned effort and journal credits by local day."""
from collections import Counter, defaultdict
from math import ceil


def summarize(today, pairs, blocks, logs):
    tasks = {}
    current = {}
    for g, t in pairs:
        current[g.id, t.key] = t.estimated_minutes if t.status == "completed" else t.credited_minutes
        tasks[g.id, t.key] = dict(goal_id=g.id, task_key=t.key, title=f"{g.title} / {t.title}",
                                  estimate=t.estimated_minutes, deadline=g.deadline,
                                  available=g.start_date <= today and t.status != "completed",
                                  completed=t.status == "completed", blocks=[], postponed=0,
                                  debt=0, signals=0)
    days = defaultdict(list)
    history, causes = [], Counter()
    linked = {}
    for log in logs:
        key = log.goal_id, log.task_key
        if key not in tasks:
            continue
        task = tasks[key]

        delayed = log.outcome in ("postponed", "missed")
        signal = delayed and log.reason in ("distraction", "low motivation")
        task["signals"] += int(signal)
        task["postponed"] += int(log.outcome == "postponed")
        if log.reason != "unspecified" and log.outcome != "completed":
            causes[log.reason] += 1
        days[log.day].append((key, 0, log.actual, log.credit, delayed and not log.item_id))
        history.append(dict(day=log.day, title=task["title"], outcome=log.outcome,
                            actual=log.actual, credit=log.credit, reason=log.reason,
                            note=log.note, signal=signal, planned=None))
        if log.item_id:
            linked[log.item_id] = history[-1]
    count = logged = 0
    for block, day in blocks:
        key = block.goal_id, block.task_key
        if key not in tasks:
            continue
        days[day].append((key, block.duration_minutes, 0, 0, False))
        count += 1
        if block.id in linked:
            logged += 1
            linked[block.id]["planned"] = block.duration_minutes
        elif tasks[key]["available"]:
            tasks[key]["blocks"].append(dict(id=block.id, day=day, minutes=block.duration_minutes,
                                             start=block.start_at))
    due, earned = Counter(), Counter()
    trend = []
    balance = 0
    for day in sorted(days):
        planned = actual = 0
        opening = balance
        for key, minutes, spent, credit, deferred in days[day]:
            task = tasks[key]
            planned += minutes
            actual += spent
            due[key] = task["estimate"] if deferred else min(task["estimate"], due[key] + minutes)
            earned[key] += credit
            debt = max(0, due[key] - earned[key])
            balance += debt - task["debt"]
            task["debt"] = debt
        trend.append(dict(day=day, planned=planned, actual=actual, variance=actual-planned,
                          change=balance-opening, debt=balance))
    # Direct goal edits can complete or reopen work outside the journal.
    adjustment = 0
    for key, task in tasks.items():
        revised = max(0, due[key] - current[key])
        adjustment += revised - task["debt"]
        task["debt"] = revised
    if adjustment:
        balance += adjustment
        if not trend or trend[-1]["day"] != today:
            trend.append(dict(day=today, planned=0, actual=0, variance=0, change=0, debt=0))
        trend[-1]["debt"] = balance
        trend[-1]["change"] += adjustment
    for task in tasks.values():
        days_left = (task["deadline"] - today).days + 1
        task["daily"] = ceil(task["debt"] / max(1, days_left))
        task["overdue"] = days_left <= 0
    return dict(today=today, tasks=list(tasks.values()), history=history[::-1],
                causes=dict(causes.most_common()), trend=trend[::-1], debt=balance,
                elapsed=count, logged=logged, completed=sum(t["completed"] for t in tasks.values()))
