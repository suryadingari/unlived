from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import engine
from app.engines.scheduler.planner import Calendar, Conflict, Job, Slot, allocate, validate
from app.models import ScheduleItem, Task
from app.services import schedule_context as ctx
from tests.test_goals import BASE, GOAL, M, PLAN, T, identity

ROOT = "/api/v1/schedules"
DAY = date(2027, 1, 4)
UTC = timezone.utc
WHEN = datetime(2027, 1, 4, 6, tzinfo=UTC)
MIN = timedelta(minutes=1)


def clock(mp, t):
    mp.setattr(ctx, "now_utc", lambda: t)


@pytest.fixture
def api(client, connection, monkeypatch):
    clock(monkeypatch, WHEN)
    client.headers.update(identity(connection, 1))
    setup(client)
    return client


def setup(api, zone="UTC", focus=50):
    assert api.put("/api/v1/profile", json=dict(occupation="Student", timezone=zone,
                    preferred_language="English")).status_code == 200
    assert api.put("/api/v1/preferences", json=dict(focus_minutes=focus, break_minutes=10,
                    preferred_hours=[dict(start="08:00", end="10:00"),
                                     dict(start="18:00", end="19:00")])).status_code == 200
    for i in range(3):
        r = api.post("/api/v1/routines", json=dict(weekday=i, wake_time="07:00",
                     sleep_time="22:00", intervals=[
                         dict(kind="breakfast", start="07:30", end="08:00"),
                         dict(kind="college", start="10:00", end="12:00"),
                         dict(kind="lunch", start="12:00", end="13:00"),
                         dict(kind="dinner", start="19:00", end="20:00")]))
        assert r.status_code == 201


def goal(api, name="A", effort=(80, 50), priority=3, due=0, start=0, parents=None):
    r = api.post(BASE, json=dict(GOAL, title=name, priority=priority,
                 start_date=str(DAY + timedelta(days=start)), deadline=str(DAY + timedelta(days=due))))
    gid = r.json()["id"]
    path = BASE + "/" + gid
    tasks = [dict(T, key=f"T{i+1}", sequence=i+1, estimated_minutes=m,
                  requires=parents[i] if parents else ([f"T{i}"] if i else []))
             for i, m in enumerate(effort)]
    plan = dict(PLAN, tasks=tasks, milestones=[M])
    assert api.put(path + "/draft", json=dict(revision=1, plan=plan)).status_code == 200
    assert api.post(path + "/confirm", json=dict(revision=2)).status_code == 200
    return gid


def propose(api, days=1, mode="drafts", start=DAY):
    r = api.post(ROOT + "/" + mode, json={"start": str(start), "days": days})
    assert r.status_code in (200, 201), r.text
    return r.json()


def url(p):
    return ROOT + "/drafts/" + p["batch_id"]


def confirm(api, p, status=200):
    r = api.post(url(p) + "/confirm", json={"revision": p["revision"]})
    assert r.status_code == status, r.text
    return r.json()


def items(p):
    return [b for day in p["days"] for b in day["items"]]


def move(api, p, index, time, length):
    b = items(p)[index]
    return api.put(url(p) + "/items/" + b["id"], json=dict(
        revision=p["revision"], start_at=str(time), duration_minutes=length))


def lock(api, p, index, locked=True, revision=None):
    b = items(p)[index]
    return api.put(ROOT + "/items/" + b["id"] + "/lock",
                   json=dict(revision=revision or p["revision"], locked=locked))


def calendar(minutes, jobs, **kw):
    return Calendar(DAY, DAY, DAY, {DAY: [(0, minutes)]}, 50, 10,
                    {j.ref: j for j in jobs}, kw.get("fixed", []), 0)


def job(key, effort, *, gid=1, parents=(), due=0, priority=3, critical=True, slack=0):
    return Job((UUID(int=gid), key), DAY, DAY + timedelta(days=due), effort,
               tuple((UUID(int=gid), p) for p in parents), 3, priority,
               critical, slack, 0, False)


@pytest.mark.parametrize("minutes,effort,expected", [
    (10, 3, [3]), (50, 100, [50]), (60, 100, [50]), (61, 90, [50, 10, 1]),
    (120, 120, [50, 10, 50]), (160, 125, [50, 10, 50, 10, 25]),
])
def test_focus_reference(minutes, effort, expected):
    c = calendar(minutes, [job("A", effort)])
    result = allocate(c)
    assert [s.minutes for s in result] == expected
    validate(c, result)


