from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.engines.procrastination.analysis import summarize
from app.models import Goal, Task, TaskDependency, ScheduleItem, DailySchedule, UserProfile
from app.models.activity import Activity
from app.services import goals, schedule_context as ctx
from app.services.goals import require


def local_day(db, uid, now):
    profile = db.get(UserProfile, uid)
    return now.astimezone(ZoneInfo(profile.timezone if profile else "UTC")).date()


def record(db, uid, data):
    ctx.serialize(db, uid)
    goal = goals.owned(db, uid, data.goal_id, write=True)
    require(goal.status == "active", "Choose an active goal")
    tasks = {t.key: t for t in goals.rows(db, Task, goal)}
    task = tasks.get(data.task_key)
    require(task is not None, "Task not found", 404)
    require(task.status != "completed", "Task already completed")
    now = ctx.now_utc()
    day = local_day(db, uid, now)
    require(day >= goal.start_date, "This goal has not started")
    working = data.outcome in ("completed", "partial")
    require(working == (data.actual > 0), "Enter minutes for work only", 422)
    if data.item_id:
        row = db.scalar(select(ScheduleItem).filter_by(
            id=data.item_id, user_id=uid, active=True, goal_id=goal.id, task_key=task.key))
        require(row is not None, "Block not found", 404)
        require(row.execution_status == "planned" and row.end_at <= now,
                "Choose an elapsed, unlogged block")
        row.execution_status = ("completed" if data.outcome == "completed" else
                                "in_progress" if working else "missed")
    credit = 0
    if working:
        parents = db.scalars(select(TaskDependency.requires_key).filter_by(
            goal_id=goal.id, task_key=task.key))
        require(all(tasks[k].status == "completed" for k in parents),
                "Complete prerequisites first")
        done = data.outcome == "completed"
        remaining = task.estimated_minutes - task.credited_minutes
        credit = remaining if done else min(data.actual, remaining - 1)
        task.credited_minutes += credit
        task.status = "completed" if done else "in_progress"
        if all(t.status == "completed" for t in tasks.values()):
            goal.status = "completed"
    db.add(Activity(**data.model_dump(), user_id=uid, recorded_at=now, day=day, credit=credit))
    goals.commit(db, goal)


def report(db, uid):
    now = ctx.now_utc()
    today = local_day(db, uid, now)
    pairs = db.execute(select(Goal, Task).join(Task, Task.goal_id == Goal.id)
                       .where(Goal.user_id == uid, Goal.status.in_(["active", "completed"]))
                       .order_by(Goal.deadline, Goal.id, Task.sequence)).all()
    blocks = db.execute(select(ScheduleItem, DailySchedule.local_date)
                        .where(ScheduleItem.user_id == uid, ScheduleItem.active, ScheduleItem.kind == "task")
                        .join(DailySchedule, DailySchedule.id == ScheduleItem.schedule_id)
                        .where(ScheduleItem.end_at <= now).order_by(ScheduleItem.start_at))
    logs = db.scalars(select(Activity).filter_by(user_id=uid).order_by(Activity.recorded_at))
    return summarize(today, pairs, blocks, logs)
