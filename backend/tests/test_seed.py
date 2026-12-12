from sqlalchemy import func, select

from app.models import Device, Plot, Season, SensorReading


def test_seed_creates_demo_farm(seeded, db):
    plots = db.scalars(select(Plot)).all()
    assert len(plots) == 3
    for plot in plots:
        # ~1 to 3 acres each; area is computed by PostGIS, not typed in
        assert 0.5 < plot.area_acres < 5
        assert abs(plot.area_hectares * 2.4710538 - plot.area_acres) < 0.01
    assert db.scalar(select(func.count()).select_from(Season)) >= 6
    devices = db.scalars(select(Device)).all()
    assert all(d.mode == "simulated" for d in devices)
    assert {d.unit_type for d in devices} == {"soil_sensor", "pest_camera", "rover"}
    assert db.scalar(select(func.count()).select_from(SensorReading)) == 3 * 48


def test_seed_is_repeatable(tmp_path, db):
    from scripts.seed import seed

    seed(tmp_path / "a.json")
    tokens = seed(tmp_path / "b.json")
    assert db.scalar(select(func.count()).select_from(Plot)) == 3
    assert len(tokens) == 7
    assert (tmp_path / "b.json").exists()