def test_ranking_and_fairness():
    a = job("A", 150, priority=1)
    b = job("B", 150, gid=2, priority=5, due=1)
    assert allocate(calendar(50, [b, a]))[0].ref == a.ref
    b = job("B", 150, gid=2, priority=1)
    c = calendar(120, [a, b])
    assert allocate(c) == allocate(calendar(120, [b, a]))
    assert [s.ref for s in allocate(c) if s.ref] == [a.ref, b.ref]
    optional = job("optional", 20, priority=5, critical=False, slack=20)
    assert allocate(calendar(50, [optional, a]))[0].ref == a.ref


def test_independent_replay():
    a, b = job("A", 50), job("B", 20, parents=["A"])
    c = calendar(100, [a, b])
    for bad in [[Slot(0, 1, b.ref)], [Slot(0, 51, a.ref)],
                [Slot(0, 50, a.ref), Slot(51, 61, b.ref)],
                [Slot(0, 20, a.ref), Slot(19, 30, a.ref)],
                [Slot(0, 0, a.ref)], [Slot(97, 103, a.ref)],
                [Slot(0, 40, a.ref), Slot(60, 75, a.ref)]]:
        with pytest.raises(Conflict):
            validate(c, bad)


def test_single_review_and_confirm(api, connection):
    gid = goal(api)
    p = propose(api)
    assert api.get(url(p)).json() == p
    assert not api.get(ROOT, params={"start": str(DAY)}).json()
    rows = items(p)
    assert [(b["task_key"], b["duration_minutes"]) for b in rows] == [
        ("T1", 50), (None, 10), ("T1", 30), ("T2", 20), ("T2", 30)]
    assert [b["segment"] for b in rows] == [1, None, 2, 1, 2]
    a = p["assessment"]
    assert (a["available_minutes"], a["productive_minutes"], a["break_minutes"],
            a["unused_minutes"]) == (180, 130, 10, 40)
    confirmed = confirm(api, p)
    assert all(b["active"] for b in items(confirmed))
    assert api.get(ROOT + "/daily/" + str(DAY)).json() == confirmed["days"]
    assert api.get(BASE + "/" + gid + "/progress").json()["completed_minutes"] == 0
    assert set(connection.scalars(select(Task.status))) == {"pending"}
    confirm(api, p, 409)
    extra = propose(api)
    assert not items(extra)
    assert extra["assessment"]["reserved_minutes"] == 140


def test_completed_task(api):
    gid = goal(api)
    api.put(BASE + "/" + gid + "/tasks/T1", json=dict(T, status="completed", estimated_minutes=80))
    assert {b["task_key"] for b in items(propose(api))} == {"T2"}


def test_horizon_projection(api):
    goal(api, effort=(150, 60), due=1)
    result = propose(api, mode="feasibility")
    assert result["unscheduled_minutes"] == 60
    assert result["unscheduled"][0]["reason"] == "outside_horizon"
    assert result["goals"][0]["status"] == "projected_fit"
    p = propose(api, 2)
    assert p["days"][1]["items"][0]["task_key"] == "T2"


@pytest.mark.parametrize("days", [0, 15, -1])
def test_limits(api, days):
    assert api.post(ROOT + "/drafts", json=dict(start=str(DAY), days=days)).status_code == 422


def test_fixed_and_elapsed(api, monkeypatch):
    clock(monkeypatch, WHEN.replace(hour=8, minute=12, second=1))
    goal(api, effort=(300,))
    for start, end in [("08:45", "09:15"), ("09:00", "09:30")]:
        api.post("/api/v1/commitments", json=dict(title="Lab", category="Class",
                 on_date=str(DAY), start_time=start, end_time=end))
    p = propose(api)
    assert p["assessment"]["available_minutes"] == 122
    assert items(p)[0]["start_at"].endswith("08:13:00Z")
    assert items(p)[1]["start_at"].endswith("09:30:00Z")
    assert p["assessment"]["goals"][0]["deficit_minutes"] == 188


def test_move_remove_revision_and_history(api):
    goal(api, effort=(30,))
    p = propose(api)
    assert move(api, p, 0, WHEN.replace(hour=11), 20).status_code == 409
    assert move(api, p, 0, WHEN.replace(hour=8), 35).status_code == 409
    q = move(api, p, 0, WHEN.replace(hour=9), 20).json()
    assert q["revision"] == 2 and items(q)[0]["source"] == "manual"
    confirm(api, p, 409)
    first = confirm(api, q)
    revision = propose(api, mode="revise")
    r = api.delete(url(revision)+"/items/"+items(revision)[0]["id"]+"?revision=1")
    assert r.status_code == 200 and not items(r.json())
    confirm(api, r.json())
    assert not api.get(ROOT+"/daily/"+str(DAY)).json()
    past = api.get(ROOT+"/daily/"+str(DAY)+"?history=true").json()
    assert past[0]["items"][0]["id"] == items(first)[0]["id"]
    assert past[0]["items"][0]["superseded_at"]


