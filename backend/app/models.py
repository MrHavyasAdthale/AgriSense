"""Database models for every entity in spec section 3.1.

All transactional data lives in PostgreSQL + PostGIS (spec 3.6). Every
reading, alert, recommendation and record links to a plot (spec M1).
Sensor readings are append-only time series (spec M2).
"""
from datetime import date, datetime, timezone

from geoalchemy2 import Geometry
from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --- People and land -------------------------------------------------------


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    preferred_language: Mapped[str] = mapped_column(String(8), default="en")
    role: Mapped[str] = mapped_column(String(16), default="farmer")  # farmer / agronomist / admin

    farms: Mapped[list["Farm"]] = relationship(back_populates="user")


class Farm(Base):
    __tablename__ = "farms"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    village: Mapped[str | None] = mapped_column(String(120))
    district: Mapped[str | None] = mapped_column(String(120))

    user: Mapped[User] = relationship(back_populates="farms")
    plots: Mapped[list["Plot"]] = relationship(back_populates="farm", cascade="all, delete-orphan")


class Plot(Base):
    __tablename__ = "plots"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    boundary = mapped_column(Geometry("POLYGON", srid=4326), nullable=False)
    area_hectares: Mapped[float] = mapped_column(Float)
    area_acres: Mapped[float] = mapped_column(Float)
    soil_type: Mapped[str | None] = mapped_column(String(40))
    irrigation_source: Mapped[str | None] = mapped_column(String(40))
    current_crop: Mapped[str | None] = mapped_column(String(60))
    color: Mapped[str] = mapped_column(String(9), default="#4CAF50")

    farm: Mapped[Farm] = relationship(back_populates="plots")
    devices: Mapped[list["Device"]] = relationship(back_populates="plot")


