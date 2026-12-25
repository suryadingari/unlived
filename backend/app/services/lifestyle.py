from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import DailyRoutine, FixedCommitment, User, UserPreferences, UserProfile
from app.schemas.lifestyle import Commitment, Preferences, ProfileView, Progress, Routine
from app.services.availability import calculate_availability, weekly_minutes


def lock_owner(db: Session, uid: int):
    # Serialize writes per user, including adjacent weekday checks and completion.
    db.execute(select(User.id).where(User.id == uid).with_for_update()).scalar_one()


def required(row):
    if row is None:
        raise HTTPException(404, "Record not found")
    return row


def save(db: Session, row, data):
    values = data.model_dump()
    for key in ("intervals", "preferred_hours"):
        if key in values:
            values[key] = data.model_dump(mode="json")[key]
    for key, value in values.items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    return row


def profile_view(user: User, row: UserProfile) -> ProfileView:
    return ProfileView(full_name=user.full_name, email=user.email, occupation=row.occupation,
                       timezone=row.timezone, preferred_language=row.preferred_language,
                       description=row.description, onboarding_completed=row.onboarding_completed)


def preferences(db: Session, uid: int) -> Preferences:
    row = db.get(UserPreferences, uid)
    return Preferences.model_validate(row) if row else Preferences()


def routines(db: Session, uid: int):
    return db.scalars(select(DailyRoutine).where(
        DailyRoutine.user_id == uid).order_by(DailyRoutine.weekday)).all()


def store_routine(db: Session, uid: int, data: Routine, *, create: bool):
    lock_owner(db, uid)
    existing = db.get(DailyRoutine, (uid, data.weekday))
    if create and existing:
        raise HTTPException(409, "Routine already exists")
    if not create:
        required(existing)
    minutes = weekly_minutes(data)
    for other in routines(db, uid):
        if other.weekday != data.weekday and minutes & weekly_minutes(Routine.model_validate(other)):
            raise HTTPException(422, "Waking hours overlap another routine")
    return save(db, existing or DailyRoutine(user_id=uid), data)


def commitment(db: Session, uid: int, item_id: int):
    return required(db.scalar(select(FixedCommitment).filter_by(user_id=uid, id=item_id)))


def progress(db: Session, uid: int, *, complete=False) -> Progress:
    if complete:
        lock_owner(db, uid)
    profile = db.get(UserProfile, uid)
    missing = []
    if not profile:
        missing.append("profile")
    if not db.get(UserPreferences, uid):
        missing.append("preferences")
    if not routines(db, uid):
        missing.append("routine")
    if complete:
        if missing:
            raise HTTPException(422, detail={"missing": missing})
        profile.onboarding_completed = True
        db.commit()
    return Progress(completed=bool(profile and profile.onboarding_completed and not missing),
                    missing=missing)


def availability(db: Session, uid: int, day: date):
    profile = required(db.get(UserProfile, uid))
    dates = (day, day - timedelta(days=1))
    items = db.scalars(select(FixedCommitment).where(
        FixedCommitment.user_id == uid,
        or_(FixedCommitment.on_date.in_(dates),
            FixedCommitment.weekday.in_([d.weekday() for d in dates])),
    ))
    return calculate_availability(
        day, profile.timezone, [Routine.model_validate(r) for r in routines(db, uid)],
        [Commitment.model_validate(c) for c in items], preferences(db, uid),
    )
