from fastapi import APIRouter

from app.api.dependencies import Database
from app.api.schedules import Owner
from app.schemas.activity import ActivityReport, Entry
from app.services import activity

router = APIRouter(prefix="/api/v1/activity", tags=["Activity Journal"])


@router.get("")
def report(uid: Owner, db: Database) -> ActivityReport:
    return activity.report(db, uid)


@router.post("", status_code=201)
def log(data: Entry, uid: Owner, db: Database):
    activity.record(db, uid, data)
    return {"id": data.id}
