from datetime import date

import pytest

from app.core.security import create_access_token
from app.models import User
from app.schemas.lifestyle import Preferences, Routine
from app.services.availability import calculate_availability

ROOT = "/api/v1"
PROFILE = dict(occupation="Student", timezone="Asia/Kolkata", preferred_language="Tamil")
DAY = dict(weekday=0, wake_time="07:00", sleep_time="23:00")
EVENT = dict(title="Class", category="education", weekday=0, start_time="10:00", end_time="12:00")
MONDAY = "/availability?date=2026-12-21"


def identity(connection, uid):
    connection.execute(User.__table__.insert().values(
        id=uid, email=f"person{uid}@example.com", full_name=f"Person {uid}",
        hashed_password="unused", is_active=True,
    ))
    return {"Authorization": "Bearer " + create_access_token(uid)}


@pytest.fixture
def api(client, connection):
    client.headers.update(identity(connection, 1))
    client.base_url = str(client.base_url).rstrip("/") + ROOT + "/"
    return client


def test_profile(api):
    assert api.get("/profile").status_code == 404
    response = api.put("/profile", json=PROFILE)
    assert response.status_code == 200
    assert response.json() == dict(**PROFILE, full_name="Person 1", email="person1@example.com",
                                   description=None, onboarding_completed=False)
    assert api.put("/profile", json=dict(PROFILE, description="Hello")).status_code == 200
    assert api.get("/profile").json()["description"] == "Hello"


@pytest.mark.parametrize("extra", [dict(timezone="Wrong/Zone"), dict(timezone="../UTC"),
                                   dict(user_id=2), dict(onboarding_completed=True)])
def test_profile_validation(api, extra):
    assert api.put("/profile", json={**PROFILE, **extra}).status_code == 422


def test_preferences(api):
    assert api.get("/preferences").json()["autonomy"] == "manual"
    assert api.put("/preferences", json={"require_approval": False}).status_code == 422
    assert api.put("/preferences", json={"break_minutes": 0}).status_code == 422
    payload = dict(distractions=["Phone"], focus_minutes=45, notifications={"risk": True},
                   motivation_style="gentle", autonomy="internal", require_approval=False)
    assert api.put("/preferences", json=payload).status_code == 200
    prefs = Preferences.model_validate(api.get("/preferences").json())
    assert prefs.model_dump(include=set(payload)) == payload
    assert prefs.needs_approval(external=True, sensitive=False)
    assert prefs.needs_approval(external=False, sensitive=True)
    assert not prefs.needs_approval(external=False, sensitive=False)


def test_onboarding_and_routine_crud(api):
    assert api.get("/onboarding/progress").json()["missing"] == ["profile", "preferences", "routine"]
    assert api.post("/onboarding/complete").status_code == 422
    api.put("/profile", json=PROFILE)
    api.put("/preferences", json={})
    assert api.post("/onboarding/complete").status_code == 422
    assert api.post("/routines", json=DAY).status_code == 201
    assert api.post("/routines", json=DAY).status_code == 409
    assert api.put("/routines/0", json=dict(DAY, wake_time="06:00")).status_code == 200
    assert api.get("/routines/0").json()["wake_time"] == "06:00:00"
    assert len(api.get("/routines").json()) == 1
    assert api.post("/onboarding/complete").json() == {"completed": True, "missing": []}
    assert api.get("/profile").json()["onboarding_completed"]
    assert api.delete("/routines/0").status_code == 204
    assert api.get("/routines/0").status_code == 404
    assert not api.get("/profile").json()["onboarding_completed"]


def test_commitment_crud(api):
    response = api.post("/commitments", json=EVENT)
    assert response.status_code == 201
    path = "/commitments/" + str(response.json()["id"])
    assert api.get(path).json() == response.json()
    assert api.put(path, json=dict(EVENT, title="Lab")).status_code == 200
    assert api.get("/commitments").json()[0]["title"] == "Lab"
    assert api.delete(path).status_code == 204
    assert api.get(path).status_code == 404


@pytest.mark.parametrize("extra", [dict(weekday=7), dict(weekday=None),
                                   dict(on_date="2026-12-21"), dict(start_time="12:00")])
