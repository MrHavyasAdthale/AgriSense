"""F7 acceptance: alerts trigger when conditions are met, duplicates are suppressed (G8), each has a reason."""
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from app.models import Alert, SensorReading, WeatherCache
from app.services.alerts import check_rules
from app.services.weather import DayWeather, Forecast, location_key

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)


def reading(hours_ago=0, **kw):
    base = dict(timestamp=NOW - timedelta(hours=hours_ago), soil_moisture=40.0, air_temp=28.0, humidity=60.0,
                mode="simulated")
    base.update(kw)
    return SimpleNamespace(**base)


def ctx(latest=None, days=(), devices=()):
    plot = SimpleNamespace(name="North Field", soil_type="Black cotton (vertisol)")
    return SimpleNamespace(plot=plot, crop="Tomato", latest=latest, forecast=Forecast(list(days)),
                           devices=list(devices))


def types(cands):
    return {c.type: c for c in cands}


def test_quiet_conditions_raise_nothing():
    assert check_rules(ctx(reading()), [], NOW) == []


def test_low_moisture_heat_and_heavy_rain():
    days = [DayWeather(date(2026, 12, 11), rain_mm=0, tmax=37), DayWeather(date(2026, 12, 12), rain_mm=80, tmax=30)]
    got = types(check_rules(ctx(reading(soil_moisture=30.0), days), [], NOW))
    assert got["low_moisture"].severity == "warning"
    assert got["heat_stress"].severity == "warning"
    assert got["heavy_rain"].severity == "warning"
    assert all(c.reason and "Suggested action" in c.message for c in got.values())
    assert got["low_moisture"].simulated is True


def test_severity_escalates():
    days = [DayWeather(date(2026, 12, 11), rain_mm=130, tmax=41)]
    got = types(check_rules(ctx(reading(soil_moisture=25.0), days), [], NOW))
    assert got["low_moisture"].severity == "critical"
    assert got["heat_stress"].severity == "critical"
    assert got["heavy_rain"].severity == "critical"


def test_disease_risk_needs_48_humid_hours_with_mild_temps():
    humid = [reading(h, humidity=90.0, air_temp=24.0) for h in range(48, -1, -1)]
    assert "disease_risk" in types(check_rules(ctx(reading()), humid, NOW))
    short = humid[-24:]
    assert "disease_risk" not in types(check_rules(ctx(reading()), short, NOW))
    one_dry = humid[:10] + [reading(38, humidity=70.0, air_temp=24.0)] + humid[11:]
    assert "disease_risk" not in types(check_rules(ctx(reading()), one_dry, NOW))
    hot = [reading(h, humidity=90.0, air_temp=34.0) for h in range(48, -1, -1)]
    assert "disease_risk" not in types(check_rules(ctx(reading()), hot, NOW))


def test_sensor_offline_after_6_hours():
    fresh = SimpleNamespace(id="DEV-S001", unit_type="soil_sensor", mode="simulated", last_seen=NOW - timedelta(hours=1))
    stale = SimpleNamespace(id="DEV-S002", unit_type="soil_sensor", mode="simulated", last_seen=NOW - timedelta(hours=7))
    camera = SimpleNamespace(id="DEV-C001", unit_type="pest_camera", mode="simulated", last_seen=None)
    got = check_rules(ctx(reading(), devices=[fresh, stale, camera]), [], NOW)
    assert [c.type for c in got] == ["sensor_offline"]
    assert "DEV-S002" in got[0].message


def test_alert_api_dedupes_within_12h_unless_severity_rises(client, seeded, db):
    db.query(Alert).filter(Alert.plot_id == "PLOT-001").delete()
    now = datetime.now(timezone.utc)
    db.add(SensorReading(device_id="DEV-S001", plot_id="PLOT-001", timestamp=now, received_at=now, mode="simulated",
                         soil_moisture=31.0, air_temp=28.0, humidity=60.0, quality_flag="ok", invalid_fields=[]))
    db.commit()

    first = client.post("/api/plots/PLOT-001/alerts/check").json()
    assert "low_moisture" in {a["type"] for a in first["created"]}
    again = client.post("/api/plots/PLOT-001/alerts/check").json()
    assert "low_moisture" not in {a["type"] for a in again["created"]}
    assert "low_moisture" in {a["type"] for a in again["suppressed"]}

    db.add(SensorReading(device_id="DEV-S001", plot_id="PLOT-001", timestamp=now + timedelta(seconds=1),
                         received_at=now, mode="simulated", soil_moisture=25.0, air_temp=28.0, humidity=60.0,
                         quality_flag="ok", invalid_fields=[]))
    db.commit()
    worse = client.post("/api/plots/PLOT-001/alerts/check").json()
    low = [a for a in worse["created"] if a["type"] == "low_moisture"]
    assert low and low[0]["severity"] == "critical"

    listed = client.get("/api/plots/PLOT-001/alerts").json()
    assert all(a["reason"] for a in listed)
    assert sum(a["type"] == "low_moisture" for a in listed) == 2


def test_context_and_irrigation_endpoints(client, seeded, db):
    plot = client.get("/api/plots/PLOT-001").json()
    key = location_key(plot["centroid"]["lat"], plot["centroid"]["lon"])
    db.query(WeatherCache).filter(WeatherCache.location_key == key).delete()
    db.commit()

    ctx_body = client.get("/api/plots/PLOT-001/context").json()
    assert ctx_body["crop"]["id"] == "tomato"
    assert ctx_body["crop"]["stage"]["name"] in {"initial", "development", "mid", "late", "harvest_due"}
    assert ctx_body["aggregates"]["last_24h"]["readings"] > 0
    assert ctx_body["latest_reading"]["soil_moisture"] is not None
    assert 7000 < ctx_body["plot"]["area_m2"] < 13000
    assert ctx_body["weather"]["source"] == "none"
    assert ctx_body["lab_test"] is not None and len(ctx_body["seasons"]) == 3

    before = client.get("/api/plots/PLOT-001/irrigation").json()
    assert before["why"] and before["label"]

    today = datetime.now(timezone.utc).date()
    db.add(WeatherCache(location_key=key, current={}, fetched_at=datetime.now(timezone.utc), forecast={"daily": {
        "time": [(today + timedelta(days=i)).isoformat() for i in range(7)],
        "precipitation_sum": [0, 90, 40, 0, 0, 0, 0],
        "et0_fao_evapotranspiration": [4.5] * 7,
        "temperature_2m_max": [31] * 7, "temperature_2m_min": [22] * 7}}))
    db.commit()
    after = client.get("/api/plots/PLOT-001/irrigation").json()
    assert after["weather_source"] == "cache"
    assert after["inputs_used"]["forecast_rain_mm"] == 130
    assert after["action"] == "skip"
    assert any("rain" in line for line in after["why"])
    db.query(WeatherCache).filter(WeatherCache.location_key == key).delete()
    db.commit()
