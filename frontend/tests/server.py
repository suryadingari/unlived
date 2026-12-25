"""Loopback-only browser test harness. Launch from frontend via Playwright."""
import asyncio
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from tests import conftest
from tests.test_goals import PLAN, mock_provider
from app.core.config import settings
from app.core.database import get_db, SessionLocal
from app.main import app
from pydantic import SecretStr

lock = asyncio.Lock()


async def sequential(scope, receive, send):
    if scope["type"] != "http":
        return await app(scope, receive, send)
    # The fixture owns one connection across requests.
    async with lock:
        return await app(scope, receive, send)


with pytest.MonkeyPatch.context() as mp, contextmanager(conftest.connection.__wrapped__)(mp) as conn:
    mp.setattr(settings, "SARVAM_API_KEY", SecretStr(""))
    mock_provider(mp, json.dumps(PLAN))

    def session():
        with SessionLocal(bind=conn, join_transaction_mode="create_savepoint") as db:
            yield db

    app.dependency_overrides[get_db] = session
    uvicorn.run(sequential, host="127.0.0.1", port=8179, access_log=False, log_level="critical")
