import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import authenticated_device
from app.config import get_settings
from app.db import get_db
from app.models import Device, Observation
from app.schemas import DeviceOut, ObservationOut
from app.services.device_status import effective_status

router = APIRouter(prefix="/api/devices", tags=["devices"])

ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def to_device_out(device: Device) -> DeviceOut:
    out = DeviceOut.model_validate(device)
    out.status = effective_status(device)
    return out


@router.get("", response_model=list[DeviceOut])
def list_devices(plot_id: str | None = None, db: Session = Depends(get_db)) -> list[DeviceOut]:
    query = select(Device).order_by(Device.id)
    if plot_id:
        query = query.where(Device.plot_id == plot_id)
    return [to_device_out(d) for d in db.scalars(query)]


@router.post(
    "/{device_id}/images",
    status_code=status.HTTP_201_CREATED,
    response_model=ObservationOut,
)
async def upload_image(
    plot_id: str = Form(...),
    timestamp: datetime = Form(...),
    image: UploadFile = File(...),
    device: Device = Depends(authenticated_device),
    db: Session = Depends(get_db),
) -> ObservationOut:
    """Pest camera upload, same endpoint for simulated and real robots (spec 3.7).

    Phase 0 stores the image and creates an Observation. The disease model (F6,
    Phase 3) will fill in the prediction.
    """
    if device.unit_type not in {"pest_camera", "rover"}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Device has no camera")
    if plot_id != device.plot_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Device is not assigned to this plot")
    ext = ALLOWED_IMAGE_TYPES.get(image.content_type or "")
    if ext is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only JPEG or PNG images")
    data = await image.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Image larger than 5 MB")

    upload_dir = get_settings().upload_dir / device.plot_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    (upload_dir / filename).write_bytes(data)

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    source = "robot_camera_simulated" if device.mode == "simulated" else "robot_camera"
    obs = Observation(
        plot_id=device.plot_id,
        device_id=device.id,
        source=source,
        image_path=f"{device.plot_id}/{filename}",
        timestamp=timestamp,
    )
    db.add(obs)
    device.last_seen = timestamp
    if device.status != "check_sensor":
        device.status = "online"
    db.commit()
    db.refresh(obs)
    return ObservationOut.model_validate(obs)
