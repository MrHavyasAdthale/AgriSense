"""F7 smart alerts: rule checks with thresholds from config (M13) and G8 duplicate suppression."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alert, SensorReading
from app.services.agronomy import crop_params
from app.services.irrigation import moisture_band
from app.services.plot_context import PlotContext
from app.services.rules import load_rules

SEVERITY = {"info": 0, "warning": 1, "critical": 2}


@dataclass
class Candidate:
    type: str
    severity: str
    message: str
    reason: str
    simulated: bool = False

    def as_dict(self) -> dict:
        return {"type": self.type, "severity": self.severity, "message": self.message, "reason": self.reason,
                "simulated": self.simulated}


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def check_rules(ctx: PlotContext, humidity_window: list[SensorReading], now: datetime) -> list[Candidate]:
    rules = load_rules("alerts")
    crop = crop_params(ctx.crop)
    name = ctx.plot.name
    simulated = bool(ctx.latest and ctx.latest.mode == "simulated")
    out: list[Candidate] = []

    # Soil moisture below the crop's refill point -> irrigation
    r = ctx.latest
    if r is not None and r.soil_moisture is not None:
        band = moisture_band(ctx.crop, ctx.plot.soil_type)
        if r.soil_moisture <= band["refill"]:
            critical = r.soil_moisture <= band["wilting_point"] + rules["low_moisture"]["critical_above_wilting"]
            out.append(Candidate(
                "low_moisture", "critical" if critical else "warning",
                f"Soil is dry on {name}. Suggested action: irrigate today (see irrigation advice).",
                f"Soil moisture {r.soil_moisture:.1f}% is at or below the {ctx.crop or 'crop'} refill point "
                f"{band['refill']}% (wilting point {band['wilting_point']}%).", simulated))

    # Max temperature above the crop limit -> heat stress
    heat = rules["heat_stress"]
    temps = [(d.tmax, f"forecast {d.date.isoformat()}") for d in ctx.forecast.days[:heat["lookahead_days"]]
             if d.tmax is not None]
    if r is not None and r.air_temp is not None:
        temps.append((r.air_temp, "latest sensor reading"))
    if temps:
        tmax, where = max(temps, key=lambda t: t[0])
        if tmax > crop["max_temp_c"]:
            critical = tmax >= crop["max_temp_c"] + heat["critical_over_c"]
            out.append(Candidate(
                "heat_stress", "critical" if critical else "warning",
                f"Heat stress risk on {name}. Suggested action: irrigate in the early morning or evening and avoid "
                "spraying in the afternoon.",
                f"Max temperature {tmax:.1f} °C ({where}) is above the {ctx.crop or 'crop'} limit "
                f"{crop['max_temp_c']} °C.", simulated))

    # Heavy rain forecast -> pause irrigation / spraying
    rain = rules["heavy_rain"]
    wet = [d for d in ctx.forecast.days[:rain["lookahead_days"]] if d.rain_mm >= rain["warning_mm"]]
    if wet:
        day = max(wet, key=lambda d: d.rain_mm)
        out.append(Candidate(
            "heavy_rain", "critical" if day.rain_mm >= rain["critical_mm"] else "warning",
            f"Heavy rain expected near {name}. Suggested action: pause irrigation and spraying; clear field drains.",
            f"Forecast {day.rain_mm:.0f} mm on {day.date.isoformat()} (heavy rain threshold {rain['warning_mm']} mm/day).",
            simulated))

    # Humidity above 85% for 48+ hours with mild temperatures -> disease risk
    dz = rules["disease_risk"]
    since = now - timedelta(hours=dz["hours"])
    window = [x for x in humidity_window if _aware(x.timestamp) >= since and x.humidity is not None]
    if window:
        hours_seen = {_aware(x.timestamp).replace(minute=0, second=0, microsecond=0) for x in window}
        humid = all(x.humidity > dz["humidity_above"] for x in window)
        span_h = (now - min(_aware(x.timestamp) for x in window)).total_seconds() / 3600
        temps = [x.air_temp for x in window if x.air_temp is not None]
        mean_t = sum(temps) / len(temps) if temps else None
        lo, hi = dz["mild_temp_c"]
        if (humid and len(hours_seen) >= dz["min_coverage"] * dz["hours"] and span_h >= dz["hours"] * dz["min_coverage"]
                and mean_t is not None and lo <= mean_t <= hi):
            out.append(Candidate(
                "disease_risk", "warning",
                f"Fungal disease risk on {name}. Suggested action: scout leaves for spots today; improve air flow; "
                "prefer preventive organic options (for example Trichoderma or neem) first.",
                f"Humidity stayed above {dz['humidity_above']}% for {dz['hours']} hours "
                f"({len(window)} readings) with mild mean temperature {mean_t:.1f} °C.", simulated))

    # No reading for N hours -> sensor offline
    offline_h = load_rules("device_status")["offline_alert_hours"]
    for d in ctx.devices:
        if d.unit_type != "soil_sensor":
            continue
        if d.last_seen is None or now - _aware(d.last_seen) > timedelta(hours=offline_h):
            seen = _aware(d.last_seen).isoformat() if d.last_seen else "never"
            out.append(Candidate(
                "sensor_offline", "warning",
                f"Soil sensor {d.id} on {name} is offline. Suggested action: check its battery and signal.",
                f"No reading for more than {offline_h} hours (last seen {seen}).", d.mode == "simulated"))
    return out


def humidity_window(db: Session, plot_id: str, now: datetime) -> list[SensorReading]:
    hours = load_rules("alerts")["disease_risk"]["hours"]
    return list(db.scalars(
        select(SensorReading)
        .where(SensorReading.plot_id == plot_id, SensorReading.quality_flag == "ok",
               SensorReading.timestamp >= now - timedelta(hours=hours))
        .order_by(SensorReading.timestamp)
    ))


def save_with_dedupe(db: Session, plot_id: str, candidates: list[Candidate], now: datetime) -> dict:
    """G8: skip an alert type already raised for this plot in the window, unless severity increases."""
    window = timedelta(hours=load_rules("alerts")["dedupe_hours"])
    created, suppressed = [], []
    for c in candidates:
        recent = db.scalars(
            select(Alert).where(Alert.plot_id == plot_id, Alert.type == c.type, Alert.created_at >= now - window)
        ).all()
        worst = max((SEVERITY[a.severity] for a in recent), default=-1)
        if recent and SEVERITY[c.severity] <= worst:
            suppressed.append({**c.as_dict(), "why_suppressed": f"G8: a {c.type} alert with equal or higher severity "
                               f"was already sent in the last {load_rules('alerts')['dedupe_hours']} hours"})
            continue
        alert = Alert(plot_id=plot_id, type=c.type, severity=c.severity, message=c.message, reason=c.reason,
                      created_at=now, simulated=c.simulated)
        db.add(alert)
        db.flush()
        created.append({"id": alert.id, **c.as_dict(), "created_at": now.isoformat()})
    db.commit()
    return {"created": created, "suppressed": suppressed}


def check_plot(db: Session, plot_id: str, now: datetime | None = None) -> dict:
    """Runs every F7 rule for a plot and saves new alerts (G8 applies). Called after each reading."""
    from app.models import Plot
    from app.services.plot_context import build_context

    now = now or datetime.now(timezone.utc)
    plot = db.get(Plot, plot_id)
    if plot is None:
        return {"created": [], "suppressed": []}
    ctx = build_context(db, plot, now)
    return save_with_dedupe(db, plot_id, check_rules(ctx, humidity_window(db, plot_id, now), now), now)


def check_plot_safely(db: Session, plot_id: str) -> None:
    import logging

    try:
        check_plot(db, plot_id)
    except Exception:  # alerts must never break reading ingest
        db.rollback()
        logging.getLogger(__name__).exception("Alert check failed for %s", plot_id)
