from uuid import uuid4

import pytest

from tests.test_scheduler import api, goal, clock, WHEN, MIN, propose, confirm, identity, BASE

PATH = "/api/v1/activity"


def entry(gid, outcome="partial", actual=20, **kw):
    return dict(id=str(uuid4()), goal_id=gid, task_key="T1", outcome=outcome, actual=actual) | kw


def test_replay(api, monkeypatch):
    gid = goal(api)
    confirm(api, propose(api))
    assert api.get(PATH).json()["elapsed"] == 0
    clock(monkeypatch, WHEN + 1000 * MIN)
    report = api.get(PATH).json()
    assert report["debt"] == 130
    print("Confirmed goal and schedule: 130 planned minutes, 130 outstanding.")
    blocks = report["tasks"][0]["blocks"]
    delay = entry(gid, "postponed", 0, item_id=blocks[1]["id"], reason="distraction")
    assert api.post(PATH, json=delay).status_code == 201
    assert api.post(PATH, json=entry(gid, "postponed", 0, reason="rest")).status_code == 201
    task = api.get(PATH).json()["tasks"][0]
    assert task["postponed"] == 2 and task["signals"] == 1
    print("Two postponements: distraction raised one possible signal, rest raised none.")
    item = blocks[0]["id"]
    assert api.post(PATH, json=entry(gid, item_id=item)).status_code == 201
    assert api.post(PATH, json=entry(gid, item_id=item)).status_code == 409
    report = api.get(PATH).json()
    assert report["debt"] == 110 and report["logged"] == 2
    assert report["trend"][0]["variance"] == -110
    assert report["history"][0]["planned"] == 50
    assert api.post(PATH, json=entry(gid, task_key="T2")).status_code == 409
    print("20 actual minutes, 110 outstanding. Prerequisite enforced.")
    clock(monkeypatch, WHEN + 1500 * MIN)
    assert api.post(PATH, json=entry(gid, "completed", 5)).status_code == 201
    assert api.get(PATH).json()["trend"][0]["change"] == -60
    assert api.post(PATH, json=entry(gid, "completed", 30, task_key="T2")).status_code == 201
    assert api.get(PATH).json()["debt"] == 0
    assert api.get(BASE + "/" + gid).json()["status"] == "completed"
    print("Recovery: both tasks completed, goal complete, 0 minutes outstanding.")


@pytest.mark.parametrize("reason", ["rest", "illness", "external commitment", "overload",
                                     "unrealistic plan", "unspecified", "distraction"])
def test_context(api, reason):
    gid = goal(api)
    for _ in range(2):
        data = entry(gid, "postponed", 0, reason=reason)
        assert api.post(PATH, json=data).status_code == 201
    report = api.get(PATH).json()
    assert report["debt"] == 80
    assert report["tasks"][0]["postponed"] == 2
    assert report["tasks"][0]["signals"] == (2 if reason == "distraction" else 0)


def test_isolation(api, connection):
    gid = goal(api)
    data = entry(gid)
    assert api.post(PATH, json=entry(gid, actual=-1)).status_code == 422
    assert api.post(PATH, json=data).status_code == 201
    assert api.post(PATH, json=data).status_code == 409
    api.headers.update(identity(connection, 2))
    assert api.post(PATH, json=entry(gid)).status_code == 404
    assert not api.get(PATH).json()["history"]
    api.headers.clear()
    assert api.get(PATH).status_code == 401
