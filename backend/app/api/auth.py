from fastapi import APIRouter, HTTPException, Response

from app.api.dependencies import CurrentUser, Database
from app.core.security import create_access_token
from app.models import User
from app.schemas.auth import AccessToken, Login, Registration, UserResponse
from app.services.auth import EmailTaken, authenticate, register_user

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(data: Registration, db: Database) -> User:
    try:
        return register_user(db, data)
    except EmailTaken:
        raise HTTPException(409, "Email already registered") from None


@router.post("/login")
def login(data: Login, db: Database, response: Response) -> AccessToken:
    user = authenticate(db, data)
    if user is None:
        raise HTTPException(401, "Invalid email or password")
    response.headers["Cache-Control"] = "no-store"
    return AccessToken(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser) -> User:
    return user
