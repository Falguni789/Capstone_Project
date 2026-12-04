from datetime import datetime, timezone
from collections.abc import Generator
from datetime import timedelta

import jwt
import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.db.database import Base, get_session
from app.db.models import UserRow
from app.main import create_app
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import create_access_token, hash_password
from scripts import seed_users

ADMIN_PASSWORD = "test-admin-password"
VIEWER_PASSWORD = "test-viewer-password"


@pytest.fixture
def auth_client(tmp_path) -> Generator[tuple[TestClient, sessionmaker], None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'auth-api.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    def override_get_session() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app = create_app(database_engine=engine)
    app.dependency_overrides[get_session] = override_get_session
    with session_factory.begin() as session:
        session.add_all(
            [
                UserRow(
                    username="admin",
                    hashed_password=hash_password(ADMIN_PASSWORD),
                    role="admin",
                ),
                UserRow(
                    username="viewer",
                    hashed_password=hash_password(VIEWER_PASSWORD),
                    role="viewer",
                ),
                UserRow(
                    username="broken-hash",
                    hashed_password="not-an-argon2-hash",
                    role="viewer",
                ),
            ]
        )
    try:
        with TestClient(app) as client:
            yield client, session_factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def login(client: TestClient, username: str, password: str) -> str:
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_user_table_enforces_unique_username_and_role_constraint(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'users.db'}")
    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        session.add(
            UserRow(
                username="netadmin",
                hashed_password="argon2-hash",
                role="admin",
                created_at=datetime.now(timezone.utc),
            )
        )
        session.commit()
        session.add(
            UserRow(username="netadmin", hashed_password="another-hash", role="viewer")
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(
            UserRow(username="invalid-role", hashed_password="argon2-hash", role="owner")
        )
        with pytest.raises(IntegrityError):
            session.commit()

    with Session(engine) as session:
        users = session.scalars(select(UserRow)).all()
        assert [user.username for user in users] == ["netadmin"]
    engine.dispose()


def test_auth_schemas_never_expose_password_hash() -> None:
    user = UserRow(
        id=1,
        username="netadmin",
        hashed_password="must-not-appear",
        role="admin",
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    profile = UserResponse.model_validate(user).model_dump()

    assert profile == {
        "id": 1,
        "username": "netadmin",
        "role": "admin",
        "is_active": True,
        "created_at": user.created_at,
    }
    assert "hashed_password" not in profile
    assert "must-not-appear" not in str(profile)
    assert TokenResponse(access_token="signed-token", expires_in=1800).token_type == "bearer"
    with pytest.raises(ValidationError):
        LoginRequest(username="", password="password")


def test_login_profile_and_public_routes(auth_client) -> None:
    client, _ = auth_client
    response = client.post(
        "/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD}
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] == 1800
    token = response.json()["access_token"]
    profile = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.json()["username"] == "admin"
    assert profile.json()["role"] == "admin"
    assert "hashed_password" not in profile.json()
    assert client.get("/health").status_code == 200
    assert client.get("/docs").status_code == 200


def test_invalid_credentials_and_malformed_hash_are_generic(auth_client) -> None:
    client, _ = auth_client
    responses = [
        client.post("/auth/login", json={"username": "missing", "password": "wrong"}),
        client.post("/auth/login", json={"username": "admin", "password": "wrong"}),
        client.post(
            "/auth/login", json={"username": "broken-hash", "password": "wrong"}
        ),
    ]

    assert [response.status_code for response in responses] == [401, 401, 401]
    assert len({response.json()["detail"] for response in responses}) == 1
    assert all(response.headers["WWW-Authenticate"] == "Bearer" for response in responses)
    oversized_password = "p" * 257
    invalid = client.post(
        "/auth/login", json={"username": "admin", "password": oversized_password}
    )
    assert invalid.status_code == 422
    assert oversized_password not in invalid.text


def test_protected_routes_reject_missing_invalid_expired_and_tampered_tokens(
    auth_client,
) -> None:
    client, _ = auth_client
    missing = client.get("/devices")
    assert missing.status_code == 401
    assert missing.headers["WWW-Authenticate"] == "Bearer"

    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {"sub": "1", "iat": now - timedelta(minutes=2), "exp": now - timedelta(minutes=1)},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    wrong_signature = jwt.encode(
        {"sub": "1", "iat": now, "exp": now + timedelta(minutes=5)},
        f"{JWT_SECRET_KEY}-wrong",
        algorithm=JWT_ALGORITHM,
    )
    for token in ("not-a-token", expired, wrong_signature):
        response = client.get("/devices", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid authentication credentials"
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_viewer_reads_but_cannot_write_and_admin_can_write(auth_client) -> None:
    client, _ = auth_client
    admin_token = login(client, "admin", ADMIN_PASSWORD)
    viewer_token = login(client, "viewer", VIEWER_PASSWORD)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}
    payload = {
        "name": "Auth Router",
        "device_type": "router",
        "ip_address": "192.168.1.20",
    }

    created = client.post("/devices", json=payload, headers=admin_headers)
    assert created.status_code == 201
    device_id = created.json()["device_id"]
    assert client.get("/devices", headers=viewer_headers).status_code == 200
    assert client.get("/alerts", headers=viewer_headers).status_code == 200
    assert client.get("/analytics/devices", headers=viewer_headers).status_code == 200
    assert client.post("/devices", json={**payload, "ip_address": "192.168.1.21"}, headers=viewer_headers).status_code == 403
    assert client.patch(
        f"/devices/{device_id}/status",
        json={"status": "offline"},
        headers=viewer_headers,
    ).status_code == 403
    assert client.patch(
        f"/devices/{device_id}/status",
        json={"status": "offline"},
        headers=admin_headers,
    ).status_code == 200


def test_current_user_must_still_exist_and_be_active_and_role_is_live(auth_client) -> None:
    client, session_factory = auth_client
    token = login(client, "admin", ADMIN_PASSWORD)
    headers = {"Authorization": f"Bearer {token}"}

    with session_factory.begin() as session:
        session.execute(update(UserRow).where(UserRow.username == "admin").values(is_active=False))
    assert client.get("/devices", headers=headers).status_code == 401

    with session_factory.begin() as session:
        session.execute(update(UserRow).where(UserRow.username == "admin").values(is_active=True, role="viewer"))
    assert client.post(
        "/devices",
        json={"name": "Denied", "device_type": "router", "ip_address": "192.168.1.22"},
        headers=headers,
    ).status_code == 403

    with session_factory.begin() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "admin"))
        assert user is not None
        session.delete(user)
    deleted = client.get("/devices", headers=headers)
    assert deleted.status_code == 401
    assert deleted.headers["WWW-Authenticate"] == "Bearer"


def test_cors_and_security_headers(auth_client) -> None:
    client, _ = auth_client
    response = client.get("/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    allowed = client.options(
        "/devices",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    denied = client.options(
        "/devices",
        headers={
            "Origin": "https://untrusted.invalid",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in denied.headers


def test_demo_user_seed_is_idempotent_and_does_not_log_credentials(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'seed-users.db'}")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(seed_users, "engine", engine)
    monkeypatch.setattr(seed_users, "SessionLocal", session_factory)
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "admin-test-password-2026")
    monkeypatch.setenv("DEMO_VIEWER_PASSWORD", "viewer-test-password-2026")

    seed_users.main()
    first_output = capsys.readouterr().out
    with Session(engine) as session:
        original_hashes = {
            user.username: user.hashed_password
            for user in session.scalars(select(UserRow)).all()
        }
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "different-admin-password-2026")
    monkeypatch.setenv("DEMO_VIEWER_PASSWORD", "different-viewer-password-2026")
    seed_users.main()
    second_output = capsys.readouterr().out

    assert first_output.strip() == "Inserted: 2; skipped: 0"
    assert second_output.strip() == "Inserted: 0; skipped: 2"
    assert "admin-test-password-2026" not in first_output + second_output
    assert "viewer-test-password-2026" not in first_output + second_output
    with Session(engine) as session:
        users = session.scalars(select(UserRow).order_by(UserRow.username)).all()
        assert [(user.username, user.role, user.is_active) for user in users] == [
            ("admin", "admin", True),
            ("viewer", "viewer", True),
        ]
        assert all(user.hashed_password.startswith("$argon2") for user in users)
        assert all("password-2026" not in user.hashed_password for user in users)
        assert {user.username: user.hashed_password for user in users} == original_hashes
    engine.dispose()


def test_demo_user_seed_requires_minimum_password_length(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "short")
    monkeypatch.setenv("DEMO_VIEWER_PASSWORD", "viewer-test-password-2026")

    with pytest.raises(ValueError, match="DEMO_ADMIN_PASSWORD"):
        seed_users.main()