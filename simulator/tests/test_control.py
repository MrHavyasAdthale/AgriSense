import random

from agrisense_sim.control import CameraControl, SoilControl, is_on
from agrisense_sim.soil_model import SoilModel
from agrisense_sim.units import SoilUnit


def unit(plot="PLOT-001"):
    return SoilUnit("DEV-S001", plot, "t", SoilModel(base_moisture=35, seed=1), rng=random.Random(1))


def test_flags_apply_per_plot_and_all():
    u1, u2 = unit("PLOT-001"), unit("PLOT-002")
    ctl = SoilControl()
    state = {"version": 1, "running": True, "all": {"heat_wave": True}, "plots": {"PLOT-001": {"dry_spell": True}}}
    assert ctl.apply(state, [u1, u2]) is True
    assert u1.model.scenario.dry_spell and u1.model.scenario.heat_wave
    assert not u2.model.scenario.dry_spell and u2.model.scenario.heat_wave
    assert is_on(state, "dry_spell", "PLOT-001")


def test_stop_and_reset():
    u = unit()
    ctl = SoilControl()
    ctl.apply({"version": 1, "all": {"robot_offline": True}, "plots": {}}, [u])
    assert u.model.scenario.offline
    u.model.moisture = 5
    assert ctl.apply({"version": 2, "running": False, "reset": True, "all": {}, "plots": {}}, [u]) is False
    assert u.model.moisture == 35 and not u.model.scenario.offline


def test_dry_spell_dries_faster():
    from datetime import datetime, timezone
    a, b = SoilModel(base_moisture=35, seed=2, dropout_rate=0, fault_rate=0), SoilModel(base_moisture=35, seed=2, dropout_rate=0, fault_rate=0)
    b.scenario.dry_spell = True
    t = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)
    for _ in range(10):
        a.step(t, 0.5)
        b.step(t, 0.5)
    assert b.moisture < a.moisture - 3


def test_pest_requests_trigger_once():
    cam = CameraControl()
    assert cam.pending({"pest_requests": {"PLOT-001": 2}}, "PLOT-001") is False  # presses before start ignored
    cam.mark({"pest_requests": {"PLOT-001": 2}})
    state = {"pest_requests": {"PLOT-001": 3}}
    assert cam.pending(state, "PLOT-001") and not cam.pending(state, "PLOT-002")
    cam.mark(state)
    assert not cam.pending(state, "PLOT-001")
    assert cam.pending({"pest_requests": {"PLOT-001": 3, "all": 1}}, "PLOT-002")