def test_bad_commitment(api, extra):
    assert api.post("/commitments", json={**EVENT, **extra}).status_code == 422


@pytest.mark.parametrize("extra", [
    dict(sleep_time="07:00"), dict(wake_time="24:30"), dict(wake_time="07:30:45"),
    dict(intervals=[dict(kind="rest", start="06:00", end="08:00")]),
    dict(intervals=[dict(kind="rest", start="08:00", end="09:30"),
                    dict(kind="work", start="09:00", end="11:00")]),
])
def test_bad_routine(api, extra):
    assert api.post("/routines", json={**DAY, **extra}).status_code == 422


def test_capacity(api):
    api.put("/profile", json=PROFILE)
    assert api.get(MONDAY).json()["total_minutes"] == 0
    api.put("/preferences", json={"preferred_hours": [dict(start="09:00", end="17:00")]})
    activities = [dict(kind="breakfast", start="07:30", end="08:00"),
                  dict(kind="lunch", start="12:00", end="13:00")]
    assert api.post("/routines", json=dict(DAY, intervals=activities)).status_code == 201
    assert api.post("/commitments", json=EVENT).status_code == 201
    once = dict(EVENT, weekday=None, on_date="2026-12-21", start_time="11:00", end_time="14:00")
    assert api.post("/commitments", json=once).status_code == 201
    result = api.get(MONDAY).json()
    assert result["total_minutes"] == 240
    assert result["windows"] == [
        dict(start="2026-12-21T09:00:00+05:30", end="2026-12-21T10:00:00+05:30"),
        dict(start="2026-12-21T14:00:00+05:30", end="2026-12-21T17:00:00+05:30"),
    ]
    assert api.get("/availability?date=2026-12-28").json()["total_minutes"] == 300


def test_overnight(api):
    api.put("/profile", json=PROFILE)
    night = dict(weekday=6, wake_time="18:00", sleep_time="03:00",
                 intervals=[dict(kind="productive", start="23:00", end="02:00")])
    assert api.post("/routines", json=night).status_code == 201
    assert api.post("/routines", json=dict(DAY, wake_time="02:00")).status_code == 422
    event = dict(EVENT, weekday=6, start_time="23:30", end_time="00:30")
    assert api.post("/commitments", json=event).status_code == 201
    assert api.get(MONDAY).json()["total_minutes"] == 90
    assert api.get("/availability?date=2026-12-20").json()["total_minutes"] == 30


@pytest.mark.parametrize("day,minutes", [(date(2026, 3, 8), 180), (date(2026, 11, 1), 300)])
def test_daylight_saving(day, minutes):
    routine = Routine(weekday=6, wake_time="00:00", sleep_time="04:00")
    result = calculate_availability(day, "America/New_York", [routine], [], Preferences())
    assert result.total_minutes == minutes


def test_isolation(api, connection):
    api.put("/profile", json=PROFILE)
    api.put("/preferences", json={"focus_minutes": 55})
    api.post("/routines", json=DAY)
    api.post("/commitments", json=EVENT)
    other = identity(connection, 2)
    assert api.get("/profile?user_id=1", headers=other).status_code == 404
    assert api.get("/preferences", headers=other).json()["focus_minutes"] == 25
    assert api.get(MONDAY, headers=other).status_code == 404
    for path, data in [("/routines/0", DAY), ("/commitments/1", EVENT)]:
        assert api.get(path, headers=other).status_code == 404
        assert api.put(path, headers=other, json=data).status_code == 404
        assert api.delete(path, headers=other).status_code == 404
        assert api.get(path).status_code == 200
    assert api.get("/commitments", headers=other).json() == []
    assert api.get("/routines", headers=other).json() == []
    assert api.post("/onboarding/complete", headers=other).status_code == 422


def test_protected_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    count = 0
    for path, operations in paths.items():
        if not path.startswith(ROOT) or "/auth/" in path or path.startswith((ROOT + "/goals", ROOT + "/schedules")):
            continue
        for method, operation in operations.items():
            assert operation["security"] == [{"HTTPBearer": []}]
            url = path.replace("{weekday}", "0").replace("{item_id}", "1")
            assert client.request(method, url).status_code == 401
            count += 1
    assert count == 19  # Includes both protected activity operations
