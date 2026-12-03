from uuid import uuid4
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.db.models import AlertRow, DeviceRow
from app.events import create_offline_alert
from app.models import DeviceResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services import device_service as device_service_module
from app.services.device_service import DeviceService
from scripts import seed_devices


def test_seed_preserves_existing_devices_and_skips_conflicts(
    monkeypatch: pytest.MonkeyPatch, tmp_path, capsys: pytest.CaptureFixture[str]
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'seed.db'}")
    database.Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    original_id = uuid4()
    with session_factory() as session:
        session.add(DeviceRow(
            device_id=original_id, name="Existing device", device_type="server",
            ip_address="192.168.60.11", status="offline",
        ))
        session.commit()
    monkeypatch.setattr(seed_devices, "engine", engine)
    monkeypatch.setattr(seed_devices, "SessionLocal", session_factory)

    seed_devices.main()
    assert "Inserted: 14; skipped: 1" in capsys.readouterr().out
    seed_devices.main()
    assert "Inserted: 0; skipped: 15" in capsys.readouterr().out
    with session_factory() as session:
        rows = session.scalars(select(DeviceRow)).all()
        assert len(rows) == 15
        original = session.get(DeviceRow, original_id)
        assert original is not None
        assert (original.name, original.status) == ("Existing device", "offline")
        assert {(row.name, row.device_type, row.ip_address, row.status) for row in rows if row.device_id != original_id} == set(seed_devices.DEMO_DEVICES[1:])
    engine.dispose()


def test_get_session_commits_and_closes_on_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = Mock()
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    dependency = database.get_session()

    assert next(dependency) is session
    with pytest.raises(StopIteration):
        next(dependency)

    session.commit.assert_called_once_with()
    session.rollback.assert_not_called()
    session.close.assert_called_once_with()


def test_get_session_rolls_back_and_closes_on_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = Mock()
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    dependency = database.get_session()
    assert next(dependency) is session

    with pytest.raises(RuntimeError, match="request failed"):
        dependency.throw(RuntimeError("request failed"))

    session.commit.assert_not_called()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_status_and_alert_are_rolled_back_together(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'rollback.db'}",
        connect_args={"check_same_thread": False},
    )
    database.Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    device_id = uuid4()
    original_device = DeviceResponse(
        device_id=device_id,
        name="Transaction Router",
        device_type="router",
        ip_address="192.168.1.50",
    )

    with session_factory() as seed_session:
        SQLAlchemyDeviceRepository(seed_session).add_device(original_device)
        seed_session.commit()

    monkeypatch.setattr(database, "SessionLocal", session_factory)
    unit_of_work = database.get_session()
    request_session = next(unit_of_work)
    repository = SQLAlchemyDeviceRepository(request_session)
    service = DeviceService(repository)

    def stage_alert_then_fail(
        repository_arg: SQLAlchemyDeviceRepository, changed_device_id
    ) -> None:
        create_offline_alert(repository_arg, changed_device_id)
        assert request_session.dirty
        assert any(isinstance(row, AlertRow) for row in request_session.new)
        raise RuntimeError("fail before dependency commit")

    monkeypatch.setattr(
        device_service_module, "create_offline_alert", stage_alert_then_fail
    )
    with pytest.raises(RuntimeError, match="fail before dependency commit") as error:
        service.update_status(device_id, "offline")

    with pytest.raises(RuntimeError, match="fail before dependency commit"):
        unit_of_work.throw(error.value)

    with Session(engine) as verification_session:
        persisted_device = verification_session.get(DeviceRow, device_id)
        persisted_alerts = verification_session.scalars(select(AlertRow)).all()
        assert persisted_device is not None
        assert persisted_device.status == "online"
        assert persisted_alerts == []

    engine.dispose()