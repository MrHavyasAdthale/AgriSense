"""Stores incoming sensor readings from any transport (MQTT or HTTP)."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Device, SensorReading
from app.schemas import SensorPayload
from app.services.validation import find_invalid_fields

READING_FIELDS = (
    "soil_moisture", "soil_temp", "ph", "ec", "air_temp", "humidity", "n", "p", "k",
    "lat", "lon", "depth_cm", "mission_id", "point_id",
)


class IngestError(Exception):
    """The payload cannot be attributed to a registered device and plot."""


@dataclass
class IngestResult:
    reading: SensorReading
    invalid_fields: list[str]


def ingest_reading(db: Session, payload: SensorPayload) -> IngestResult:
    device = db.get(Device, payload.device_id)
    if device is None:
        raise IngestError(f"Unknown device {payload.device_id}")
    # Plot comes from device assignment, never from GPS alone (spec N5).
    if device.plot_id != payload.plot_id:
        raise IngestError(
            f"Device {device.id} is assigned to {device.plot_id}, not {payload.plot_id}"
        )

    values = payload.model_dump(include=set(READING_FIELDS))
    invalid = find_invalid_fields(values)

    reading = SensorReading(
        device_id=device.id,
        plot_id=device.plot_id,
        timestamp=payload.timestamp,
        mode=device.mode,
        quality_flag="invalid" if invalid else "ok",
        invalid_fields=invalid,
        **values,
    )
    db.add(reading)  # append-only: old readings are never overwritten (spec M2)

    device.last_seen = payload.timestamp
    if payload.battery is not None:
        device.battery = payload.battery
    if payload.signal is not None:
        device.signal = payload.signal
    device.status = "check_sensor" if invalid else "online"

    db.commit()
    db.refresh(reading)
    return IngestResult(reading=reading, invalid_fields=invalid)
