from fastapi import APIRouter, Depends, HTTPException, status
from geoalchemy2.shape import to_shape
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.readings import to_reading_out
from app.db import get_db
from app.models import Plot, SensorReading
from app.schemas import PlotOut, ReadingOut
from app.services.geo import to_geojson

router = APIRouter(prefix="/api/plots", tags=["plots"])


def to_plot_out(plot: Plot) -> PlotOut:
    poly = to_shape(plot.boundary)
    c = poly.centroid
    return PlotOut(
        id=plot.id,
        farm_id=plot.farm_id,
        name=plot.name,
        boundary=to_geojson(poly),
        centroid={"lat": c.y, "lon": c.x},
        area_hectares=plot.area_hectares,
        area_acres=plot.area_acres,
        soil_type=plot.soil_type,
        irrigation_source=plot.irrigation_source,
        current_crop=plot.current_crop,
        color=plot.color,
    )


@router.get("", response_model=list[PlotOut])
def list_plots(farm_id: str | None = None, db: Session = Depends(get_db)) -> list[PlotOut]:
    query = select(Plot).order_by(Plot.id)
    if farm_id:
        query = query.where(Plot.farm_id == farm_id)
    return [to_plot_out(p) for p in db.scalars(query)]


@router.get("/{plot_id}", response_model=PlotOut)
def get_plot(plot_id: str, db: Session = Depends(get_db)) -> PlotOut:
    plot = db.get(Plot, plot_id)
    if plot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plot not found")
    return to_plot_out(plot)


@router.get("/{plot_id}/readings/latest", response_model=ReadingOut | None)
def latest_reading(plot_id: str, db: Session = Depends(get_db)) -> ReadingOut | None:
    """Latest valid reading for the plot (flagged readings are skipped, spec G4)."""
    reading = db.scalars(
        select(SensorReading)
        .where(SensorReading.plot_id == plot_id, SensorReading.quality_flag == "ok")
        .order_by(SensorReading.timestamp.desc())
        .limit(1)
    ).first()
    return to_reading_out(reading) if reading else None


@router.get("/{plot_id}/readings/history")
def reading_history(plot_id: str, hours: int = 48, db: Session = Depends(get_db)) -> dict:
    """F3: hourly averages of valid readings (flagged readings excluded, G4) for charts."""
    if db.get(Plot, plot_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plot not found")
    hours = max(1, min(hours, 24 * 90))
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    bucket = func.date_trunc("hour" if hours <= 24 * 7 else "day", SensorReading.timestamp)
    fields = ["soil_moisture", "soil_temp", "air_temp", "humidity", "ph", "ec"]
    rows = db.execute(
        select(bucket.label("ts"), *[func.avg(getattr(SensorReading, f)).label(f) for f in fields],
               func.bool_or(SensorReading.mode == "simulated").label("simulated"))
        .where(SensorReading.plot_id == plot_id, SensorReading.quality_flag == "ok", SensorReading.timestamp >= since)
        .group_by("ts").order_by("ts")
    ).all()
    return {"plot_id": plot_id, "hours": hours, "bucket": "hour" if hours <= 24 * 7 else "day",
            "points": [{"t": r.ts.isoformat(), "simulated": bool(r.simulated),
                        **{f: None if getattr(r, f) is None else round(float(getattr(r, f)), 2) for f in fields}}
                       for r in rows]}
