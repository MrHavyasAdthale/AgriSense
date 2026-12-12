"""F8 Demo Control Panel state and F4 weather (Open-Meteo mocked)."""
from datetime import datetime, timedelta, timezone

import httpx

from app.models import DemoState, WeatherCache
from app.services import demo
from app.services.weather import location_key, refresh_forecast


def _clear(db):
    db.query(DemoState).delete()
    db.commit()


def test_scenarios_toggle_and_reset(client, seeded, db):
    _clear(db)
    s = client.post("/api/demo/scenario", json={"scenario": "dry_spell", "plot_id": "PLOT-001"}).json()
    assert s["plots"]["PLOT-001"]["dry_spell"] is True
    client.post("/api/demo/scenario", json={"scenario": "pest_spotted", "plot_id": "PLOT-002"})
    state = client.get("/api/demo/state").json()
    assert state["pest_requests"]["PLOT-002"] == 1 and "heat_wave" in state["available"]
    assert client.post("/api/demo/robots/stop").json()["running"] is False
    after = client.post("/api/demo/reset").json()
    assert after["plots"] == {} and after["running"] is True and after["reset"] is True
    assert client.post("/api/demo/scenario", json={"scenario": "nope"}).status_code == 422


def test_heavy_rain_scenario_flips_irrigation_to_skip(client, seeded, db):
    _clear(db)
    client.post("/api/demo/scenario", json={"scenario": "heavy_rain"})
    body = client.get("/api/plots/PLOT-001/irrigation").json()
    assert body["inputs_used"]["forecast_rain_mm"] >= 135
    assert body["action"] in {"skip", "irrigate_in_days"} and body["action"] != "irrigate_today"
    alerts = client.post("/api/plots/PLOT-001/alerts/check").json()
    created = {a["type"] for a in alerts["created"]} | {a["type"] for a in alerts["suppressed"]}
    assert "heavy_rain" in created
    client.post("/api/demo/reset")


def test_demo_endpoints_can_be_switched_off(client, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    assert client.post("/api/demo/reset").status_code == 403


def test_weather_fetch_caches_and_survives_offline(db):
    lat, lon = 16.51, 80.65
    db.query(WeatherCache).filter(WeatherCache.location_key == location_key(lat, lon)).delete()
    db.commit()
    today = datetime.now(timezone.utc).date()
    calls = []

    def ok(request):
        calls.append(request.url)
        return httpx.Response(200, json={"current": {"temperature_2m": 29.5}, "daily": {
            "time": [(today + timedelta(days=i)).isoformat() for i in range(7)],
            "precipitation_sum": [0] * 7, "et0_fao_evapotranspiration": [4.8] * 7,
            "temperature_2m_max": [32] * 7, "temperature_2m_min": [22] * 7}})

    assert refresh_forecast(db, lat, lon, 60, transport=httpx.MockTransport(ok))[0] == "fetched"
    assert refresh_forecast(db, lat, lon, 60, transport=httpx.MockTransport(ok))[0] == "cached"
    assert len(calls) == 1 and "open-meteo" in str(calls[0])

    def down(request):
        raise httpx.ConnectError("offline")

    later = datetime.now(timezone.utc) + timedelta(hours=2)
    status, err = refresh_forecast(db, lat, lon, 60, now=later, transport=httpx.MockTransport(down))
    assert status == "fetch_failed" and err == "ConnectError"
    assert db.query(WeatherCache).filter(WeatherCache.location_key == location_key(lat, lon)).one().current


def test_weather_endpoint_returns_forecast_shape(client, seeded):
    body = client.get("/api/plots/PLOT-001/weather").json()
    assert {"fetch", "daily", "source", "simulated_rain"} <= set(body)


def test_alert_created_after_reading_ingest(client, seeded, db):
    from app.models import Alert
    db.query(Alert).filter(Alert.plot_id == "PLOT-003").delete()
    db.commit()
    token = seeded["DEV-S003"]["token"]
    r = client.post("/api/readings", headers={"X-Device-Token": token}, json={
        "device_id": "DEV-S003", "plot_id": "PLOT-003", "timestamp": datetime.now(timezone.utc).isoformat(),
        "soil_moisture": 12.0, "air_temp": 30, "humidity": 50})
    assert r.status_code == 201
    assert any(a["type"] == "low_moisture" for a in client.get("/api/plots/PLOT-003/alerts").json())
    assert demo.active({"all": {"x": True}, "plots": {}}, "x", None)


def test_history_and_alert_ack(client, seeded):
    hist = client.get("/api/plots/PLOT-001/readings/history", params={"hours": 24}).json()
    assert hist["bucket"] == "hour" and len(hist["points"]) >= 20 and hist["points"][0]["simulated"] is True
    client.post("/api/plots/PLOT-001/alerts/check")
    alerts = client.get("/api/plots/PLOT-001/alerts").json()
    if alerts:
        r = client.post(f"/api/plots/PLOT-001/alerts/{alerts[0]['id']}/ack").json()
        assert r["acknowledged"] is True
    assert client.post("/api/plots/PLOT-002/alerts/999999/ack").status_code == 404
