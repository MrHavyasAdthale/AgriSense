"""Phase 4 endpoints: plot context, F5 irrigation advice and F7 alerts."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Alert, Plot, Recommendation
from app.services import alerts as alert_rules
from app.services import guardrails
from app.services.irrigation import IrrigationInputs, advise
from app.services.plot_context import build_context
from app.services.weather import refresh_forecast

router = APIRouter(prefix="/api/plots", tags=["advice"])


def _plot(db: Session, plot_id: str) -> Plot:
    plot = db.get(Plot, plot_id)
    if plot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plot not found")
    return plot


@router.get("/{plot_id}/context")
def plot_context(plot_id: str, db: Session = Depends(get_db)) -> dict:
    return build_context(db, _plot(db, plot_id)).as_dict()


@router.get("/{plot_id}/irrigation")
def irrigation_advice(plot_id: str, db: Session = Depends(get_db)) -> dict:
    """F5: Irrigate today / in X days / Skip, with mm, litres and a "Why?" list (G9)."""
    now = datetime.now(timezone.utc)
    ctx = build_context(db, _plot(db, plot_id), now)
    r = ctx.latest
    advice = advise(IrrigationInputs(
        crop=ctx.crop, stage=ctx.stage, soil_moisture=r.soil_moisture if r else None,
        soil_type=ctx.plot.soil_type, irrigation_source=ctx.plot.irrigation_source, area_m2=ctx.area_m2,
        forecast=ctx.forecast.days, today=now.date(), lat=ctx.lat,
        reading_time=r.timestamp.isoformat() if r else None,
    ))
    warnings = guardrails.stale_warnings(r.timestamp if r else None, ctx.lab_test.date if ctx.lab_test else None, now)
    out = {"plot_id": plot_id, "simulated": bool(r and r.mode == "simulated"),
           "weather_source": ctx.forecast.source, **advice, "warnings": warnings,
           "disclaimer": guardrails.disclaimer()}
    # G9: every recommendation is stored with the inputs used, for the "Why?" section
    rec = Recommendation(plot_id=plot_id, type="irrigation", created_at=now,
                         output={k: advice[k] for k in ("action", "label", "days_until", "amount_mm", "gross_mm", "litres")},
                         inputs_used=advice["inputs_used"], explanation="\n".join(advice["why"] + warnings))
    db.add(rec)
    db.commit()
    out["recommendation_id"] = rec.id
    return out


@router.post("/{plot_id}/alerts/check")
def check_alerts(plot_id: str, db: Session = Depends(get_db)) -> dict:
    """F7: runs every rule; new alerts are saved, repeats within the G8 window are suppressed."""
    _plot(db, plot_id)
    return {"plot_id": plot_id, **alert_rules.check_plot(db, plot_id)}


@router.get("/{plot_id}/alerts")
def list_alerts(plot_id: str, limit: int = 50, db: Session = Depends(get_db)) -> list[dict]:
    _plot(db, plot_id)
    rows = db.scalars(select(Alert).where(Alert.plot_id == plot_id).order_by(Alert.created_at.desc()).limit(limit))
    return [{"id": a.id, "type": a.type, "severity": a.severity, "message": a.message, "reason": a.reason,
             "created_at": a.created_at.isoformat(), "acknowledged": a.acknowledged, "simulated": a.simulated}
            for a in rows]


@router.get("/{plot_id}/weather")
def plot_weather(plot_id: str, db: Session = Depends(get_db)) -> dict:
    """F4: current weather and 7-day forecast for the plot; Open-Meteo cached for 1 hour."""
    plot = _plot(db, plot_id)
    ctx = build_context(db, plot)
    status_, error = refresh_forecast(db, ctx.lat, ctx.lon, cache_minutes=60)
    if status_ == "fetched":
        ctx = build_context(db, plot)
    return {"plot_id": plot_id, "fetch": status_, "error": error, **ctx.forecast.as_dict()}


@router.post("/{plot_id}/alerts/{alert_id}/ack")
def acknowledge_alert(plot_id: str, alert_id: int, db: Session = Depends(get_db)) -> dict:
    alert = db.get(Alert, alert_id)
    if alert is None or alert.plot_id != plot_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    alert.acknowledged = True
    db.commit()
    return {"id": alert.id, "acknowledged": True}
