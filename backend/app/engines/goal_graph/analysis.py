"""Pure graph calculations. Inputs are scoped to one goal by the caller."""
from dataclasses import dataclass

import networkx as nx

from app.engines.goal_graph.validation import validated_dag
from app.schemas.digital_twin import Bottleneck, Edge, Node, TaskTiming
from app.schemas.goal import State


@dataclass(frozen=True)
class Work:
    key: str
    milestone_key: str
    title: str
    estimated_minutes: int
    priority: int
    status: State
    credited_minutes: int = 0

    @property
    def remaining(self) -> int:
        return 0 if self.status == "completed" else self.estimated_minutes - self.credited_minutes


@dataclass
class Analysis:
    nodes: list[Node]
    edges: list[Edge]
    timings: list[TaskTiming]
    duration: int
    path: list[str]
    path_count: int
    ranked: list[Bottleneck]

    @property
    def remaining(self) -> int:
        return sum(n.remaining_minutes for n in self.nodes)

    @property
    def critical(self) -> list[str]:
        return [n.key for n in self.nodes if n.critical]


def _cpm(graph: nx.DiGraph, order: list[str], work: dict[str, Work]):
    """Forward and backward passes over unfinished nodes with a shared finish."""
    es, ef, ls, lf = {}, {}, {}, {}
    for k in order:
        es[k] = max((ef[p] for p in graph.predecessors(k)), default=0)
        ef[k] = es[k] + work[k].remaining
    duration = max(ef.values(), default=0)
    for k in reversed(order):
        lf[k] = min((ls[s] for s in graph.successors(k)), default=duration)
        ls[k] = lf[k] - work[k].remaining

    critical = {k for k in order if ls[k] == es[k]}
    tight = {(a, b) for a, b in graph.edges
             if a in critical and b in critical and ef[a] == es[b]}
    # Count longest suffixes without enumerating exponentially many tied paths.
    counts, next_key = {}, {}
    for k in reversed(order):
        if k in critical:
            children = [s for s in graph.successors(k) if (k, s) in tight]
            counts[k] = sum(counts[s] for s in children) if children else 1
            if children:
                next_key[k] = min(children)
    starts = [k for k in critical if graph.in_degree(k) == 0]
    path = []
    current = min(starts, default=None)
    while current is not None:
        path.append(current)
        current = next_key.get(current)
    times = {k: TaskTiming(key=k, earliest_start=es[k], earliest_finish=ef[k],
                           latest_start=ls[k], latest_finish=lf[k],
                           total_float=ls[k] - es[k], critical=k in critical)
             for k in order}
    return times, tight, duration, path, sum(counts[k] for k in starts)


def analyze(tasks: list[Work], links: list[tuple[str, str]]) -> Analysis:
    """Links point from prerequisite to dependent. Never invent absent nodes."""
    work = {t.key: t for t in tasks}
    if len(work) != len(tasks):
        raise ValueError("Duplicate key")
    parents = {k: [] for k in work}
    for parent, child in links:
        if child not in parents:
            raise ValueError("Unknown dependent")
        parents[child].append(parent)
    graph = validated_dag(parents)
    order = list(nx.lexicographical_topological_sort(graph))
    unfinished = [k for k in order if work[k].remaining]
    # A historical completion satisfies that prerequisite even if its own
    # predecessors were later edited. Preserve the full graph for inspection.
    remaining = graph.subgraph(unfinished).copy()
    times, tight, duration, path, count = _cpm(remaining, unfinished, work)
    levels = {}
    nodes, ranked = [], []
    for k in order:
        t = work[k]
        prerequisites = sorted(parents[k])
        levels[k] = max((levels[p] + 1 for p in prerequisites), default=0)
        unmet = [p for p in prerequisites if work[p].remaining]
        ready = ("completed" if not t.remaining else "blocked" if unmet else
                 "in_progress" if t.status == "in_progress" else "ready")
        critical = k in times and times[k].critical
        nodes.append(Node(
            key=k, milestone_key=t.milestone_key, title=t.title, priority=t.priority,
            estimated_minutes=t.estimated_minutes, remaining_minutes=t.remaining,
            status=t.status, readiness=ready, executable=ready in ("ready", "in_progress"),
            prerequisites=prerequisites, unmet=unmet, successors=sorted(graph.successors(k)),
            ancestors=sorted(nx.ancestors(graph, k)), descendants=sorted(nx.descendants(graph, k)),
            level=levels[k], critical=critical,
        ))
        if t.remaining:
            affected = nx.descendants(remaining, k)
            if len(affected) >= 2 or critical:
                ranked.append(Bottleneck(
                    key=k, affected_count=len(affected), critical=critical, unmet=unmet,
                    downstream_minutes=sum(work[d].remaining for d in affected),
                ))
    ranked.sort(key=lambda b: (-b.affected_count, -b.downstream_minutes, not b.critical, b.key))
    edges = [Edge(source=a, target=b, critical=(a, b) in tight)
             for a, b in sorted(graph.edges)]
    return Analysis(nodes, edges, list(times.values()), duration, path, count, ranked)
