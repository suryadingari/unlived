from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.activity import router as activity_router
from app.api.schedules import router as schedules_router
from app.api.digital_twin import router as twin_router
from app.api.goals import router as goals_router
from app.api.auth import router as auth_router
from app.api.lifestyle import router as lifestyle_router
from app.core.config import settings
from app.core.database import engine


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    description="Consequence-aware agentic AI for goal achievement",
    version="0.1.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


app.include_router(auth_router)
app.include_router(activity_router)
app.include_router(goals_router)
app.include_router(twin_router)
app.include_router(schedules_router)
app.include_router(lifestyle_router)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc: RequestValidationError):
    # FastAPI otherwise echoes raw inputs, including passwords and malformed JSON.
    errors = [
        {"loc": error["loc"], "type": error["type"], "msg": error["msg"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/")
def root():
    return {
        "application": settings.APP_NAME,
        "tagline": "Meet the life you could live.",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/health/db")
def database_health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable"
        )