def test_changing_parent_invalidates_child(api):
    goal(api, effort=(20, 10))
    p = propose(api)
    assert move(api, p, 0, WHEN.replace(hour=9), 20).status_code == 409
    assert move(api, p, 0, WHEN.replace(hour=8), 15).status_code == 409
    assert api.get(url(p)).json() == p


@pytest.mark.parametrize("change", ["preference", "commitment", "routine", "dependency", "goal"])
def test_stale_inputs(api, change):
    gid = goal(api)
    p = propose(api)
    if change == "preference":
        r = api.put("/api/v1/preferences", json={"focus_minutes": 40})
    elif change == "commitment":
        r = api.post("/api/v1/commitments", json=dict(title="Call", category="Work",
                     weekday=0, start_time="08:00", end_time="09:00"))
    elif change == "routine":
        r = api.put("/api/v1/routines/0", json=dict(weekday=0, wake_time="09:00", sleep_time="22:00"))
    elif change == "dependency":
        r = api.put(BASE+"/"+gid+"/tasks/T2/dependencies", json={"requires": []})
    else:
        r = api.post(BASE+"/"+gid+"/archive")
    assert r.status_code in (200, 201)
    confirm(api, p, 409)


def test_overlap_and_lock(api):
    goal(api, effort=(100,))
    first = propose(api)
    second = propose(api)
    active = confirm(api, first)
    confirm(api, second, 409)
    assert lock(api, active, 0).status_code == 200
    replacement = propose(api, mode="regenerate")
    assert items(active)[0]["id"] not in replacement["replacing"]
    assert replacement["reservations"][0]["locked"]
    assert lock(api, active, 0, False, 3).status_code == 200
    confirm(api, replacement, 409)


def test_database_exclusion(api, connection):
    goal(api, effort=(25,))
    confirmed = confirm(api, propose(api))
    row = connection.execute(select(ScheduleItem.__table__).where(ScheduleItem.active)).one()
    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(ScheduleItem.__table__.insert().values(
            user_id=1, schedule_id=row.schedule_id, kind="break", source="manual",
            duration_minutes=25, active=True, start_at=row.start_at, end_at=row.end_at))
    assert len(items(confirmed)) == 1


def test_competing_transactions(api):
    goal(api)
    # Two independent live PostgreSQL transactions compete for the scheduler mutex.
    with Session(engine) as contender, ThreadPoolExecutor(1) as pool:
        assert contender.scalar(select(func.pg_try_advisory_xact_lock(72131, 1)))
        response = pool.submit(api.post, ROOT+"/drafts", json={"start": str(DAY)}).result(timeout=5)
        assert response.status_code == 409 and "transaction" in response.json()["detail"]
    confirm(api, propose(api))


def test_rollback(api, connection):
    goal(api, effort=(40,))
    old = confirm(api, propose(api))
    new = propose(api, mode="regenerate")

    def fail(conn, cursor, statement, *args):
        if statement.startswith("UPDATE daily_schedules"):
            raise IntegrityError("test", None, Exception("private detail"))

    event.listen(connection, "before_cursor_execute", fail)
    try:
        r = api.post(url(new)+"/confirm", json={"revision": 1})
        assert r.status_code == 409 and "private" not in r.text
    finally:
        event.remove(connection, "before_cursor_execute", fail)
    assert api.get(ROOT+"/daily/"+str(DAY)).json() == old["days"]


def test_isolation(api, connection):
    goal(api)
    p = propose(api)
    other = identity(connection, 2)
    assert api.get(url(p), headers=other).status_code == 404
    assert api.post(url(p)+"/confirm", json={"revision": 1}, headers=other).status_code == 404
    active = confirm(api, p)
    assert api.get(ROOT+"/daily/"+str(DAY), headers=other).json() == []
    assert api.put(ROOT+"/items/"+items(active)[0]["id"]+"/lock", headers=other,
                   json=dict(revision=2, locked=True)).status_code == 404


def test_protected(client):
    count = 0
    for path, ops in client.get("/openapi.json").json()["paths"].items():
        if path.startswith(ROOT):
            for method, op in ops.items():
                assert op["security"]
                assert client.request(method, path).status_code == 401
                count += 1
    assert count == 11


