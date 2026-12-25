import secrets


import pytest
from fastapi.testclient import TestClient


from app.core.config import settings
from app.core.database import SessionLocal, engine, get_db

from app.main import app


@pytest.fixture
def account():
    return dict(full_name="  Test Person ", email="Test@Example.COM", password=secrets.token_urlsafe(24))


@pytest.fixture
def connection(monkeypatch):
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", secrets.token_urlsafe(64))
    assert engine.url.database == "unlived"
    assert engine.url.host in {"localhost", "127.0.0.1", "::1"}
    with engine.connect() as conn, conn.begin():
        assert conn.exec_driver_sql("SELECT current_database()").scalar_one() == "unlived"
        # Exclude public from unqualified lookups. Never use the live ID sequence.
        conn.exec_driver_sql("SET LOCAL search_path = pg_temp")
        conn.exec_driver_sql("""
            CREATE TEMP TABLE users (LIKE public.users INCLUDING DEFAULTS)
        """)
        conn.exec_driver_sql("CREATE TEMP SEQUENCE test_user_ids")
        conn.exec_driver_sql("ALTER TABLE users ALTER COLUMN id SET DEFAULT nextval('test_user_ids')")
        conn.exec_driver_sql("ALTER TABLE users ADD PRIMARY KEY (id)")
        conn.exec_driver_sql("CREATE UNIQUE INDEX ix_users_email ON users(email)")
        assert conn.exec_driver_sql(
            "SELECT 'users'::regclass <> 'public.users'::regclass"
        ).scalar_one()
        for table in ("user_profiles", "user_preferences", "daily_routines", "fixed_commitments"):
            conn.exec_driver_sql(
                f"CREATE TEMP TABLE {table} (LIKE public.{table} INCLUDING DEFAULTS "
                "INCLUDING CONSTRAINTS INCLUDING INDEXES)"
            )
            conn.exec_driver_sql(f"ALTER TABLE {table} ADD FOREIGN KEY (user_id) REFERENCES users(id)")
        conn.exec_driver_sql("CREATE TEMP SEQUENCE test_commitment_ids")
        conn.exec_driver_sql(
            "ALTER TABLE fixed_commitments ALTER COLUMN id SET DEFAULT nextval('test_commitment_ids')"
        )
        for table in ("goals", "milestones", "tasks", "task_dependencies",
                      "daily_schedules", "schedule_items", "activity_logs"):
            conn.exec_driver_sql(
                f"CREATE TEMP TABLE {table} (LIKE public.{table} INCLUDING DEFAULTS "
                "INCLUDING CONSTRAINTS INCLUDING INDEXES)"
            )
            assert conn.exec_driver_sql(
                f"SELECT '{table}'::regclass <> 'public.{table}'::regclass"
            ).scalar_one()
            constraints = conn.exec_driver_sql(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                f"WHERE conrelid='public.{table}'::regclass AND contype='f'"
            ).scalars().all()
            for definition in constraints:
                conn.exec_driver_sql(f"ALTER TABLE {table} ADD " + definition.replace("public.", "pg_temp."))
        try:
            yield conn
        finally:
            conn.rollback()


@pytest.fixture
def client(connection):
    def isolated_session():
        with SessionLocal(bind=connection, join_transaction_mode="create_savepoint") as db:
            yield db

    app.dependency_overrides[get_db] = isolated_session
    try:
        with TestClient(app) as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_db)
