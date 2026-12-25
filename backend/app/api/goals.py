from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.models import Goal, Milestone, Task
from app.schemas.goal import (
    Capacity, Dependencies, Details, Draft, EditDraft, GoalInput, GoalView,
    Key, MilestoneInput, Progress, Revision, TaskView,
)
from app.services import goals as service
from app.services.goal_capacity import assess

router = APIRouter(prefix="/api/v1/goals", tags=["Goals"])


@router.post("", status_code=201)
def create(data: GoalInput, user: CurrentUser, db: Database) -> GoalView:
    goal = Goal(user_id=user.id, **data.model_dump())
    db.add(goal)
    db.commit()
    return service.summary(db, goal)


@router.get("")
def list_goals(user: CurrentUser, db: Database) -> list[GoalView]:
    goals = db.scalars(select(Goal).filter_by(user_id=user.id).order_by(Goal.created_at))
    return [service.summary(db, goal) for goal in goals]


@router.get("/{gid}")
def retrieve(gid: UUID, user: CurrentUser, db: Database) -> Details:
    return service.details(db, service.owned(db, user.id, gid))


@router.put("/{gid}")
def update(gid: UUID, data: GoalInput, user: CurrentUser, db: Database) -> GoalView:
    goal = service.owned(db, user.id, gid, write=True)
    for field, value in data.model_dump().items():
        setattr(goal, field, value)
    service.commit(db, goal)
    return service.summary(db, goal)


@router.post("/{gid}/archive")
def archive(gid: UUID, user: CurrentUser, db: Database) -> GoalView:
    goal = service.owned(db, user.id, gid, write=True)
    goal.status = "archived"
    service.commit(db, goal)
    return service.summary(db, goal)


@router.post("/{gid}/decompose")
def generate_draft(gid: UUID, user: CurrentUser, db: Database) -> Draft:
    return service.decompose(db, user.id, gid)


@router.get("/{gid}/draft")
def get_draft(gid: UUID, user: CurrentUser, db: Database) -> Draft:
    return service.draft_view(db, service.owned(db, user.id, gid))


@router.put("/{gid}/draft")
def edit_draft(gid: UUID, data: EditDraft, user: CurrentUser, db: Database) -> Draft:
    goal = service.owned(db, user.id, gid, write=True)
    return service.save_draft(db, goal, data.revision, data.plan)


@router.post("/{gid}/confirm")
def confirm(gid: UUID, data: Revision, user: CurrentUser, db: Database) -> Details:
    goal = service.owned(db, user.id, gid, write=True)
    return service.confirm(db, goal, data.revision)


@router.get("/{gid}/progress")
def progress(gid: UUID, user: CurrentUser, db: Database) -> Progress:
    view = service.summary(db, service.owned(db, user.id, gid))
    return Progress.model_validate(view)


@router.get("/{gid}/feasibility")
def feasibility(gid: UUID, user: CurrentUser, db: Database) -> Capacity:
    goal = service.owned(db, user.id, gid)
    view = service.summary(db, goal)
    return assess(db, goal, view.estimated_minutes - view.completed_minutes)[0]


@router.post("/{gid}/milestones", status_code=201)
def add_milestone(gid: UUID, data: MilestoneInput, user: CurrentUser, db: Database) -> Details:
    return service.put_item(db, service.active(db, user.id, gid), Milestone, data)


@router.put("/{gid}/milestones/{key}")
def edit_milestone(gid: UUID, key: Key, data: MilestoneInput, user: CurrentUser, db: Database) -> Details:
    return service.put_item(db, service.active(db, user.id, gid), Milestone, data, key)


@router.post("/{gid}/tasks", status_code=201)
def add_task(gid: UUID, data: TaskView, user: CurrentUser, db: Database) -> Details:
    return service.put_item(db, service.active(db, user.id, gid), Task, data)


@router.put("/{gid}/tasks/{key}")
def edit_task(gid: UUID, key: Key, data: TaskView, user: CurrentUser, db: Database) -> Details:
    return service.put_item(db, service.active(db, user.id, gid), Task, data, key)


@router.put("/{gid}/tasks/{key}/dependencies")
def dependencies(gid: UUID, key: Key, data: Dependencies, user: CurrentUser, db: Database) -> Details:
    goal = service.active(db, user.id, gid)
    service.replace_edges(db, goal, key, data.requires)
    service.commit(db, goal)
    return service.details(db, goal)
