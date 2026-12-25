"""Read-only adapters from persisted goals to the deterministic graph engine."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.engines.goal_graph.analysis import Analysis, Work, analyze
from app.models import Goal, Milestone, Task, TaskDependency
from app.schemas.digital_twin import (
    Bottlenecks, CriticalPath, DigitalTwin, Graph, Group, Readiness, ReadinessReport, Snapshot,
)
from app.services import goals
from app.services.goal_capacity import assess

BOUND = "Dependency lower bound in minutes, not a single-user schedule or calendar forecast."


@dataclass
class Twin:
    goal: Goal
    tasks: list[Work]
    groups: list[Group]
    analysis: Analysis
    snapshot: Snapshot

    def graph(self) -> Graph:
        return Graph(**self.snapshot.model_dump(), nodes=self.analysis.nodes,
                     edges=self.analysis.edges, milestones=self.groups,
                     topological_order=[n.key for n in self.analysis.nodes])

    def critical_path(self) -> CriticalPath:
        a = self.analysis
        return CriticalPath(
            **self.snapshot.model_dump(), duration_minutes=a.duration, remaining_minutes=a.remaining,
            critical_tasks=a.critical, critical_path=a.path, path_count=a.path_count,
            critical_edges=[e for e in a.edges if e.critical], timings=a.timings, interpretation=BOUND,
        )

    def readiness(self) -> ReadinessReport:
        return ReadinessReport(
            **self.snapshot.model_dump(),
            tasks=[Readiness.model_validate(n, from_attributes=True) for n in self.analysis.nodes],
            executable_tasks=[n.key for n in self.analysis.nodes if n.executable],
        )

    def bottlenecks(self) -> Bottlenecks:
        nodes = self.analysis.nodes
        return Bottlenecks(
            **self.snapshot.model_dump(), ranked=self.analysis.ranked,
            critical_tasks=self.analysis.critical,
            high_priority_ready=[n.key for n in sorted(nodes, key=lambda n: (-n.priority, n.key))
                                 if n.readiness == "ready" and n.priority >= 4],
            unmet={n.key: n.unmet for n in nodes if n.unmet and n.remaining_minutes},
        )

    def summary(self, db: Session) -> DigitalTwin:
        a = self.analysis
        statuses = Counter(t.status for t in self.tasks)
        ready = Counter(n.readiness for n in a.nodes)
        try:
            capacity, _ = assess(db, self.goal, a.remaining)
        except SQLAlchemyError:
            raise HTTPException(503, "Capacity unavailable") from None
        return DigitalTwin(
            **self.snapshot.model_dump(), deadline=self.goal.deadline, status=self.goal.status,
            total_milestones=len(self.groups), total_tasks=len(self.tasks),
            completed_tasks=statuses["completed"], pending_tasks=statuses["pending"],
            in_progress_tasks=statuses["in_progress"], ready_tasks=ready["ready"],
            blocked_tasks=ready["blocked"], remaining_minutes=a.remaining,
            critical_path_minutes=a.duration, critical_tasks=a.critical,
            progress=goals.progress(self.tasks), feasibility=capacity, bottlenecks=self.bottlenecks(),
            assumptions=[BOUND, "In-progress work retains its full estimate.",
                         "Readiness considers prerequisites only. It does not measure delay."],
        )


def load(db: Session, user_id: int, gid: UUID) -> Twin:
    try:
        # All goal mutations already lock this row FOR UPDATE.
        goal = goals.owned(db, user_id, gid, share=True)
        goals.require(goal.status in ("active", "completed"),
                      "Analysis requires a confirmed, non-archived goal")
        milestones = goals.rows(db, Milestone, goal)
        tasks = [Work(t.key, t.milestone_key, t.title, t.estimated_minutes, t.priority, t.status, t.credited_minutes)
                 for t in goals.rows(db, Task, goal)]
        links = [(d.requires_key, d.task_key) for d in db.scalars(
            select(TaskDependency).filter_by(goal_id=gid))]
        analysis = analyze(tasks, links)
        members = defaultdict(list)
        for node in analysis.nodes:
            members[node.milestone_key].append(node.key)
        if set(members) - {m.key for m in milestones}:
            raise ValueError("Unknown milestone")
        groups = [Group(key=m.key, title=m.title, sequence=m.sequence, task_keys=members[m.key])
                  for m in milestones]
        snapshot = Snapshot(goal_id=gid, revision=goal.revision, calculated_at=datetime.now(timezone.utc))
        return Twin(goal, tasks, groups, analysis, snapshot)
    except ValueError:
        raise HTTPException(409, "Invalid persisted goal graph") from None
    except SQLAlchemyError:
        raise HTTPException(503, "Goal analysis unavailable") from None
