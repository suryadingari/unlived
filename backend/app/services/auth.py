from secrets import token_urlsafe

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import User
from app.schemas.auth import Login, Registration

# Keep password verification work comparable for unknown addresses.
_DUMMY_HASH = hash_password(token_urlsafe(32))


class EmailTaken(Exception):
    pass


def register_user(db: Session, data: Registration) -> User:
    user = User(
        full_name=data.full_name,
        email=data.email,
        hashed_password=hash_password(data.password.get_secret_value()),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        diag = getattr(exc.orig, "diag", None)
        if getattr(diag, "constraint_name", None) == "ix_users_email":
            raise EmailTaken from None
        raise
    return user


def authenticate(db: Session, data: Login) -> User | None:
    user = db.scalar(select(User).where(User.email == data.email))
    encoded = user.hashed_password if user else _DUMMY_HASH
    valid = verify_password(data.password.get_secret_value(), encoded)
    if not valid or user is None or not user.is_active:
        return None
    return user
