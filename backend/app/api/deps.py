from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Device
from app.services.security import token_matches


def authenticated_device(
    device_id: str,
    x_device_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Device:
    """Checks the X-Device-Token header against the device's stored token hash."""
    device = db.get(Device, device_id)
    if device is None or not token_matches(x_device_token, device.token_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid device or token")
    return device
