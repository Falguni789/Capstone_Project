from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base, get_session
from app.db.models import AlertRow, UserRow
from app.main import create_app
from app.security import create_access_token, hash_password
from scripts.seed_demo_alerts import cleanup_demo_alerts, seed_demo_alerts


@pytest.fixture
def analytics_client(
    tmp_path,
) -> Generator[tuple[TestClient, sessionmaker], None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'analytics-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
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
        admin = UserRow(
            username="test-admin",
            hashed_password=hash_password("test-fixture-password"),
            role="admin",
        )
        session.add(admin)
        session.flush()
        access_token = create_access_token(admin.id)
    try:
        with TestClient(
            app, headers={"Authorization": f"Bearer {access_token}"}
        ) as client:
            yield client, session_factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def create_device(
    client: TestClient,
    *,
    name: str,
    device_type: str,
    ip_address: str,
    status: str = "online",
) -> dict[str, str]:
    response = client.post(
        "/devices",
        json={
            "name": name,
            "device_type": device_type,
            "ip_address": ip_address,
            "status": status,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_analytics_returns_empty_database_values(analytics_client) -> None:
    client, _ = analytics_client

    response = client.get(
        "/analytics/devices", headers={"X-Request-ID": "analytics-empty"}
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "analytics-empty"
    assert response.json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_type_breakdown": [
            {
                "device_type": device_type,
                "total_count": 0,
                "online_count": 0,
                "offline_count": 0,
            }
            for device_type in ("router", "switch", "server")
        ],
        "total_alerts": 0,
        "alert_counts_by_device": [],
        "repeated_alert_devices": [],
        "latest_alerts": [],
    }


def test_analytics_groups_device_counts_and_keeps_zero_alert_devices(
    analytics_client,
) -> None:
    client, _ = analytics_client
    create_device(
        client,
        name="Router Online",
        device_type="router",
        ip_address="192.168.10.1",
    )
    create_device(
        client,
        name="Router Offline",
        device_type="router",
        ip_address="192.168.10.2",
        status="offline",
    )
    create_device(
        client,
        name="Switch Online",
        device_type="switch",
        ip_address="192.168.10.3",
    )
    create_device(
        client,
        name="Server Offline",
        device_type="server",
        ip_address="192.168.10.4",
        status="offline",
    )

    response = client.get("/analytics/devices")

    assert response.status_code == 200
    body = response.json()
    assert (body["total_devices"], body["online_count"], body["offline_count"]) == (
        4,
        2,
        2,
    )
    assert body["device_type_breakdown"] == [
        {
            "device_type": "router",
            "total_count": 2,
            "online_count": 1,
            "offline_count": 1,
        },
        {
            "device_type": "switch",
            "total_count": 1,
            "online_count": 1,
            "offline_count": 0,
        },
        {
            "device_type": "server",
            "total_count": 1,
            "online_count": 0,
            "offline_count": 1,
        },
    ]
    assert all(item["alert_count"] == 0 for item in body["alert_counts_by_device"])
    assert body["repeated_alert_devices"] == []
    assert body["latest_alerts"] == []


def test_analytics_joins_repeats_and_returns_latest_alert_per_device(
    analytics_client,
) -> None:
    client, session_factory = analytics_client
    repeated = create_device(
        client,
        name="RTR-103",
        device_type="router",
        ip_address="192.168.20.1",
    )
    single = create_device(
        client,
        name="Switch-01",
        device_type="switch",
        ip_address="192.168.20.2",
    )
    create_device(
        client,
        name="Server-01",
        device_type="server",
        ip_address="192.168.20.3",
    )
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    with session_factory.begin() as session:
        session.add_all(
            [
                AlertRow(
                    device_id=UUID(repeated["device_id"]),
                    message=f"RTR-103 alert {sequence}",
                    timestamp=start + timedelta(hours=sequence),
                )
                for sequence in (1, 2, 3)
            ]
            + [
                AlertRow(
                    device_id=UUID(single["device_id"]),
                    message="Switch alert",
                    timestamp=start + timedelta(hours=4),
                )
            ]
        )

    response = client.get("/analytics/devices")

    assert response.status_code == 200
    body = response.json()
    assert body["total_alerts"] == 4
    assert {
        item["device_name"]: item["alert_count"]
        for item in body["alert_counts_by_device"]
    } == {"RTR-103": 3, "Switch-01": 1, "Server-01": 0}
    assert body["repeated_alert_devices"] == [
        {
            "device_id": repeated["device_id"],
            "device_name": "RTR-103",
            "alert_count": 3,
        }
    ]
    assert [alert["device_name"] for alert in body["latest_alerts"]] == [
        "Switch-01",
        "RTR-103",
    ]
    assert [alert["message"] for alert in body["latest_alerts"]] == [
        "Switch alert",
        "RTR-103 alert 3",
    ]


def test_demo_alert_seed_is_repeatable_and_cleanup_preserves_existing_alerts(
    analytics_client,
) -> None:
    client, session_factory = analytics_client
    router = create_device(
        client,
        name="Cisco-Core-Router-01",
        device_type="router",
        ip_address="192.168.30.1",
    )
    create_device(
        client,
        name="Cisco-Edge-Switch-01",
        device_type="switch",
        ip_address="192.168.30.2",
    )
    create_device(
        client,
        name="App-Server-01",
        device_type="server",
        ip_address="192.168.30.3",
    )
    with session_factory.begin() as session:
        session.add(
            AlertRow(
                device_id=UUID(router["device_id"]),
                message="Existing learner alert",
                timestamp=datetime(2026, 11, 30, tzinfo=timezone.utc),
            )
        )

    with session_factory.begin() as session:
        first_run = seed_demo_alerts(session)
    with session_factory.begin() as session:
        second_run = seed_demo_alerts(session)

    assert len(first_run) == 4
    assert [alert.id for alert in second_run] == [alert.id for alert in first_run]

    with session_factory.begin() as session:
        assert cleanup_demo_alerts(session) == 4
    with session_factory() as session:
        remaining = session.scalars(select(AlertRow)).all()

    assert [alert.message for alert in remaining] == ["Existing learner alert"]