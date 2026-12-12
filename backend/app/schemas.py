"""API request/response shapes."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SensorPayload(BaseModel):
    """Sensor payload, identical for the simulator and real hardware (spec 3.3).

    Values are deliberately not range-checked here: out-of-range readings must be
    stored and flagged (spec M5, G4), not rejected.
    """

    model_config = ConfigDict(extra="ignore")

    device_id: str
    plot_id: str
    timestamp: datetime
    soil_moisture: float | None = None
    soil_temp: float | None = None
    ph: float | None = None
    ec: float | None = None
    air_temp: float | None = None
    humidity: float | None = None
    n: float | None = None
    p: float | None = None
    k: float | None = None
    battery: int | None = None
    signal: int | None = None
    # Rover-only fields
    lat: float | None = None
    lon: float | None = None
    depth_cm: float | None = None
    mission_id: str | None = None
    point_id: int | None = None


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    plot_id: str
    timestamp: datetime
    mode: str
    soil_moisture: float | None
    soil_temp: float | None
    ph: float | None
    ec: float | None
    air_temp: float | None
    humidity: float | None
    quality_flag: str
    invalid_fields: list[str]
    simulated: bool = False


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    plot_id: str
    mode: str
    unit_type: str
    status: str
    battery: int | None
    signal: int | None
    last_seen: datetime | None


class PlotOut(BaseModel):
    id: str
    farm_id: str
    name: str
    boundary: dict = Field(description="GeoJSON polygon, [lon, lat] order")
    centroid: dict = Field(description="{lat, lon}")
    area_hectares: float
    area_acres: float
    soil_type: str | None
    irrigation_source: str | None
    current_crop: str | None
    color: str


class ObservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plot_id: str
    device_id: str | None
    source: str
    image_path: str
    predicted_label: str | None
    confidence: float | None
    timestamp: datetime