# --- Field robot (simulated or real) --------------------------------------


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    mode: Mapped[str] = mapped_column(String(10), default="simulated")  # simulated / real
    unit_type: Mapped[str] = mapped_column(String(16))  # soil_sensor / pest_camera / rover
    status: Mapped[str] = mapped_column(String(16), default="unknown")  # online / offline / check_sensor / unknown
    battery: Mapped[int | None] = mapped_column(Integer)
    signal: Mapped[int | None] = mapped_column(Integer)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token_hash: Mapped[str] = mapped_column(String(64))  # sha256 of the device token

    plot: Mapped[Plot] = relationship(back_populates="devices")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (Index("ix_readings_plot_time", "plot_id", "timestamp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    mode: Mapped[str] = mapped_column(String(10))  # copied from device: simulated / real

    soil_moisture: Mapped[float | None] = mapped_column(Float)
    soil_temp: Mapped[float | None] = mapped_column(Float)
    ph: Mapped[float | None] = mapped_column(Float)
    ec: Mapped[float | None] = mapped_column(Float)
    air_temp: Mapped[float | None] = mapped_column(Float)
    humidity: Mapped[float | None] = mapped_column(Float)
    n: Mapped[float | None] = mapped_column(Float)
    p: Mapped[float | None] = mapped_column(Float)
    k: Mapped[float | None] = mapped_column(Float)

    quality_flag: Mapped[str] = mapped_column(String(10), default="ok")  # ok / invalid
    invalid_fields: Mapped[list[str]] = mapped_column(JSON, default=list)

    # Rover readings only
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    depth_cm: Mapped[float | None] = mapped_column(Float)
    mission_id: Mapped[str | None] = mapped_column(ForeignKey("rover_missions.id", ondelete="SET NULL"))
    point_id: Mapped[int | None] = mapped_column(Integer)


class RoverMission(Base):
    __tablename__ = "rover_missions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(12), default="planned")
    sampling_pattern: Mapped[str] = mapped_column(String(10), default="zigzag")  # grid / zigzag
    point_spacing_m: Mapped[float] = mapped_column(Float, default=15.0)
    planned_route = mapped_column(Geometry("LINESTRING", srid=4326), nullable=True)
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    distance_m: Mapped[float] = mapped_column(Float, default=0.0)
    battery_start: Mapped[int | None] = mapped_column(Integer)
    battery_end: Mapped[int | None] = mapped_column(Integer)


class SamplePoint(Base):
    __tablename__ = "sample_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[str] = mapped_column(ForeignKey("rover_missions.id", ondelete="CASCADE"))
    point_number: Mapped[int] = mapped_column(Integer)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending / sampled / skipped
    skip_reason: Mapped[str | None] = mapped_column(String(120))


class RoverPosition(Base):
    __tablename__ = "rover_positions"
    __table_args__ = (Index("ix_rover_pos_mission_time", "mission_id", "timestamp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    mission_id: Mapped[str | None] = mapped_column(ForeignKey("rover_missions.id", ondelete="CASCADE"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    heading: Mapped[float | None] = mapped_column(Float)
    speed: Mapped[float | None] = mapped_column(Float)
    battery: Mapped[int | None] = mapped_column(Integer)


# --- Agronomy records -----------------------------------------------------


class LabSoilTest(Base):
    __tablename__ = "lab_soil_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)
    n: Mapped[float | None] = mapped_column(Float)
    p: Mapped[float | None] = mapped_column(Float)
    k: Mapped[float | None] = mapped_column(Float)
    organic_carbon: Mapped[float | None] = mapped_column(Float)
    ph: Mapped[float | None] = mapped_column(Float)
    ec: Mapped[float | None] = mapped_column(Float)
    micronutrients: Mapped[dict] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String(20), default="manual")  # manual / soil_health_card


class Season(Base):
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    crop: Mapped[str] = mapped_column(String(60))
    variety: Mapped[str | None] = mapped_column(String(60))
    sowing_date: Mapped[date] = mapped_column(Date)
    harvest_date: Mapped[date | None] = mapped_column(Date)
    yield_kg: Mapped[float | None] = mapped_column(Float)
    total_cost: Mapped[float | None] = mapped_column(Float)
    sale_price: Mapped[float | None] = mapped_column(Float)


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    device_id: Mapped[str | None] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"))
    source: Mapped[str] = mapped_column(String(30))  # phone / robot_camera_simulated / robot_camera
    image_path: Mapped[str] = mapped_column(String(255))
    predicted_label: Mapped[str | None] = mapped_column(String(120))  # filled by the F6 model
    confidence: Mapped[float | None] = mapped_column(Float)
    top_predictions: Mapped[list] = mapped_column(JSON, default=list)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    verified: Mapped[bool] = mapped_column(Boolean, default=False)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(10))  # info / warning / critical
    message: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(30))  # irrigation / fertilizer / crop / rotation
    output: Mapped[dict] = mapped_column(JSON)
    inputs_used: Mapped[dict] = mapped_column(JSON)
    explanation: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WeatherCache(Base):
    __tablename__ = "weather_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    location_key: Mapped[str] = mapped_column(String(40), unique=True)  # rounded "lat,lon"
    current: Mapped[dict] = mapped_column(JSON)
    forecast: Mapped[dict] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MarketPrice(Base):
    __tablename__ = "market_prices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    commodity: Mapped[str] = mapped_column(String(60))
    market: Mapped[str] = mapped_column(String(120))
    date: Mapped[date] = mapped_column(Date)
    min_price: Mapped[float] = mapped_column(Float)
    max_price: Mapped[float] = mapped_column(Float)
    modal_price: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(20), default="agmarknet")  # agmarknet / mock


class ExpenseEntry(Base):
    __tablename__ = "expense_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    season_id: Mapped[int | None] = mapped_column(ForeignKey("seasons.id", ondelete="SET NULL"))
    category: Mapped[str] = mapped_column(String(30))
    amount: Mapped[float] = mapped_column(Float)
    date: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)


__all__ = [
    "User", "Farm", "Plot", "Device", "SensorReading", "RoverMission", "SamplePoint",
    "RoverPosition", "LabSoilTest", "Season", "Observation", "Alert", "Recommendation",
    "WeatherCache", "MarketPrice", "ExpenseEntry",
]


# --- Phase 5: generated answers (Groq free tier) ----------------------------------


class AnswerCache(Base):
    """Answers cached by (question, crop, language) so repeat questions cost no tokens."""

    __tablename__ = "answer_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)  # sha256 of normalized question|crop|language
    question: Mapped[str] = mapped_column(Text)
    crop: Mapped[str | None] = mapped_column(String(60))
    language: Mapped[str] = mapped_column(String(8))
    response: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LlmUsage(Base):
    """One row per Groq call (or skipped call), to stay within the free daily token limit."""

    __tablename__ = "llm_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    model: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20))  # ok / rejected_no_source / rate_limited / truncated / error / no_key / budget
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    question_key: Mapped[str | None] = mapped_column(String(64))


class DemoState(Base):
    """Demo Control Panel (F8) state, read by the simulators and the weather overlay."""

    __tablename__ = "demo_state"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
