from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.engines.goal_graph.validation import validate_graph
from app.models import Goal, Milestone, Task, TaskDependency
from app.schemas.goal import (
    Details, Draft, GoalView, MilestoneView, Plan, Progress, TaskView,
)
from app.services import decomposition
from app.services.goal_capacity import assess


def require(condition, message="Invalid goal state", status=409):
    if not condition:
        raise HTTPException(status, message)


def owned(db, uid, gid, *, write=False, share=False):
    query = select(Goal).filter_by(id=gid, user_id=uid)
    if share:
        query = query.with_for_update(read=True)
    elif write:
        query = query.with_for_update().execution_options(populate_existing=True)
    goal = db.scalar(query)
    require(goal is not None, "Goal not found", 404)
    if write:
        require(goal.status != "archived", "Archived goal is read-only")
    return goal


def commit(db, goal):
    goal.revision += 1
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Plan constraint conflict") from None


def progress(tasks):
    effort = sum(t.estimated_minutes for t in tasks)
    done = sum(t.estimated_minutes if getattr(t, "status", None) == "completed"
               else getattr(t, "credited_minutes", 0) for t in tasks)
    return Progress(estimated_minutes=effort, completed_minutes=done,
                    progress_percent=round(100 * done / effort, 2) if effort else 0)


def rows(db, model, goal):
    return db.scalars(select(model).filter_by(goal_id=goal.id)
                      .order_by(model.sequence, model.key)).all()


def summary(db, goal):
    tasks = Plan.model_validate(goal.draft).tasks if goal.draft else rows(db, Task, goal)
    fields = {k: getattr(goal, k) for k in GoalView.model_fields if hasattr(goal, k)}
    return GoalView(**fields, **progress(tasks).model_dump())


def graph(db, goal):
    edges = {t.key: [] for t in rows(db, Task, goal)}
    for dep in db.scalars(select(TaskDependency).filter_by(goal_id=goal.id)):
        edges[dep.task_key].append(dep.requires_key)
    return edges


def details(db, goal):
    edges = graph(db, goal)
    tasks = [TaskView(**{k: getattr(t, k) for k in TaskView.model_fields if k != "requires"},
                      requires=sorted(edges[t.key])) for t in rows(db, Task, goal)]
    milestones = []
    for m in rows(db, Milestone, goal):
        children = [t for t in tasks if t.milestone_key == m.key]
        stats = progress(children)
        state = ("completed" if children and stats.completed_minutes == stats.estimated_minutes else
                 "in_progress" if any(t.status != "pending" for t in children) else "pending")
        milestones.append(MilestoneView(**{k: getattr(m, k) for k in MilestoneView.model_fields
                                           if hasattr(m, k)}, **stats.model_dump(), status=state))
    return Details(**summary(db, goal).model_dump(), tasks=tasks, milestones=milestones,
                   topological_order=validate_graph(edges))


def draft_view(db, goal):
    require(goal.status == "draft" and goal.draft, "Draft not found", 404)
    plan = Plan.model_validate(goal.draft)
    estimate, _ = assess(db, goal, progress(plan.tasks).estimated_minutes)
    return Draft(plan=plan, revision=goal.revision, feasibility=estimate,
                 topological_order=validate_graph({t.key: t.requires for t in plan.tasks}))


def save_draft(db, goal, revision, plan):
    require(goal.status == "draft" and goal.revision == revision, "Stale or inactive draft")
    goal.draft = plan.model_dump(mode="json")
    commit(db, goal)
    return draft_view(db, goal)


def decompose(db, uid, gid):
    goal = owned(db, uid, gid)
    require(goal.status == "draft")
    revision = goal.revision
    capacity, context = assess(db, goal, 0)
    require(capacity.remaining_days > 0, "Deadline has passed", 422)
    # Release the database connection while waiting for the external provider.
    db.expunge(goal)
    db.rollback()
    plan = decomposition.generate(goal, context)
    return save_draft(db, owned(db, uid, gid, write=True), revision, plan)


def confirm(db, goal, revision):
    require(goal.status == "draft" and goal.draft and goal.revision == revision,
            "Missing, stale or already confirmed draft")
    plan = Plan.model_validate(goal.draft)
    try:
        db.add_all(Milestone(goal_id=goal.id, **m.model_dump()) for m in plan.milestones)
        db.flush()
        db.add_all(Task(goal_id=goal.id, **t.model_dump(exclude={"requires"})) for t in plan.tasks)
        db.flush()
        db.add_all(TaskDependency(goal_id=goal.id, task_key=t.key, requires_key=p)
                   for t in plan.tasks for p in t.requires)
        goal.success_criteria = plan.success_criteria
        goal.status = "active"
        goal.draft = None
        commit(db, goal)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Confirmation conflict") from None
    except Exception:
        db.rollback()
        raise
    return details(db, goal)


def active(db, uid, gid):
    goal = owned(db, uid, gid, write=True)
    require(goal.status in ("active", "completed"), "Confirm the draft before editing live items")
    return goal


def replace_edges(db, goal, key, parents):
    edges = graph(db, goal)
    require(key in edges, "Task not found", 404)
    before = set(edges[key])
    edges[key] = parents
    try:
        validate_graph(edges)
    except ValueError:
        raise HTTPException(422, "Invalid prerequisite or circular dependency") from None
    for p in before - set(parents):
        db.delete(db.get(TaskDependency, (goal.id, key, p)))
    for p in set(parents) - before:
        db.add(TaskDependency(goal_id=goal.id, task_key=key, requires_key=p))


def put_item(db, goal, model, data, key=None):
    creating = key is None
    require(creating or key == data.key, "Keys are immutable", 422)
    item = db.get(model, (goal.id, data.key))
    if creating:
        require(item is None, "Duplicate key")
        item = model(goal_id=goal.id)
    else:
        require(item is not None, "Item not found", 404)
    if model is Task:
        require(db.get(Milestone, (goal.id, data.milestone_key)) is not None,
                "Unknown milestone", 422)
        if not creating:
            item.credited_minutes = (min(item.credited_minutes, data.estimated_minutes - 1)
                                     if data.status == "in_progress" else 0)
    for field, value in data.model_dump(exclude={"requires"}).items():
        setattr(item, field, value)
    db.add(item)
    db.flush()
    if model is Task:
        replace_edges(db, goal, data.key, data.requires)
    goal.status = ("completed" if all(t.status == "completed" for t in rows(db, Task, goal))
                   else "active")
    commit(db, goal)
    return details(db, goal)
