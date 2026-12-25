import re
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import settings

_hasher = PasswordHash((Argon2Hasher(),))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    return _hasher.verify(password, encoded)


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": str(user_id), "exp": expires},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def token_user_id(token: str) -> int | None:
    try:
        claims = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except (jwt.InvalidTokenError, TypeError, OverflowError):
        return None

    subject = claims["sub"]
    if type(claims["exp"]) is not int or not isinstance(subject, str):
        return None
    if not re.fullmatch(r"[1-9][0-9]{0,9}", subject):
        return None
    user_id = int(subject)
    return user_id if user_id <= 2_147_483_647 else None
