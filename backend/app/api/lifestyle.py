from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.models import DailyRoutine, FixedCommitment, UserPreferences, UserProfile
from app.schemas.lifestyle import (
    Availability, Commitment, CommitmentView, Preferences, Profile, ProfileView, Progress, Routine,
)
from app.services import lifestyle as service

router = APIRouter(prefix="/api/v1", tags=["Lifestyle"])
Weekday = Annotated[int, Path(ge=0, le=6)]
ItemId = Annotated[int, Path(ge=1, le=2147483647)]


@router.get("/profile")
def get_profile(user: CurrentUser, db: Database) -> ProfileView:
    return service.profile_view(user, service.required(db.get(UserProfile, user.id)))


@router.put("/profile")
def put_profile(data: Profile, user: CurrentUser, db: Database) -> ProfileView:
    service.lock_owner(db, user.id)
    row = db.get(UserProfile, user.id) or UserProfile(user_id=user.id)
    return service.profile_view(user, service.save(db, row, data))


@router.get("/preferences")
def get_preferences(user: CurrentUser, db: Database) -> Preferences:
    return service.preferences(db, user.id)


@router.put("/preferences", response_model=Preferences)
def put_preferences(data: Preferences, user: CurrentUser, db: Database):
    service.lock_owner(db, user.id)
    row = db.get(UserPreferences, user.id) or UserPreferences(user_id=user.id)
    return service.save(db, row, data)


@router.get("/routines", response_model=list[Routine])
def list_routines(user: CurrentUser, db: Database):
    return service.routines(db, user.id)


@router.post("/routines", status_code=201, response_model=Routine)
def create_routine(data: Routine, user: CurrentUser, db: Database):
    return service.store_routine(db, user.id, data, create=True)


@router.get("/routines/{weekday}", response_model=Routine)
def get_routine(weekday: Weekday, user: CurrentUser, db: Database):
    return service.required(db.get(DailyRoutine, (user.id, weekday)))


@router.put("/routines/{weekday}", response_model=Routine)
def update_routine(weekday: Weekday, data: Routine, user: CurrentUser, db: Database):
    if weekday != data.weekday:
        raise HTTPException(422, "Weekdays must match")
    return service.store_routine(db, user.id, data, create=False)


@router.delete("/routines/{weekday}", status_code=204)
def delete_routine(weekday: Weekday, user: CurrentUser, db: Database):
    service.lock_owner(db, user.id)
    db.delete(service.required(db.get(DailyRoutine, (user.id, weekday))))
    db.flush()
    profile = db.get(UserProfile, user.id)
    if profile and not service.routines(db, user.id):
        profile.onboarding_completed = False
    db.commit()


@router.get("/commitments", response_model=list[CommitmentView])
def list_commitments(user: CurrentUser, db: Database):
    return db.scalars(select(FixedCommitment).filter_by(user_id=user.id)
                      .order_by(FixedCommitment.id)).all()


@router.post("/commitments", status_code=201, response_model=CommitmentView)
def create_commitment(data: Commitment, user: CurrentUser, db: Database):
    return service.save(db, FixedCommitment(user_id=user.id), data)


@router.get("/commitments/{item_id}", response_model=CommitmentView)
def get_commitment(item_id: ItemId, user: CurrentUser, db: Database):
    return service.commitment(db, user.id, item_id)


@router.put("/commitments/{item_id}", response_model=CommitmentView)
def update_commitment(item_id: ItemId, data: Commitment, user: CurrentUser, db: Database):
    service.lock_owner(db, user.id)
    return service.save(db, service.commitment(db, user.id, item_id), data)


@router.delete("/commitments/{item_id}", status_code=204)
def delete_commitment(item_id: ItemId, user: CurrentUser, db: Database):
    service.lock_owner(db, user.id)
    db.delete(service.commitment(db, user.id, item_id))
    db.commit()


@router.get("/availability")
def get_availability(user: CurrentUser, db: Database, day: Annotated[date, Query(alias="date")]) -> Availability:
    if day.year in (1, 9999):
        raise HTTPException(422, "Date outside supported range")
    return service.availability(db, user.id, day)


@router.get("/onboarding/progress")
def get_progress(user: CurrentUser, db: Database) -> Progress:
    return service.progress(db, user.id)


@router.post("/onboarding/complete")
def complete_onboarding(user: CurrentUser, db: Database) -> Progress:
    return service.progress(db, user.id, complete=True)
