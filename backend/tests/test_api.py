from datetime import datetime, timedelta, timezone

from app.services.mqtt_listener import handle_soil_message


def payload(device_id="DEV-S001", plot_id="PLOT-001", **overrides):
    body = {
        "device_id": device_id,
        "plot_id": plot_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "soil_moisture": 32.4,
        "soil_temp": 24.1,
        "ph": 6.8,
        "ec": 0.45,
        "air_temp": 29.3,
        "humidity": 64.0,
        "battery": 87,
        "signal": -71,
    }
    body.update(overrides)
    return body


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["database"] is True
    assert r.json()["mqtt"] == "disabled"


def test_list_plots_returns_geojson_and_area(client, seeded):
    r = client.get("/api/plots")
    assert r.status_code == 200
    plots = r.json()
    assert [p["id"] for p in plots] == ["PLOT-001", "PLOT-002", "PLOT-003"]
    assert plots[0]["boundary"]["type"] == "Polygon"
    assert 16.50 < plots[0]["centroid"]["lat"] < 16.51


def test_http_reading_requires_token(client, seeded):
    r = client.post("/api/readings", json=payload())
    assert r.status_code == 401
    r = client.post("/api/readings", json=payload(), headers={"X-Device-Token": "wrong"})
    assert r.status_code == 401


def test_http_reading_is_stored_and_marked_simulated(client, seeded):
    token = seeded["DEV-S001"]["token"]
    r = client.post("/api/readings", json=payload(), headers={"X-Device-Token": token})
    assert r.status_code == 201
    body = r.json()
    assert body["quality_flag"] == "ok"
    assert body["simulated"] is True

    latest = client.get("/api/plots/PLOT-001/readings/latest").json()
    assert latest["soil_moisture"] == 32.4

    devices = client.get("/api/devices", params={"plot_id": "PLOT-001"}).json()
    soil = next(d for d in devices if d["id"] == "DEV-S001")
    assert soil["status"] == "online"
    assert soil["battery"] == 87


def test_invalid_reading_is_flagged_not_used(client, seeded):
    token = seeded["DEV-S001"]["token"]
    good = client.post("/api/readings", json=payload(soil_moisture=40.0), headers={"X-Device-Token": token})
    assert good.status_code == 201
    later = (datetime.now(timezone.utc) + timedelta(seconds=5)).isoformat()
    bad = client.post(
        "/api/readings",
        json=payload(soil_moisture=150, ph=1.0, timestamp=later),
        headers={"X-Device-Token": token},
    )
    assert bad.status_code == 201
    assert bad.json()["quality_flag"] == "invalid"
    assert set(bad.json()["invalid_fields"]) == {"soil_moisture", "ph"}

    # Latest *valid* reading is still the good one (guardrail G4)
    assert client.get("/api/plots/PLOT-001/readings/latest").json()["soil_moisture"] == 40.0
    devices = client.get("/api/devices", params={"plot_id": "PLOT-001"}).json()
    assert next(d for d in devices if d["id"] == "DEV-S001")["status"] == "check_sensor"


def test_reading_for_wrong_plot_is_rejected(client, seeded):
    token = seeded["DEV-S001"]["token"]
    r = client.post("/api/readings", json=payload(plot_id="PLOT-002"), headers={"X-Device-Token": token})
    assert r.status_code == 422


def test_mqtt_message_is_ingested(client, seeded, db):
    import json

    from sqlalchemy import select

    from app.models import SensorReading

    body = payload(device_id="DEV-S002", plot_id="PLOT-002", soil_moisture=55.5)
    handle_soil_message("agrisense/PLOT-002/DEV-S002/soil", json.dumps(body).encode())
    reading = db.scalars(
        select(SensorReading).where(SensorReading.device_id == "DEV-S002").order_by(SensorReading.id.desc())
    ).first()
    assert reading.soil_moisture == 55.5


def test_mqtt_topic_mismatch_is_ignored(client, seeded, db):
    import json

    from sqlalchemy import func, select

    from app.models import SensorReading

    before = db.scalar(select(func.count()).select_from(SensorReading))
    handle_soil_message("agrisense/PLOT-001/DEV-S002/soil", json.dumps(payload(device_id="DEV-S002", plot_id="PLOT-002")).encode())
    handle_soil_message("agrisense/PLOT-002/DEV-S002/soil", b"not json")
    assert db.scalar(select(func.count()).select_from(SensorReading)) == before


PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360f8cf00000301010018dd8db40000000049454e44ae426082"
)


def test_camera_upload_creates_simulated_observation(client, seeded):
    token = seeded["DEV-C001"]["token"]
    r = client.post(
        "/api/devices/DEV-C001/images",
        data={"plot_id": "PLOT-001", "timestamp": datetime.now(timezone.utc).isoformat()},
        files={"image": ("leaf.png", PNG_1PX, "image/png")},
        headers={"X-Device-Token": token},
    )
    assert r.status_code == 201, r.text
    assert r.json()["source"] == "robot_camera_simulated"
    assert r.json()["predicted_label"] is None  # model arrives in Phase 3


def test_soil_sensor_cannot_upload_images(client, seeded):
    token = seeded["DEV-S001"]["token"]
    r = client.post(
        "/api/devices/DEV-S001/images",
        data={"plot_id": "PLOT-001", "timestamp": datetime.now(timezone.utc).isoformat()},
        files={"image": ("leaf.png", PNG_1PX, "image/png")},
        headers={"X-Device-Token": token},
    )
    assert r.status_code == 403
