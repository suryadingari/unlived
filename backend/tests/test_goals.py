from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from uuid import UUID

import httpx
import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token
from app.integrations.sarvam import SarvamClient
from app.models import User, Milestone, TaskDependency
from app.services import decomposition

BASE = "/api/v1/goals"
DAY = (datetime.now(timezone.utc).date() + timedelta(days=2))
GOAL = dict(title="Python", description="Private notes", category="Study", priority=4,
            start_date=DAY.isoformat(), deadline=DAY.isoformat(), current_level="Beginner",
            desired_outcome="Write Python", success_criteria="Pass 3 exercises")
M = dict(key="M1", title="Basics", description="Learn basics", sequence=1,
         completion_criteria="Pass exercises")
T = dict(M, key="T1", milestone_key="M1", estimated_minutes=30, priority=3, requires=[])
PLAN = dict(interpretation="Basics", success_criteria="Solve exercises", milestones=[M],
            tasks=[T, dict(T, key="T2", sequence=2, estimated_minutes=60, requires=["T1"])],
            assumptions=[], limitations=[])


def identity(conn, uid):
    conn.execute(User.__table__.insert().values(id=uid, email=f"person{uid}@example.com",
                 full_name="Private Name", hashed_password="unused", is_active=True))
    return {"Authorization": "Bearer " + create_access_token(uid)}


def mock_provider(monkeypatch, body, status=200, finish="stop"):
    from app.core.config import settings
    from pydantic import SecretStr
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(status, json={"model": "sarvam-105b", "choices": [
            {"finish_reason": finish, "message": {"role": "assistant", "content": body}}
        ]})

    cfg = settings.model_copy(update={"SARVAM_API_KEY": SecretStr("synthetic"),
                                      "SARVAM_MAX_RETRIES": 0})
    monkeypatch.setattr(decomposition, "SarvamClient",
                        lambda: SarvamClient(cfg, transport=httpx.MockTransport(handle)))
    return requests


@pytest.fixture
def api(client, connection, monkeypatch):
    mock_provider(monkeypatch, json.dumps(PLAN))
    client.headers.update(identity(connection, 1))
    return client


def create(api):
    r = api.post(BASE, json=GOAL)
    assert r.status_code == 201
    assert r.json()["status"] == "draft"
    return BASE + "/" + r.json()["id"]


def activate(api):
    path = create(api)
    r = api.put(path + "/draft", json={"plan": PLAN, "revision": 1})
    assert r.status_code == 200
    assert api.post(path + "/confirm", json={"revision": 2}).status_code == 200
    return path


def lifestyle(api):
    assert api.put("/api/v1/profile", json=dict(occupation="Private job", timezone="UTC",
                    preferred_language="English")).status_code == 200
    assert api.post("/api/v1/routines", json=dict(weekday=DAY.weekday(), wake_time="09:00",
                    sleep_time="11:00")).status_code == 201


def test_crud(api):
    p = create(api)
    create(api)
    assert len(api.get(BASE).json()) == 2
    assert api.put(p, json=dict(GOAL, title="New")).json()["title"] == "New"
    assert api.get(p).json()["title"] == "New"
    assert api.post(p + "/archive").json()["status"] == "archived"
    assert api.put(p, json=GOAL).status_code == 409
    assert api.post(BASE, json=dict(GOAL, user_id=2)).status_code == 422
    assert api.post(BASE, json=dict(GOAL, deadline="2000-01-01")).status_code == 422


def test_decomposition_review(api, monkeypatch):
    lifestyle(api)
    requests = mock_provider(monkeypatch, json.dumps(PLAN))
    p = create(api)
    draft = api.post(p + "/decompose")
    assert draft.status_code == 200
    assert draft.json()["topological_order"] == ["T1", "T2"]
    assert api.get(p + "/draft").json() == draft.json()
    assert api.get(p).json()["tasks"] == []
    payload = requests[0]
    assert payload["max_tokens"] == 4096 and "tools" not in payload
    assert "Private" not in str(payload) and "example.com" not in str(payload)
    plan = draft.json()["plan"]
    plan["tasks"][0]["title"] = "Reviewed"
    assert api.put(p + "/draft", json=dict(plan=plan, revision=2)).status_code == 200
    assert api.post(p + "/confirm", json=dict(revision=2)).status_code == 409
    r = api.post(p + "/confirm", json=dict(revision=3))
    assert r.json()["tasks"][0]["title"] == "Reviewed"
    assert r.json()["status"] == "active"
    assert api.post(p + "/confirm", json=dict(revision=3)).status_code == 409


