from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.database import SessionLocal
from app.db.models import AlertRow, DeviceRow

DEMO_MARKER = "[NETPULSE-H7-DEMO]"
DEMO_ALERTS = (
    ("Cisco-Core-Router-01", f"{DEMO_MARKER} router link flap"),
    ("Cisco-Core-Router-01", f"{DEMO_MARKER} router packet loss"),
    ("Cisco-Edge-Switch-01", f"{DEMO_MARKER} switch uplink errors"),
    ("App-Server-01", f"{DEMO_MARKER} server disk threshold"),
)


def seed_demo_alerts(session: Session) -> list[AlertRow]:
    device_names = {device_name for device_name, _ in DEMO_ALERTS}
    devices = {
        device.name: device
        for device in session.scalars(
            select(DeviceRow).where(DeviceRow.name.in_(device_names))
        ).all()
    }
    missing_devices = device_names - devices.keys()
    if missing_devices:
        raise ValueError(
            "Required demo devices are missing: " + ", ".join(sorted(missing_devices))
        )

    existing_messages = set(
        session.scalars(
            select(AlertRow.message).where(AlertRow.message.startswith(DEMO_MARKER))
        ).all()
    )
    now = datetime.now(timezone.utc)
    for index, (device_name, message) in enumerate(DEMO_ALERTS):
        if message in existing_messages:
            continue
        session.add(
            AlertRow(
                device_id=devices[device_name].device_id,
                message=message,
                timestamp=now - timedelta(minutes=len(DEMO_ALERTS) - index),
            )
        )
    session.flush()
    return session.scalars(
        select(AlertRow)
        .where(AlertRow.message.startswith(DEMO_MARKER))
        .order_by(AlertRow.id)
    ).all()


def cleanup_demo_alerts(session: Session) -> int:
    result = session.execute(
        delete(AlertRow).where(AlertRow.message.startswith(DEMO_MARKER))
    )
    return result.rowcount or 0


def main() -> None:
    parser = ArgumentParser(description="Seed or remove Hands-on 7 demo alerts.")
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="delete only alerts marked with the Hands-on 7 demo marker",
    )
    args = parser.parse_args()

    with SessionLocal.begin() as session:
        if args.cleanup:
            deleted = cleanup_demo_alerts(session)
            print(f"Removed {deleted} marked demo alerts.")
            return

        alerts = seed_demo_alerts(session)
        print(f"Demo alert rows: {len(alerts)}")
        for alert in alerts:
            print(f"{alert.id}: {alert.device_id} | {alert.message}")


if __name__ == "__main__":
    main()