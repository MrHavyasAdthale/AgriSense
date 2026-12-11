"""F5 acceptance: advice changes correctly when moisture drops or rain is forecast; reason always shown."""
from datetime import date, timedelta

import pytest

from app.services.agronomy import crop_id, growth_stage, soil_params
from app.services.irrigation import IrrigationInputs, advise, moisture_band
from app.services.weather import DayWeather, hargreaves_et0

TODAY = date(2026, 12, 11)
SOWN = TODAY - timedelta(days=57)  # tomato, mid-season (30 + 40 days -> development until day 70)


def forecast(rain=(), et0=5.0, days=7):
    rain = list(rain) + [0.0] * days
    return [DayWeather(TODAY + timedelta(days=i), rain_mm=rain[i], et0_mm=et0, tmax=32, tmin=22) for i in range(days)]


def inputs(moisture, rain=(), **kw):
    base = dict(crop="Tomato", stage=growth_stage("Tomato", SOWN, TODAY), soil_moisture=moisture,
                soil_type="Black cotton (vertisol)", irrigation_source="Borewell", area_m2=1000.0,
                forecast=forecast(rain), today=TODAY)
    base.update(kw)
    return IrrigationInputs(**base)


def test_crop_and_soil_lookups():
    assert crop_id("Paddy") == "rice"
    assert crop_id("Tomato") == "tomato"
    assert soil_params("Black cotton (vertisol)")["name"] == "black_cotton"
    assert soil_params("Sandy loam")["name"] == "sandy_loam"
    band = moisture_band("Tomato", "Black cotton (vertisol)")
    assert band["refill"] == pytest.approx(42 - 0.4 * (42 - 24))


def test_growth_stage_follows_fao_kc_curve():
    assert growth_stage("Tomato", TODAY, TODAY).name == "initial"
    dev = growth_stage("Tomato", TODAY - timedelta(days=50), TODAY)
    assert dev.name == "development" and 0.6 < dev.kc < 1.15
    assert growth_stage("Tomato", TODAY - timedelta(days=80), TODAY).kc == 1.15
    assert growth_stage("Tomato", None, TODAY) is None


def test_moist_soil_waits_dry_soil_irrigates_today():
    wet = advise(inputs(41.0))
    dry = advise(inputs(33.0))
    assert wet["action"] in {"irrigate_in_days", "skip"}
    assert wet["action"] != "irrigate_today"
    assert dry["action"] == "irrigate_today"
    assert dry["amount_mm"] > 0 and dry["litres"] > 0
    assert abs(dry["litres"] - dry["gross_mm"] * 1000) <= 50  # 1 mm on 1 m² = 1 litre
    assert dry["gross_mm"] > dry["amount_mm"]  # efficiency below 100%
    for a in (wet, dry):
        assert a["why"] and all(isinstance(line, str) and line for line in a["why"])


def test_moisture_drop_brings_irrigation_closer():
    days = [advise(inputs(m))["days_until"] for m in (41.5, 39.0, 36.5)]
    assert days[0] is None or days[0] > days[1]
    assert days[1] > days[2] >= 1
    assert advise(inputs(34.0))["days_until"] == 0


def test_rain_forecast_turns_irrigation_into_skip():
    dry_no_rain = advise(inputs(33.0))
    dry_rain = advise(inputs(33.0, rain=[5, 70]))
    assert dry_no_rain["action"] == "irrigate_today"
    assert dry_rain["action"] == "skip"
    assert any("rain" in line for line in dry_rain["why"])


def test_rain_later_in_the_week_delays_irrigation():
    no_rain = advise(inputs(37.0))
    with_rain = advise(inputs(37.0, rain=[0, 0, 30, 0, 30]))
    assert no_rain["action"] == "irrigate_in_days"
    assert with_rain["days_until"] is None or with_rain["days_until"] > no_rain["days_until"]


def test_no_forecast_uses_default_et0_and_says_so():
    a = advise(inputs(37.0, forecast=[]))
    assert a["inputs_used"]["et0_source"] == "default"
    assert any("no cached forecast" in line for line in a["why"])


def test_missing_reading_gives_no_advice_but_a_reason():
    a = advise(inputs(None))
    assert a["action"] == "unknown" and a["why"]


def test_paddy_uses_its_own_moisture_band():
    band = moisture_band("Paddy", "Red loam")
    assert band["refill"] == 40 and band["field_capacity"] == 55


def test_hargreaves_is_plausible_for_south_india():
    assert 3.0 < hargreaves_et0(32, 22, 16.5, TODAY) < 6.5