@pytest.mark.parametrize("change", [
    dict(key="T1"), dict(requires=["T2"]), dict(requires=["missing"]),
    dict(requires=["T1", "T1"]), dict(milestone_key="M2"), dict(estimated_minutes=-1),
    dict(status="completed"), dict(goal_id="other"),
])
def test_invalid_draft(api, change):
    plan = deepcopy(PLAN)
    plan["tasks"][1].update(change)
    p = create(api)
    assert api.put(p + "/draft", json=dict(revision=1, plan=plan)).status_code == 422
    assert api.get(p + "/draft").status_code == 404


def test_cycle_generated(api, monkeypatch):
    plan = deepcopy(PLAN)
    plan["tasks"][0]["requires"] = ["T2"]
    calls = mock_provider(monkeypatch, json.dumps(plan))
    p = create(api)
    assert api.post(p + "/decompose").status_code == 502
    assert len(calls) == 2
    assert api.get(p).json()["revision"] == 1


@pytest.mark.parametrize("body,status,finish,expected", [
    ("{}", 200, "stop", 502), (None, 200, "length", 502),
    ("bad", 503, "stop", 502), ("bad", 429, "stop", 503),
])
def test_provider_errors(api, monkeypatch, body, status, finish, expected):
    mock_provider(monkeypatch, body, status, finish)
    p = create(api)
    assert api.post(p + "/decompose").status_code == expected
    assert api.get(p + "/draft").status_code == 404


def test_sensitive_input(api, monkeypatch):
    calls = mock_provider(monkeypatch, json.dumps(PLAN))
    p = create(api)
    api.put(p, json=dict(GOAL, title="Contact person@example.com"))
    assert api.post(p + "/decompose").status_code == 422
    assert not calls


def test_manual_management(api):
    p = activate(api)
    m = dict(M, key="M2", sequence=2)
    assert api.post(p + "/milestones", json=m).status_code == 201
    assert api.put(p + "/milestones/M2", json=dict(m, title="New")).json()["milestones"][1]["title"] == "New"
    t = dict(T, key="T3", milestone_key="M2", sequence=3)
    assert api.post(p + "/tasks", json=t).status_code == 201
    assert api.put(p + "/tasks/T1", json=dict(T, status="completed")).status_code == 200
    assert api.get(p + "/progress").json() == dict(estimated_minutes=120, completed_minutes=30,
                                                   progress_percent=25)
    assert api.put(p + "/tasks/T1/dependencies", json={"requires": ["T2"]}).status_code == 422
    assert api.put(p + "/tasks/T3/dependencies", json={"requires": ["T2"]}).status_code == 200
    assert api.get(p).json()["topological_order"] == ["T1", "T2", "T3"]
    assert api.put(p + "/tasks/T3/dependencies", json={"requires": []}).status_code == 200


def test_foreign_task(api, connection):
    p, q = activate(api), activate(api)
    api.post(q + "/tasks", json=dict(T, key="outside"))
    assert api.put(p + "/tasks/T1/dependencies", json={"requires": ["outside"]}).status_code == 422
    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(TaskDependency.__table__.insert().values(
            goal_id=UUID(p.split("/")[-1]), task_key="T1", requires_key="outside"))


def test_shared_capacity(api):
    lifestyle(api)
    a = activate(api)
    b = create(api)
    draft = api.post(b + "/decompose").json()
    f = draft["feasibility"]
    assert f["available_minutes"] == 120 and f["reserved_minutes"] == 90
    assert f["assessment"] == "insufficient" and f["deficit_minutes"] == 60
    assert api.post(b + "/confirm", json={"revision": 2}).status_code == 200
    budgets = [api.get(p + "/feasibility").json() for p in (a, b)]
    assert sum(x["free_minutes"] for x in budgets) == 120
    api.post(a + "/archive")
    assert api.get(b + "/feasibility").json()["assessment"] == "fits"


def test_failed_confirmation_rolls_back(api, connection):
    p = create(api)
    api.post(p + "/decompose")

    def fail(conn, cursor, statement, *args):
        if statement.startswith("INSERT INTO tasks"):
            raise RuntimeError("Simulated failure")

    event.listen(connection, "before_cursor_execute", fail)
    try:
        with pytest.raises(RuntimeError, match="Simulated"):
            api.post(p + "/confirm", json={"revision": 2})
    finally:
        event.remove(connection, "before_cursor_execute", fail)
    assert not connection.scalar(select(Milestone.key))
    assert api.get(p + "/draft").json()["revision"] == 2
    assert api.post(p + "/confirm", json={"revision": 2}).status_code == 200


