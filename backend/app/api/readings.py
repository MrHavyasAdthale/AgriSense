from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Device
from app.schemas import ReadingOut, SensorPayload
from app.services.alerts import check_plot_safely
from app.services.ingest import IngestError, ingest_reading
from app.services.security import token_matches

router = APIRouter(prefix="/api", tags=["readings"])


def to_reading_out(reading) -> ReadingOut:
    out = ReadingOut.model_validate(reading)
    out.simulated = reading.mode == "simulated"
    return out


@router.post("/readings", status_code=status.HTTP_201_CREATED, response_model=ReadingOut)
def post_reading(
    payload: SensorPayload,
    x_device_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> ReadingOut:
    """HTTP fallback for robots that cannot use MQTT. Same payload as spec 3.3."""
    device = db.get(Device, payload.device_id)
    if device is None or not token_matches(x_device_token, device.token_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid device or token")
    try:
        result = ingest_reading(db, payload)
    except IngestError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    out = to_reading_out(result.reading)
    check_plot_safely(db, payload.plot_id)  # F7: alerts follow new readings within seconds
    return out
