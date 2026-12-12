from datetime import datetime, timedelta, timezone

from agrisense_sim.soil_model import Scenario, SoilModel
from agrisense_sim.units import CameraUnit, SoilUnit

T0 = datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc)
VALID = {"soil_moisture": (0, 100), "soil_temp": (-5, 60), "ph": (3, 10), "ec": (0, 10), "humidity": (0, 100)}


def run(model: SoilModel, hours: int):
    return [model.step(T0 + timedelta(hours=h), 1.0) for h in range(hours)]


def clean_model(**kw) -> SoilModel:
    return SoilModel(seed=1, dropout_rate=0, fault_rate=0, **kw)


def test_moisture_falls_over_a_day():
    readings = run(clean_model(base_moisture=40), 24)
    assert readings[-1]["soil_moisture"] < readings[0]["soil_moisture"] - 2


def test_water_raises_moisture():
    model = clean_model(base_moisture=30)
    before = model.step(T0, 1)["soil_moisture"]
    model.add_water(20)
    assert model.step(T0 + timedelta(hours=1), 1)["soil_moisture"] > before + 8


def test_air_temperature_follows_day_night_cycle():
    model = clean_model()
    # 09:30 UTC = 15:00 IST (hot), 21:30 UTC = 03:00 IST (cool)
    afternoon = model.step(datetime(2026, 12, 11, 9, 30, tzinfo=timezone.utc), 0.1)["air_temp"]
    night = model.step(datetime(2026, 12, 11, 21, 30, tzinfo=timezone.utc), 0.1)["air_temp"]
    assert afternoon > night + 8


def test_normal_readings_stay_in_valid_ranges():
    for r in run(clean_model(), 24 * 7):
        for field, (lo, hi) in VALID.items():
            assert lo <= r[field] <= hi, (field, r[field])


def test_ph_and_ec_drift_slowly():
    readings = run(clean_model(base_ph=6.8, base_ec=0.5), 48)
    assert all(abs(r["ph"] - 6.8) < 0.5 for r in readings)
    assert all(abs(r["ec"] - 0.5) < 0.2 for r in readings)


def test_dropouts_and_faults_happen_sometimes():
    readings = run(SoilModel(seed=3, dropout_rate=0.05, fault_rate=0.05), 500)
    assert any(r is None for r in readings)
    faulty = [r for r in readings if r and any(not (lo <= r[f] <= hi) for f, (lo, hi) in VALID.items())]
    assert faulty


def test_scenarios():
    dry = run(clean_model(base_moisture=40, scenario=Scenario(dry_spell=True)), 12)
    normal = run(clean_model(base_moisture=40), 12)
    assert dry[-1]["soil_moisture"] < normal[-1]["soil_moisture"] - 5

    humid = run(clean_model(scenario=Scenario(high_humidity=True)), 12)
    assert all(r["humidity"] >= 84 for r in humid)

    assert all(r is None for r in run(clean_model(scenario=Scenario(offline=True)), 5))

    faulty = run(clean_model(scenario=Scenario(sensor_fault=True)), 5)
    assert all(any(not (lo <= r[f] <= hi) for f, (lo, hi) in VALID.items()) for r in faulty)


class FakeTransport:
    def __init__(self):
        self.sent = []

    def send_soil(self, payload, token):
        self.sent.append((payload, token))
        return True

    def send_image(self, device_id, plot_id, timestamp, image, token):
        self.sent.append((device_id, plot_id, image.name, token))
        return {"id": 1}


def test_soil_unit_payload_matches_spec_format():
    unit = SoilUnit("DEV-001", "PLOT-001", "tok", clean_model())
    transport = FakeTransport()
    payload = unit.tick(transport, T0, 0.25)
    assert set(payload) == {
        "device_id", "plot_id", "timestamp", "soil_moisture", "soil_temp", "ph", "ec",
        "air_temp", "humidity", "battery", "signal",
    }
    assert payload["timestamp"] == "2026-12-11T00:00:00Z"
    assert transport.sent[0][1] == "tok"


def test_camera_unit_picks_from_subfolder(tmp_path):
    (tmp_path / "diseased").mkdir()
    (tmp_path / "healthy").mkdir()
    (tmp_path / "diseased" / "a.png").write_bytes(b"x")
    (tmp_path / "healthy" / "b.jpg").write_bytes(b"x")
    cam = CameraUnit("DEV-C001", "PLOT-001", "tok", tmp_path)
    assert len(cam.images()) == 2
    transport = FakeTransport()
    cam.tick(transport, T0, "diseased")
    assert transport.sent == [("DEV-C001", "PLOT-001", "a.png", "tok")]
