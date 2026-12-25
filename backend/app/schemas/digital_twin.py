from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.schemas.goal import Capacity, Key, Progress, State


class Readiness(BaseModel):
    key: Key
    status: State
    readiness: Literal["completed", "blocked", "ready", "in_progress"]
    executable: bool
    prerequisites: list[Key]
    successors: list[Key]
    unmet: list[Key]


class Node(Readiness):
    title: str
    milestone_key: Key
    priority: int
    estimated_minutes: int
    remaining_minutes: int
    level: int
    ancestors: list[Key]
    descendants: list[Key]
    critical: bool


class Edge(BaseModel):
    source: Key
    target: Key
    critical: bool


class Group(BaseModel):
    key: Key
    title: str
    sequence: int
    task_keys: list[Key]


class Snapshot(BaseModel):
    goal_id: UUID
    revision: int
    calculated_at: datetime


class Graph(Snapshot):
    nodes: list[Node]
    edges: list[Edge]
    milestones: list[Group]
    topological_order: list[Key]


class TaskTiming(BaseModel):
    key: Key
    earliest_start: int
    earliest_finish: int
    latest_start: int
    latest_finish: int
    total_float: int
    critical: bool


class CriticalPath(Snapshot):
    duration_minutes: int
    remaining_minutes: int
    critical_tasks: list[Key]
    critical_path: list[Key]
    path_count: int
    critical_edges: list[Edge]
    timings: list[TaskTiming]
    interpretation: str


class ReadinessReport(Snapshot):
    tasks: list[Readiness]
    executable_tasks: list[Key]


class Bottleneck(BaseModel):
    key: Key
    affected_count: int
    downstream_minutes: int
    critical: bool
    unmet: list[Key]


class Bottlenecks(Snapshot):
    ranked: list[Bottleneck]
    critical_tasks: list[Key]
    high_priority_ready: list[Key]
    unmet: dict[str, list[Key]]


class DigitalTwin(Snapshot):
    deadline: date
    status: str
    total_milestones: int
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    in_progress_tasks: int
    ready_tasks: int
    blocked_tasks: int
    remaining_minutes: int
    critical_path_minutes: int
    critical_tasks: list[Key]
    progress: Progress
    feasibility: Capacity
    bottlenecks: Bottlenecks
    assumptions: list[str]
