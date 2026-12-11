"""Weather from the cache table (spec F4 fills it from Open-Meteo; F8 can inject scenarios).

The cached forecast uses Open-Meteo's daily layout:
    {"daily": {"time": ["2026-12-11", ...], "precipitation_sum": [...], "et0_fao_evapotranspiration": [...],
               "temperature_2m_max": [...], "temperature_2m_min": [...]}}
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import WeatherCache


def location_key(lat: float, lon: float) -> str:
    """Rounded to 2 decimals (about 1 km), so nearby plots share one cached forecast."""
    return f"{lat:.2f},{lon:.2f}"


@dataclass
class DayWeather:
    date: date
    rain_mm: float = 0.0
    et0_mm: float | None = None
    tmax: float | None = None
    tmin: float | None = None


@dataclass
class Forecast:
    days: list[DayWeather] = field(default_factory=list)
    current: dict = field(default_factory=dict)
    fetched_at: datetime | None = None
    source: str = "none"  # cache / stale / none
    simulated_rain: bool = False

    def as_dict(self) -> dict:
        return {
            "source": self.source,
            "simulated_rain": self.simulated_rain,
            "fetched_at": self.fetched_at.isoformat() if self.fetched_at else None,
            "current": self.current,
            "daily": [
                {"date": d.date.isoformat(), "rain_mm": d.rain_mm, "et0_mm": d.et0_mm, "tmax": d.tmax, "tmin": d.tmin}
                for d in self.days
            ],
        }


def _num(values: list, i: int) -> float | None:
    try:
        v = values[i]
    except (IndexError, TypeError):
        return None
    return None if v is None else float(v)


def parse_forecast(raw: dict, today: date) -> list[DayWeather]:
    daily = (raw or {}).get("daily") or {}
    out = []
    for i, day in enumerate(daily.get("time") or []):
        d = date.fromisoformat(str(day)[:10])
        if d < today:
            continue
        out.append(DayWeather(
            date=d,
            rain_mm=_num(daily.get("precipitation_sum"), i) or 0.0,
            et0_mm=_num(daily.get("et0_fao_evapotranspiration"), i),
            tmax=_num(daily.get("temperature_2m_max"), i),
            tmin=_num(daily.get("temperature_2m_min"), i),
        ))
    return out


def cached_forecast(db: Session, lat: float, lon: float, max_age_hours: float, now: datetime | None = None,
                    plot_id: str | None = None) -> Forecast:
    from app.services.demo import rain_overlay

    now = now or datetime.now(timezone.utc)
    row = db.scalars(select(WeatherCache).where(WeatherCache.location_key == location_key(lat, lon))).first()
    if row is None:
        fc = Forecast()
    else:
        fetched = row.fetched_at if row.fetched_at.tzinfo else row.fetched_at.replace(tzinfo=timezone.utc)
        if now - fetched > timedelta(hours=max_age_hours):
            fc = Forecast(fetched_at=fetched, source="stale")
        else:
            fc = Forecast(parse_forecast(row.forecast, now.date()), row.current or {}, fetched, "cache")
    extra = rain_overlay(db, plot_id, now.date())
    if extra:  # F8 "Heavy rain coming": injected rain, marked simulated
        by_date = {d.date: d for d in fc.days}
        for day, mm in extra.items():
            by_date.setdefault(day, DayWeather(day)).rain_mm += mm
        fc.days = sorted(by_date.values(), key=lambda d: d.date)
        fc.simulated_rain = True
    return fc


OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
DAILY = "precipitation_sum,et0_fao_evapotranspiration,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
CURRENT = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code"


def refresh_forecast(db: Session, lat: float, lon: float, cache_minutes: float, now: datetime | None = None,
                     transport=None) -> tuple[str, str | None]:
    """F4: fetch Open-Meteo (no key) unless the cache is fresh. Returns (status, error).

    On failure the old cache stays, so the app shows cached data with its time (F4 acceptance).
    """
    import httpx

    now = now or datetime.now(timezone.utc)
    key = location_key(lat, lon)
    row = db.scalars(select(WeatherCache).where(WeatherCache.location_key == key)).first()
    if row is not None:
        fetched = row.fetched_at if row.fetched_at.tzinfo else row.fetched_at.replace(tzinfo=timezone.utc)
        if now - fetched < timedelta(minutes=cache_minutes):
            return "cached", None
    try:
        with httpx.Client(timeout=10, transport=transport) as client:
            resp = client.get(OPEN_METEO, params={"latitude": round(lat, 2), "longitude": round(lon, 2),
                                                  "daily": DAILY, "current": CURRENT, "forecast_days": 7,
                                                  "timezone": "auto"})
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:  # offline or API down: keep the cache
        return "fetch_failed", type(exc).__name__
    if row is None:
        row = WeatherCache(location_key=key, current={}, forecast={}, fetched_at=now)
        db.add(row)
    row.current = data.get("current") or {}
    row.forecast = {"daily": data.get("daily") or {}}
    row.fetched_at = now
    db.commit()
    return "fetched", None


def hargreaves_et0(tmax: float, tmin: float, lat_deg: float, day: date) -> float:
    """FAO-56 eq. 52 (Hargreaves), used when the forecast has temperatures but no ET0."""
    j = day.timetuple().tm_yday
    phi = math.radians(lat_deg)
    dr = 1 + 0.033 * math.cos(2 * math.pi * j / 365)
    delta = 0.409 * math.sin(2 * math.pi * j / 365 - 1.39)
    ws = math.acos(max(-1.0, min(1.0, -math.tan(phi) * math.tan(delta))))
    ra = 24 * 60 / math.pi * 0.0820 * dr * (
        ws * math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.sin(ws))
    ra_mm = 0.408 * ra
    return max(0.0, 0.0023 * ((tmax + tmin) / 2 + 17.8) * math.sqrt(max(tmax - tmin, 0.0)) * ra_mm)
