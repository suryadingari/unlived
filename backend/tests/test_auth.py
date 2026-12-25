import secrets
from time import time

import jwt
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.models import User

AUTH = "/api/v1/auth"


def register(client, account):
    response = client.post(AUTH + "/register", json=account)
    assert response.status_code == 201
    return response.json()


def login(client, account):
    return client.post(AUTH + "/login", json={k: account[k] for k in ("email", "password")})


def me(client, token):
    return client.get(AUTH + "/me", headers={"Authorization": "Bearer " + token})


def test_register(client, account, connection):
    user = register(client, account)
    assert user == dict(id=1, full_name="Test Person", email="test@example.com", is_active=True)
    encoded = connection.scalar(select(User.hashed_password))
    assert encoded.startswith("$argon2id$")
    assert verify_password(account["password"], encoded)


def test_argon2(account):
    password = account["password"]
    encoded = hash_password(password)
    assert hash_password(password) != encoded
    assert verify_password(password, encoded)
    assert not verify_password(password + "x", encoded)


@pytest.mark.parametrize("field,value", [
    ("email", "invalid"), ("password", "tiny"), ("password", " " * 16),
    ("password", "x" * 129), ("full_name", " "), ("is_active", True),
])
def test_invalid_registration(client, account, field, value):
    body = {**account, field: value}
    response = client.post(AUTH + "/register", json=body)
    assert response.status_code == 422
    assert body["password"] not in response.text
    assert all("input" not in error for error in response.json()["detail"])


def test_bad_login_body(client, account):
    response = client.post(AUTH + "/login", json=[account])
    assert response.status_code == 422
    assert account["password"] not in response.text


@pytest.mark.parametrize("email", ["Test@Example.COM", " test@example.com "])
def test_unique_conflict_and_rollback(client, account, email):
    register(client, account)
    assert client.post(AUTH + "/register", json={**account, "email": email}).status_code == 409
    assert login(client, account).status_code == 200


def test_login_and_me(client, account):
    user = register(client, account)
    response = login(client, {**account, "email": " TEST@example.com "})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert set(data) == {"access_token", "token_type"}
    assert data["token_type"] == "bearer"
    claims = jwt.decode(data["access_token"], settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    assert claims["sub"] == str(user["id"])
    assert abs(claims["exp"] - time() - settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60) < 5
    assert me(client, data["access_token"]).json() == user


def test_generic_denial_and_deactivation(client, account, connection):
    unknown = login(client, account)
    register(client, account)
    wrong = login(client, {**account, "password": "incorrect"})
    token = login(client, account).json()["access_token"]
    connection.exec_driver_sql("UPDATE pg_temp.users SET is_active = false")
    inactive = login(client, account)
    for response in (wrong, unknown, inactive):
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid email or password"}
    assert me(client, token).status_code == 401


def test_missing_token(client):
    response = client.get(AUTH + "/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_invalid_token(client):
    assert me(client, "malformed").status_code == 401


@pytest.mark.parametrize("case", [
    "expired", "missing_exp", "missing_sub", "wrong_key", "bad_id", "unknown_id", "oversize",
])
def test_reject_claims(client, account, case):
    register(client, account)
    claims = {"sub": "1", "exp": int(time()) + 600}
    key = settings.JWT_SECRET_KEY
    if case == "expired":
        claims["exp"] = int(time()) - 60
    elif case.startswith("missing_"):
        claims.pop(case.removeprefix("missing_"))
    elif case == "wrong_key":
        key = secrets.token_urlsafe(64)
    else:
        claims["sub"] = {"bad_id": "01", "unknown_id": "2", "oversize": "9999999999"}[case]
    token = jwt.encode(claims, key, algorithm=settings.JWT_ALGORITHM)
    assert me(client, token).status_code == 401


def test_isolation(client, account):
    other = {**account, "email": "other@example.com", "full_name": "Other"}
    for data in (account, other):
        register(client, data)
    for data in (account, other):
        token = login(client, data).json()["access_token"]
        response = client.get(AUTH + "/me?user_id=2", headers={"Authorization": "Bearer " + token})
        assert response.json()["email"] == data["email"].lower()
        assert "password" not in response.text


def test_docs_and_health(client):
    for path in ("/", "/health", "/health/db", "/docs"):
        assert client.get(path).status_code == 200
    assert "SwaggerUIBundle" in client.get("/docs").text
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    assert "post" in paths[AUTH + "/register"]
    assert "post" in paths[AUTH + "/login"]
    assert paths[AUTH + "/me"]["get"]["security"] == [{"HTTPBearer": []}]
    assert "hashed_password" not in str(spec)
