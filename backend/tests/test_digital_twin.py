from uuid import UUID, uuid4

import pytest

from app.engines.goal_graph.analysis import Work, analyze
from app.models import TaskDependency
from tests.test_goals import BASE, PLAN, T, activate, create, identity, lifestyle

ROUTES = ["digital-twin", "graph", "critical-path", "readiness", "bottlenecks"]


def task(key, minutes, status="pending", priority=3):
    return Work(key, "M1", key, minutes, priority, status)


def times(result):
    return {t.key: (t.earliest_start, t.earliest_finish, t.latest_start,
                    t.latest_finish, t.total_float) for t in result.timings}


def test_hand_calculated_diamond():
    # A10 -> B30 or C15 -> D20. Serial effort 75, longest chain 60.
    tasks = [task("A", 10), task("B", 30), task("C", 15), task("D", 20)]
    links = [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")]
    a = analyze(tasks, links)
    assert times(a) == {"A": (0, 10, 0, 10, 0), "B": (10, 40, 10, 40, 0),
                        "C": (10, 25, 25, 40, 15), "D": (40, 60, 40, 60, 0)}
    assert (a.duration, a.remaining, a.path_count) == (60, 75, 1)
    assert a.path == a.critical == ["A", "B", "D"]
    assert [n.level for n in a.nodes] == [0, 1, 1, 2]
    assert a.nodes[0].descendants == ["B", "C", "D"]
    assert a.nodes[-1].ancestors == ["A", "B", "C"]
    assert a.nodes[-1].unmet == ["B", "C"]
    assert a.nodes[0].successors == ["B", "C"]
    assert a.ranked[0].key == "A" and a.ranked[0].affected_count == 3
    assert a.ranked[0].downstream_minutes == 65
    assert analyze(tasks[::-1], links[::-1]) == a


def test_ties_and_non_tight_edge():
    a = analyze([task(k, 10) for k in "ABCD"],
                [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D"), ("A", "D")])
    assert a.path == ["A", "B", "D"] and a.path_count == 2
    assert a.critical == list("ABCD")
    assert [(e.source, e.target) for e in a.edges if not e.critical] == [("A", "D")]


def test_disconnected_multiple_starts_and_ends():
    a = analyze([task("A", 30), task("B", 10), task("C", 40), task("D", 20)],
                [("A", "B")])
    assert (a.duration, a.remaining, a.path_count) == (40, 100, 2)
    assert times(a)["D"] == (0, 20, 20, 40, 20)
    assert a.critical == ["A", "B", "C"]
    assert [n.key for n in a.nodes if n.executable] == ["A", "C", "D"]


def test_multi_source_join():
    a = analyze([task("A", 5), task("B", 10), task("C", 8), task("D", 2)],
                [("A", "C"), ("B", "C"), ("B", "D")])
    assert times(a)["A"] == (0, 5, 5, 10, 5)
    assert times(a)["D"] == (10, 12, 16, 18, 6)
    assert a.path == ["B", "C"]


def test_empty():
    a = analyze([], [])
    assert a.duration == a.remaining == a.path_count == 0
    assert not (a.nodes or a.edges or a.ranked or a.path or a.timings)


def test_single_in_progress():
    a = analyze([task("A", 45, "in_progress")], [])
    assert a.duration == a.remaining == 45
    assert a.path == ["A"] and a.nodes[0].executable
    assert a.nodes[0].readiness == "in_progress"


def test_blocked_in_progress_is_not_executable():
    a = analyze([task("A", 5), task("B", 10, "in_progress")], [("A", "B")])
    b = a.nodes[1]
    assert b.status == "in_progress" and b.readiness == "blocked"
    assert not b.executable and b.unmet == ["A"]
    assert a.duration == 15


def test_completion_breaks_blocking_chain():
    a = analyze([task("A", 10), task("B", 20, "completed"), task("C", 15)],
                [("A", "B"), ("B", "C")])
    assert a.nodes[1].remaining_minutes == 0
    assert a.nodes[2].readiness == "ready" and a.nodes[2].ancestors == ["A", "B"]
    assert a.duration == 15 and a.remaining == 25
    assert a.ranked[0].affected_count == 0


def test_noncritical_fanout():
    a = analyze([task("A", 1), task("B", 2), task("C", 3), task("Z", 99)],
                [("A", "B"), ("A", "C")])
    assert [(b.key, b.critical) for b in a.ranked] == [("A", False), ("Z", True)]


@pytest.mark.parametrize("links", [
    [("A", "A")], [("X", "A")], [("A", "X")],
    [("A", "B"), ("B", "A")], [("A", "B"), ("A", "B")],
])
def test_invalid_links(links):
    with pytest.raises(ValueError):
        analyze([task("A", 2), task("B", 3)], links)


def test_duplicate_node():
    with pytest.raises(ValueError):
        analyze([task("A", 2), task("A", 5)], [])


@pytest.fixture
def api(client, connection):
    client.headers.update(identity(connection, 1))
    return client


def test_graph_updates_and_capacity(api):
    lifestyle(api)
    path = activate(api)
    summary = api.get(path + "/digital-twin").json()
    assert summary["feasibility"] == api.get(path + "/feasibility").json()
    assert summary["progress"] == api.get(path + "/progress").json()
    assert summary["pending_tasks"] == 2 and summary["blocked_tasks"] == 1
    assert summary["total_milestones"] == summary["ready_tasks"] == 1
    assert summary["remaining_minutes"] == summary["critical_path_minutes"] == 90
    graph = api.get(path + "/graph").json()
    assert graph["edges"] == [dict(source="T1", target="T2", critical=True)]
    assert graph["milestones"][0]["task_keys"] == ["T1", "T2"]
    assert api.get(path + "/readiness").json()["executable_tasks"] == ["T1"]
    assert api.get(path + "/bottlenecks").json()["unmet"] == {"T2": ["T1"]}
    assert api.put(path + "/tasks/T1", json=dict(T, status="completed")).status_code == 200
    updated = api.get(path + "/digital-twin").json()
    assert updated["revision"] > summary["revision"]
    assert updated["progress"]["progress_percent"] == 33.33
    assert updated["remaining_minutes"] == updated["critical_path_minutes"] == 60
    assert api.get(path + "/readiness").json()["executable_tasks"] == ["T2"]
    task2 = dict(PLAN["tasks"][1], status="completed")
    assert api.put(path + "/tasks/T2", json=task2).status_code == 200
    final = api.get(path + "/digital-twin").json()
    assert final["status"] == "completed" and final["completed_tasks"] == 2
    assert final["remaining_minutes"] == final["critical_path_minutes"] == 0
    assert final["progress"]["progress_percent"] == 100
    assert not final["critical_tasks"] and not final["bottlenecks"]["ranked"]
    assert api.get(path + "/critical-path").json()["path_count"] == 0


def test_dependency_change_and_priority(api):
    path = activate(api)
    assert api.put(path + "/tasks/T2/dependencies", json={"requires": []}).status_code == 200
    result = api.get(path + "/critical-path").json()
    assert result["duration_minutes"] == 60 and result["remaining_minutes"] == 90
    assert result["critical_path"] == ["T2"]
    api.put(path + "/tasks/T1", json=dict(T, priority=5))
    assert api.get(path + "/bottlenecks").json()["high_priority_ready"] == ["T1"]
    assert api.get(path + "/graph").json()["edges"] == []


@pytest.mark.parametrize("route", ROUTES)
def test_access_controls(api, connection, route):
    path = create(api)
    assert api.get(path + "/" + route).status_code == 409
    path = activate(api)
    url = path + "/" + route
    assert api.get(url, headers={"Authorization": ""}).status_code == 401
    outsider = api.get(url, headers=identity(connection, 2))
    missing = api.get(f"{BASE}/{uuid4()}/{route}")
    assert missing.status_code == outsider.status_code == 404
    assert outsider.json() == missing.json()
    assert api.post(path + "/archive").status_code == 200
    assert api.get(url).status_code == 409


def test_goal_local_keys(api):
    a, b = activate(api), activate(api)
    api.put(a + "/tasks/T1", json=dict(T, title="Private", status="completed"))
    assert "Private" not in api.get(b + "/graph").text
    assert api.get(b + "/critical-path").json()["duration_minutes"] == 90


def test_invalid_persisted_cycle(api, connection):
    path = activate(api)
    connection.execute(TaskDependency.__table__.insert().values(
        goal_id=UUID(path.split("/")[-1]), task_key="T1", requires_key="T2"))
    for endpoint in ROUTES:
        response = api.get(f"{path}/{endpoint}")
        assert response.status_code == 409
        assert response.json() == {"detail": "Invalid persisted goal graph"}


def test_all_four_node_dags_against_enumerated_paths():
    from itertools import combinations, product

    # Every four-node DAG admits a relabeling in A,B,C,D topological order.
    possible = list(combinations("ABCD", 2))
    for mask in range(1 << len(possible)):
        links = [e for i, e in enumerate(possible) if mask & (1 << i)]
        # Independent reference: enumerate all nonempty increasing subsequences.
        paths = [p for size in range(1, 5) for p in combinations("ABCD", size)
                 if all(edge in links for edge in zip(p, p[1:]))]
        for weights in product((1, 2), repeat=4):
            cost = dict(zip("ABCD", weights))
            lengths = {p: sum(cost[k] for k in p) for p in paths}
            longest = max(lengths.values())
            winners = {p for p, length in lengths.items() if length == longest}
            result = analyze([task(k, v) for k, v in cost.items()], links)
            assert result.duration == longest and result.path_count == len(winners)
            assert tuple(result.path) == min(winners)
            assert set(result.critical) == set().union(*winners)
            assert {(e.source, e.target) for e in result.edges if e.critical} == {
                pair for p in winners for pair in zip(p, p[1:])}
            for entry in result.timings:
                through = max(length for p, length in lengths.items() if entry.key in p)
                assert entry.total_float == longest - through


def test_database_failure_is_sanitized(api, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    from app.services import goals

    path = activate(api)

    def fail(*args, **kwargs):
        raise SQLAlchemyError("private database detail")

    monkeypatch.setattr(goals, "rows", fail)
    response = api.get(path + "/graph")
    assert response.status_code == 503
    assert response.json() == {"detail": "Goal analysis unavailable"}
