from datetime import datetime, timedelta, timezone

from app.models import Device
from app.services.rules import load_rules


def effective_status(device: Device, now: datetime | None = None) -> str:
    """online if a reading arrived in the configured window, else offline (spec F2).

    A device flagged "check_sensor" keeps that flag while it is still reporting.
    """
    if device.last_seen is None:
        return "unknown"
    now = now or datetime.now(timezone.utc)
    window = timedelta(minutes=load_rules("device_status")["online_window_minutes"])
    if now - device.last_seen > window:
        return "offline"
    return device.status if device.status == "check_sensor" else "online"
