from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api.dependencies import CurrentUser, Database
from app.engines.scheduler.planner import Conflict
from app.schemas.goal import Revision
from app.schemas.schedule import Assessment, Daily, Horizon, Lock, Move, Proposal
from app.services import schedules


def transaction(db: Database, user: CurrentUser):
    try:
        yield user.id
    except (Conflict, IntegrityError) as exc:
        db.rollback()
        detail = str(exc) if isinstance(exc, Conflict) else "Schedule conflict. Refresh and retry"
        raise HTTPException(409, detail) from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Schedule unavailable") from None


Owner = Annotated[int, Depends(transaction, scope="function")]
router = APIRouter(prefix="/api/v1/schedules", tags=["Intelligent Scheduler"])


@router.post("/drafts", status_code=201)
def generate(data: Horizon, uid: Owner, db: Database) -> Proposal:
    return schedules.create(db, uid, data, "generate")


@router.post("/regenerate", status_code=201)
def regenerate(data: Horizon, uid: Owner, db: Database) -> Proposal:
    return schedules.create(db, uid, data, "regenerate")


@router.post("/revise", status_code=201)
def revise(data: Horizon, uid: Owner, db: Database) -> Proposal:
    return schedules.create(db, uid, data, "revise")


@router.get("/drafts/{bid}")
def review(bid: UUID, uid: Owner, db: Database) -> Proposal:
    return schedules.review(db, uid, bid)


@router.put("/drafts/{bid}/items/{item_id}")
def move(bid: UUID, item_id: UUID, data: Move, uid: Owner, db: Database) -> Proposal:
    return schedules.review(db, uid, bid, data.revision, item_id=item_id, move=data)


@router.delete("/drafts/{bid}/items/{item_id}")
def remove(bid: UUID, item_id: UUID, revision: Annotated[int, Query(ge=1)],
           uid: Owner, db: Database) -> Proposal:
    return schedules.review(db, uid, bid, revision, item_id=item_id)


@router.post("/drafts/{bid}/confirm")
def confirm(bid: UUID, data: Revision, uid: Owner, db: Database) -> Proposal:
    return schedules.review(db, uid, bid, data.revision, confirm=True)


@router.put("/items/{item_id}/lock")
def protect(item_id: UUID, data: Lock, uid: Owner, db: Database) -> Revision:
    return Revision(revision=schedules.lock_item(db, uid, item_id, data))


@router.get("/daily/{day}")
def daily(day: date, uid: Owner, db: Database, history: bool = False) -> list[Daily]:
    return schedules.history(db, uid, day, 1, history)


@router.get("")
def upcoming(start: date, uid: Owner, db: Database, days: Annotated[int, Query(ge=1, le=31)] = 7,
             history: bool = False) -> list[Daily]:
    return schedules.history(db, uid, start, days, history)


@router.post("/feasibility")
def feasibility(data: Horizon, uid: Owner, db: Database) -> Assessment:
    return schedules.create(db, uid, data, "feasibility")
