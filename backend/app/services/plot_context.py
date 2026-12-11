"""Phase 4 plot context: everything advice needs about one plot, in one call."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Device, LabSoilTest, Plot, Season, SensorReading
from app.services.agronomy import Stage, crop_id, growth_stage
from app.services.rules import load_rules
from app.services.weather import Forecast, cached_forecast

AGG_FIELDS = ["soil_moisture", "soil_temp", "air_temp", "humidity", "ph", "ec"]


@dataclass
class PlotContext:
    plot: Plot
    lat: float
    lon: float
    area_m2: float
    latest: SensorReading | None
    aggregates: dict
    forecast: Forecast
    season: Season | None
    stage: Stage | None
    seasons: list[Season] = field(default_factory=list)
    lab_test: LabSoilTest | None = None
    devices: list[Device] = field(default_factory=list)

    @property
    def crop(self) -> str | None:
        return self.season.crop if self.season else self.plot.current_crop

    def as_dict(self) -> dict:
        r = self.latest
        return {
            "plot": {"id": self.plot.id, "name": self.plot.name, "area_hectares": self.plot.area_hectares,
                     "area_m2": round(self.area_m2, 1), "soil_type": self.plot.soil_type,
                     "irrigation_source": self.plot.irrigation_source, "centroid": {"lat": self.lat, "lon": self.lon}},
            "crop": {"name": self.crop, "id": crop_id(self.crop),
                     "variety": self.season.variety if self.season else None,
                     "sowing_date": self.season.sowing_date.isoformat() if self.season else None,
                     "stage": self.stage.as_dict() if self.stage else None},
            "latest_reading": None if r is None else {
                "timestamp": r.timestamp.isoformat(), "mode": r.mode, "device_id": r.device_id,
                **{f: getattr(r, f) for f in AGG_FIELDS + ["n", "p", "k"]}},
            "aggregates": self.aggregates,
            "weather": self.forecast.as_dict(),
            "seasons": [{"crop": s.crop, "variety": s.variety, "sowing_date": s.sowing_date.isoformat(),
                         "harvest_date": s.harvest_date.isoformat() if s.harvest_date else None,
                         "yield_kg": s.yield_kg} for s in self.seasons],
            "lab_test": None if self.lab_test is None else {
                "date": self.lab_test.date.isoformat(), "n": self.lab_test.n, "p": self.lab_test.p,
                "k": self.lab_test.k, "organic_carbon": self.lab_test.organic_carbon, "ph": self.lab_test.ph,
                "ec": self.lab_test.ec, "source": self.lab_test.source},
            "devices": [{"id": d.id, "unit_type": d.unit_type, "mode": d.mode, "status": d.status,
                         "battery": d.battery,
                         "last_seen": d.last_seen.isoformat() if d.last_seen else None} for d in self.devices],
        }


def aggregates(db: Session, plot_id: str, since: datetime) -> dict:
    """min / avg / max of valid readings since a time (flagged readings excluded, G4)."""
    cols = []
    for f in AGG_FIELDS:
        c = getattr(SensorReading, f)
        cols += [func.min(c), func.avg(c), func.max(c)]
    row = db.execute(
        select(func.count(SensorReading.id), *cols)
        .where(SensorReading.plot_id == plot_id, SensorReading.quality_flag == "ok", SensorReading.timestamp >= since)
    ).one()
    out = {"readings": row[0]}
    for i, f in enumerate(AGG_FIELDS):
        lo, avg, hi = row[1 + 3 * i: 4 + 3 * i]
        out[f] = None if avg is None else {"min": round(lo, 2), "avg": round(float(avg), 2), "max": round(hi, 2)}
    return out


def build_context(db: Session, plot: Plot, now: datetime | None = None) -> PlotContext:
    now = now or datetime.now(timezone.utc)
    lat, lon, area_m2 = db.execute(
        select(func.ST_Y(func.ST_Centroid(Plot.boundary)), func.ST_X(func.ST_Centroid(Plot.boundary)),
               func.ST_Area(func.Geography(Plot.boundary))).where(Plot.id == plot.id)
    ).one()
    latest = db.scalars(
        select(SensorReading)
        .where(SensorReading.plot_id == plot.id, SensorReading.quality_flag == "ok",
               SensorReading.soil_moisture.is_not(None))
        .order_by(SensorReading.timestamp.desc()).limit(1)
    ).first()
    seasons = list(db.scalars(select(Season).where(Season.plot_id == plot.id).order_by(Season.sowing_date)))
    current = [s for s in seasons if s.harvest_date is None and s.sowing_date <= now.date()]
    season = current[-1] if current else None
    crop = season.crop if season else plot.current_crop
    lab = db.scalars(select(LabSoilTest).where(LabSoilTest.plot_id == plot.id)
                     .order_by(LabSoilTest.date.desc()).limit(1)).first()
    devices = list(db.scalars(select(Device).where(Device.plot_id == plot.id).order_by(Device.id)))
    max_age = load_rules("irrigation")["weather_max_age_hours"]
    return PlotContext(
        plot=plot, lat=float(lat), lon=float(lon), area_m2=float(area_m2), latest=latest,
        aggregates={"last_24h": aggregates(db, plot.id, now - timedelta(hours=24)),
                    "last_7d": aggregates(db, plot.id, now - timedelta(days=7))},
        forecast=cached_forecast(db, float(lat), float(lon), max_age, now, plot_id=plot.id),
        season=season, stage=growth_stage(crop, season.sowing_date if season else None, now.date()),
        seasons=seasons, lab_test=lab, devices=devices,
    )
