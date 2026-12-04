from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
import structlog

from app.auth import get_current_user, require_admin
from app.dependencies import get_device_service
from app.models import (
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummaryResponse,
    DeviceType,
    StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe

router = APIRouter(
    prefix="/devices",
    tags=["devices"],
    dependencies=[Depends(get_current_user)],
)
logger = structlog.get_logger(__name__)


@router.post(
    "",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "The device already exists."}},
)
def create_device(
    payload: DeviceCreate,
    _: None = Depends(require_admin),
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceResponse:
    logger.info("device_registration_requested")
    return service.register(payload)


@router.get("", response_model=list[DeviceResponse])
def list_devices(
    service: DeviceService = Depends(get_device_service, scope="function"),
    status: DeviceStatus | None = None,
    device_type: DeviceType | None = None,
    search: str | None = None,
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
) -> list[DeviceResponse]:
    return service.list(status, device_type, search, limit, offset)


@router.get("/summary", response_model=DeviceSummaryResponse)
def get_device_summary(
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceSummaryResponse:
    return service.get_device_summary()


@router.get("/{device_id}/probe")
async def probe_device(
    device_id: UUID,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> dict[str, str | bool]:
    service.get_device(device_id)
    return await simulate_device_probe(str(device_id))


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found."}},
)
def get_device(
    device_id: UUID,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceResponse:
    return service.get_device(device_id)


@router.patch(
    "/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found."}},
)
def update_device_status(
    device_id: UUID,
    payload: StatusUpdate,
    _: None = Depends(require_admin),
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceResponse:
    return service.update_status(device_id, payload)


