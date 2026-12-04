from datetime import timezone
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import (
    AlertResponse,
    DeviceAlertCount,
    DeviceAnalyticsResponse,
    DeviceResponse,
    DeviceStatus,
    DeviceTypeAnalytics,
    LatestDeviceAlert,
)

DEVICE_TYPES = ("router", "switch", "server")


class SQLAlchemyDeviceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _to_device(row: DeviceRow) -> DeviceResponse:
        return DeviceResponse(
            device_id=row.device_id,
            name=row.name,
            device_type=row.device_type,
            ip_address=row.ip_address,
            status=row.status,
        )

    @staticmethod
    def _to_alert(row: AlertRow) -> AlertResponse:
        timestamp = row.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return AlertResponse(
            device_id=row.device_id,
            message=row.message,
            timestamp=timestamp,
        )

    def add_device(self, device: DeviceResponse) -> DeviceResponse:
        row = DeviceRow(
            device_id=device.device_id,
            name=device.name,
            device_type=device.device_type,
            ip_address=device.ip_address,
            status=device.status,
        )
        self.session.add(row)
        return self._to_device(row)

    def list_devices(self) -> list[DeviceResponse]:
        rows = self.session.scalars(select(DeviceRow)).all()
        return [self._to_device(row) for row in rows]

    def get_device(self, device_id: UUID) -> DeviceResponse | None:
        row = self.session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        return self._to_device(row) if row is not None else None

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None:
        row = self.session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        if row is None:
            return None

        row.status = status
        return self._to_device(row)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        row = AlertRow(
            device_id=alert.device_id,
            message=alert.message,
            timestamp=alert.timestamp,
        )
        self.session.add(row)
        return self._to_alert(row)

    def list_alerts(self, device_id: UUID | None = None) -> list[AlertResponse]:
        statement = select(AlertRow).order_by(AlertRow.id)
        if device_id is not None:
            statement = statement.where(AlertRow.device_id == device_id)
        rows = self.session.scalars(statement).all()
        return [self._to_alert(row) for row in rows]

    def get_analytics(self) -> DeviceAnalyticsResponse:
        total_devices = self.session.scalar(
            select(func.count()).select_from(DeviceRow)
        ) or 0
        grouped_statuses = self.session.execute(
            select(
                DeviceRow.device_type,
                DeviceRow.status,
                func.count(DeviceRow.device_id),
            )
            .where(
                and_(
                    DeviceRow.device_type.in_(DEVICE_TYPES),
                    or_(
                        DeviceRow.status == "online",
                        DeviceRow.status == "offline",
                    ),
                )
            )
            .group_by(DeviceRow.device_type, DeviceRow.status)
        ).all()

        counts = {
            device_type: {"online": 0, "offline": 0}
            for device_type in DEVICE_TYPES
        }
        for device_type, status, count in grouped_statuses:
            counts[device_type][status] = count

        device_type_breakdown = [
            DeviceTypeAnalytics(
                device_type=device_type,
                total_count=counts[device_type]["online"]
                + counts[device_type]["offline"],
                online_count=counts[device_type]["online"],
                offline_count=counts[device_type]["offline"],
            )
            for device_type in DEVICE_TYPES
        ]

        alert_count_rows = self.session.execute(
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                func.count(AlertRow.id).label("alert_count"),
            )
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .order_by(DeviceRow.name, DeviceRow.device_id)
        ).all()
        alert_counts_by_device = [
            DeviceAlertCount(
                device_id=device_id,
                device_name=device_name,
                alert_count=alert_count,
            )
            for device_id, device_name, alert_count in alert_count_rows
        ]

        repeated_rows = self.session.execute(
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                func.count(AlertRow.id).label("alert_count"),
            )
            .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .having(func.count(AlertRow.id) > 1)
            .order_by(func.count(AlertRow.id).desc(), DeviceRow.name)
        ).all()
        repeated_alert_devices = [
            DeviceAlertCount(
                device_id=device_id,
                device_name=device_name,
                alert_count=alert_count,
            )
            for device_id, device_name, alert_count in repeated_rows
        ]

        ranked_alerts = (
            select(
                AlertRow.id.label("alert_id"),
                func.row_number()
                .over(
                    partition_by=AlertRow.device_id,
                    order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
                )
                .label("alert_rank"),
            )
            .subquery()
        )
        latest_rows = self.session.execute(
            select(
                AlertRow.id,
                AlertRow.device_id,
                DeviceRow.name,
                AlertRow.message,
                AlertRow.timestamp,
            )
            .join(ranked_alerts, ranked_alerts.c.alert_id == AlertRow.id)
            .outerjoin(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
            .where(ranked_alerts.c.alert_rank == 1)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        ).all()
        latest_alerts = []
        for alert_id, device_id, device_name, message, timestamp in latest_rows:
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            latest_alerts.append(
                LatestDeviceAlert(
                    alert_id=alert_id,
                    device_id=device_id,
                    device_name=device_name,
                    message=message,
                    timestamp=timestamp,
                )
            )

        total_alerts = self.session.scalar(
            select(func.count()).select_from(AlertRow)
        ) or 0
        return DeviceAnalyticsResponse(
            total_devices=total_devices,
            online_count=sum(item.online_count for item in device_type_breakdown),
            offline_count=sum(item.offline_count for item in device_type_breakdown),
            device_type_breakdown=device_type_breakdown,
            total_alerts=total_alerts,
            alert_counts_by_device=alert_counts_by_device,
            repeated_alert_devices=repeated_alert_devices,
            latest_alerts=latest_alerts,
        )

    def delete_device(self, device_id: UUID) -> DeviceResponse | None:
        row = self.session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        if row is None:
            return None

        device = self._to_device(row)
        self.session.delete(row)
        return device