from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.engines.goal_graph.validation import validate_graph

def clean(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Invalid text")
    return value


Text = Annotated[str, Field(min_length=1, max_length=1200), AfterValidator(clean)]
Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,48}$")]
Priority = Annotated[int, Field(ge=1, le=5, strict=True)]
State = Literal["pending", "in_progress", "completed"]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, from_attributes=True)


class GoalInput(Payload):
    title: Annotated[str, Field(min_length=1, max_length=160), AfterValidator(clean)]
    description: Text
    category: Annotated[str, Field(min_length=1, max_length=80), AfterValidator(clean)]
    priority: Priority
    start_date: date
    deadline: date
    current_level: Text
    desired_outcome: Text
    success_criteria: Text

    @model_validator(mode="after")
    def dates(self):
        if not 0 <= (self.deadline - self.start_date).days < 366 or self.deadline.year == 9999:
            raise ValueError("Use an inclusive range of 1 to 366 days")
        return self


class MilestoneInput(Payload):
    key: Key
    title: Text
    description: Text
    sequence: int = Field(ge=1, le=10000, strict=True)
    completion_criteria: Text


class Dependencies(Payload):
    requires: list[Key] = Field(max_length=100)


class TaskInput(MilestoneInput, Dependencies):
    milestone_key: Key
    estimated_minutes: int = Field(ge=1, le=10080, strict=True)
    priority: Priority


class TaskView(TaskInput):
    status: State = "pending"


class Plan(Payload):
    interpretation: Text
    success_criteria: Text
    milestones: list[MilestoneInput] = Field(min_length=1, max_length=30)
    tasks: list[TaskInput] = Field(min_length=1, max_length=100)
    assumptions: list[Text] = Field(max_length=10)
    limitations: list[Text] = Field(max_length=10)

    @model_validator(mode="after")
    def validate_plan(self):
        keys = {m.key for m in self.milestones}
        if len(keys) != len(self.milestones) or keys != {t.milestone_key for t in self.tasks}:
            raise ValueError("Each unique milestone needs tasks and each task needs a milestone")
        edges = {t.key: t.requires for t in self.tasks}
        if len(edges) != len(self.tasks):
            raise ValueError("Duplicate task key")
        validate_graph(edges)
        return self


class Revision(Payload):
    revision: int = Field(ge=1, strict=True)


class EditDraft(Revision):
    plan: Plan


class Progress(Payload):
    estimated_minutes: int
    completed_minutes: int
    progress_percent: float


class MilestoneView(MilestoneInput, Progress):
    status: State


class GoalView(GoalInput, Progress, Revision):
    id: UUID
    status: Literal["draft", "active", "completed", "archived"]


class Details(GoalView):
    milestones: list[MilestoneView]
    tasks: list[TaskView]
    topological_order: list[str]


class Capacity(Payload):
    remaining_days: int
    available_minutes: int
    other_active_minutes: int
    reserved_minutes: int
    allocated_minutes: int
    free_minutes: int
    remaining_minutes: int
    deficit_minutes: int
    assessment: Literal["insufficient", "fits", "unknown"]
    explanation: str
    limitations: list[str]


class Draft(EditDraft):
    topological_order: list[str]
    feasibility: Capacity