@pytest.mark.parametrize("day,capacity", [(date(2027, 3, 14), 180), (date(2027, 11, 7), 300)])
def test_dst(api, monkeypatch, day, capacity):
    clock(monkeypatch, datetime.combine(day-timedelta(days=1), datetime.min.time(), UTC))
    api.put("/api/v1/profile", json=dict(timezone="America/New_York", occupation="Student",
                                        preferred_language="English"))
    api.put("/api/v1/preferences", json=dict(focus_minutes=50, break_minutes=10))
    assert api.post("/api/v1/routines", json=dict(weekday=6, wake_time="00:00",
                    sleep_time="04:00")).status_code == 201
    offset = (day-DAY).days
    goal(api, effort=(400,), start=offset, due=offset)
    p = propose(api, start=day)
    assert p["assessment"]["available_minutes"] == capacity
    assert p["assessment"]["productive_minutes"] == capacity // 60 * 50
    for b in items(p):
        assert datetime.fromisoformat(b["end_at"]) - datetime.fromisoformat(b["start_at"]) == b["duration_minutes"] * MIN


def test_overnight(api):
    api.put("/api/v1/preferences", json=dict(focus_minutes=50, break_minutes=10))
    api.put("/api/v1/routines/0", json=dict(weekday=0, wake_time="23:00", sleep_time="02:00"))
    goal(api, effort=(170,), due=1)
    p = propose(api, 2)
    assert items(p)[0]["start_at"].endswith("23:00:00Z")
    assert p["days"][1]["items"][0]["start_at"].endswith("00:00:00Z")
    assert items(p)[0]["duration_minutes"] == 50


def test_expired_proposal(api, monkeypatch):
    goal(api)
    p = propose(api)
    clock(monkeypatch, WHEN.replace(hour=9))
    confirm(api, p, 409)


def test_no_capacity(api):
    goal(api, effort=(200,), start=3, due=3)
    p = propose(api, 4)
    assert not items(p)
    assert p["assessment"]["goals"][0]["deficit_minutes"] == 200


def test_three_goals(api, monkeypatch, connection):
    ids = [goal(api, "Exams", (80, 50), 5),
           goal(api, "Python", (140, 80), 4, 1),
           goal(api, "Portfolio", (100, 80, 70), 2, 2, parents=[[], [], ["T1", "T2"]])]
    p = propose(api, 3)
    assert api.get(url(p)).json() == p
    by_ref = Counter()
    previous = None
    for b in items(p):
        start, end = map(datetime.fromisoformat, [b["start_at"], b["end_at"]])
        assert not previous or previous <= start
        assert end > start and end-start == MIN*b["duration_minutes"]
        previous = end
        hour = start.hour
        assert (8 <= hour < 10 and end <= start.replace(hour=10, minute=0)) or (
            hour == 18 and end <= start.replace(hour=19, minute=0))
        if b["kind"] == "task":
            i = ids.index(b["goal_id"])
            key = b["task_key"]
            if i < 2 and key == "T2":
                assert by_ref[i, "T1"] == [80, 140][i]
            if i == 2 and key == "T3":
                assert by_ref[i, "T1"] == 100 and by_ref[i, "T2"] == 80
            by_ref[i, key] += b["duration_minutes"]
            assert by_ref[i, key] <= [(80, 50), (140, 80), (100, 80, 70)][i][int(key[1:])-1]
    print("DEMO", [(r["start_at"][5:16],r["duration_minutes"],
                   (ids.index(r["goal_id"]),r["task_key"]) if r["goal_id"] else "break")
                   for r in items(p)])
    a = p["assessment"]
    print("TOTALS", {k:v for k,v in a.items() if k.endswith("minutes")},
          [(ids.index(g["goal_id"]),g["deficit_minutes"]) for g in a["goals"]])
    assert a["available_minutes"] == 540
    assert a["productive_minutes"] == 450
    assert a["break_minutes"] == 30
    assert a["unscheduled_minutes"] == 150
    saved = confirm(api, p)
    tomorrow = saved["days"][1]["items"][0]
    index = items(saved).index(tomorrow)
    assert lock(api, saved, index).status_code == 200
    clock(monkeypatch, WHEN+timedelta(days=1))
    assert lock(api, saved, 0).status_code == 409
    before = api.get(ROOT+"/daily/"+str(DAY)).json()
    future = propose(api, 2, "regenerate", DAY+timedelta(days=1))
    assert tomorrow["id"] in [v["id"] for v in future["reservations"]]
    confirm(api, future)
    assert api.get(ROOT+"/daily/"+str(DAY)).json() == before
    active = api.get(ROOT, params=dict(start=str(DAY), days=3)).json()
    assert any(b["id"]==tomorrow["id"] and b["locked"] for d in active for b in d["items"])
    assert set(connection.scalars(select(Task.status))) == {"pending"}
    print("REGEN",len(future["replacing"]),len(items(future)),future["assessment"]["reserved_minutes"])