def test_owner(api, connection):
    p = activate(api)
    other = identity(connection, 2)
    assert api.get(BASE, headers=other).json() == []
    for suffix in ("", "/feasibility", "/progress", "/draft"):
        assert api.get(p + suffix, headers=other).status_code == 404
    for suffix in ("/archive", "/decompose"):
        assert api.post(p + suffix, headers=other).status_code == 404
    for suffix, body in [("", GOAL), ("/milestones/M1", M), ("/tasks/T1", T),
                         ("/tasks/T1/dependencies", dict(requires=[]))]:
        assert api.put(p + suffix, json=body, headers=other).status_code == 404
    assert api.post(p + "/confirm", json=dict(revision=1), headers=other).status_code == 404


def test_auth_required(client):
    count = 0
    for path, methods in client.get("/openapi.json").json()["paths"].items():
        if path.startswith(BASE):
            for method, operation in methods.items():
                assert operation["security"] == [{"HTTPBearer": []}]
                assert client.request(method, path).status_code == 401
                count += 1
    assert count == 21  # Goal operations plus five protected twin reads


def test_edited_cycle_and_status(api):
    p = activate(api)
    assert api.put(p + "/tasks/T1", json=dict(T, requires=["T2"])).status_code == 422
    assert api.get(p).json()["tasks"][0]["requires"] == []
    for task in PLAN["tasks"]:
        r = api.put(p + "/tasks/" + task["key"], json=dict(task, status="completed"))
    assert r.json()["status"] == "completed"
    assert r.json()["milestones"][0]["progress_percent"] == 100
    assert r.json()["progress_percent"] == 100


def test_input_bounds(api):
    for field, n in [("title", 161), ("category", 81)]:
        assert api.post(BASE, json={**GOAL, field: "x" * n}).status_code == 422


def test_budget_is_not_shared_twice(api):
    lifestyle(api)
    a = activate(api)
    b = activate(api)
    for path in (a, b):
        api.put(path + "/tasks/T2", json=dict(PLAN["tasks"][1], status="completed"))
    results = [api.get(p + "/feasibility").json() for p in (a, b)]
    assert sum(r["allocated_minutes"] for r in results) == 60


def test_cross_owner_dependency(api, connection):
    p = activate(api)
    api.post(p + "/tasks", json=dict(T, key="foreign"))
    api.headers.update(identity(connection, 2))
    other = activate(api)
    assert api.put(other + "/tasks/T1/dependencies", json={"requires": ["foreign"]}).status_code == 422
    assert api.put(p + "/tasks/T1/dependencies", json={"requires": []}).status_code == 404


def test_commitments_and_preferred_windows(api, monkeypatch):
    lifestyle(api)
    api.put("/api/v1/routines/" + str(DAY.weekday()), json=dict(
        weekday=DAY.weekday(), wake_time="07:00", sleep_time="23:00",
        intervals=[dict(kind="productive", start="09:00", end="11:00")]))
    api.post("/api/v1/commitments", json=dict(title="Private event", category="Personal",
             start_time="09:00", end_time="10:00", on_date=DAY.isoformat()))
    calls = mock_provider(monkeypatch, json.dumps(PLAN))
    p = create(api)
    f = api.post(p + "/decompose").json()["feasibility"]
    assert f["available_minutes"] == 60 and f["deficit_minutes"] == 30
    payload = calls[0]["messages"][1]["content"]
    assert "Private event" not in payload
    assert json.loads(payload)["capacity"]["weekday_preferences"][str(DAY.weekday())][0]["end"] == "11:00"


def test_correction_and_no_generated_authority(api, monkeypatch):
    p = create(api)
    hostile = dict(PLAN, status="active", user_id=2)
    calls = mock_provider(monkeypatch, json.dumps(hostile))
    assert api.post(p + "/decompose").status_code == 502
    assert len(calls) == 2
    assert api.get(p).json()["status"] == "draft"
    assert api.get(p + "/draft").status_code == 404


def test_active_workload_excludes_finished_and_nonoverlapping(api):
    lifestyle(api)
    a = activate(api)
    b = create(api)
    api.put(a + "/tasks/T1", json=dict(T, status="completed"))
    f = api.post(b + "/decompose").json()["feasibility"]
    assert f["other_active_minutes"] == 60 and f["free_minutes"] == 60
    next_day = (DAY + timedelta(days=1)).isoformat()
    api.put(a, json=dict(GOAL, start_date=next_day, deadline=next_day))
    assert api.get(b + "/feasibility").json()["other_active_minutes"] == 0
