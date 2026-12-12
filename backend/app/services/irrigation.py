"""F5 smart irrigation advice: FAO-56 ET0 x Kc, minus forecast rain, against soil moisture thresholds.

Pure function of its inputs so the F5 acceptance ("advice changes when moisture drops or rain is
forecast; reason always shown") is tested without a database.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from app.services.agronomy import Stage, crop_params, irrigation_efficiency, soil_params
from app.services.rules import load_rules
from app.services.weather import DayWeather, hargreaves_et0


@dataclass
class IrrigationInputs:
    crop: str | None
    stage: Stage | None
    soil_moisture: float | None          # volumetric %, latest valid reading
    soil_type: str | None
    irrigation_source: str | None
    area_m2: float
    forecast: list[DayWeather] = field(default_factory=list)
    today: date = field(default_factory=date.today)
    lat: float = 16.5
    reading_time: str | None = None


def moisture_band(crop: str | None, soil_type: str | None) -> dict:
    """Field capacity and refill point (%) for the crop on this soil."""
    p = crop_params(crop)
    soil = soil_params(soil_type)
    if "moisture_band" in p:
        band = p["moisture_band"]
        return {"field_capacity": band["field_capacity"], "refill": band["refill"],
                "wilting_point": soil["wilting_point"], "soil": soil["name"], "basis": "crop band"}
    fc, wp = soil["field_capacity"], soil["wilting_point"]
    refill = fc - p["depletion_fraction"] * (fc - wp)
    return {"field_capacity": fc, "refill": round(refill, 1), "wilting_point": wp, "soil": soil["name"],
            "basis": f"soil {soil['name']}, p={p['depletion_fraction']}"}


def _daily_et0(inputs: IrrigationInputs, rules: dict) -> list[tuple[date, float, str]]:
    days = rules["forecast_days"]
    by_date = {d.date: d for d in inputs.forecast}
    out = []
    for i in range(days):
        day = inputs.today + timedelta(days=i)
        w = by_date.get(day)
        if w and w.et0_mm is not None:
            out.append((day, w.et0_mm, "forecast"))
        elif w and w.tmax is not None and w.tmin is not None:
            out.append((day, hargreaves_et0(w.tmax, w.tmin, inputs.lat, day), "hargreaves"))
        else:
            out.append((day, float(rules["default_et0_mm"]), "default"))
    return out


def _effective_rain(mm: float, rules: dict) -> float:
    return 0.0 if mm < rules["rain_min_mm"] else mm * rules["rain_effectiveness"]


def advise(inputs: IrrigationInputs) -> dict:
    rules = load_rules("irrigation")
    p = crop_params(inputs.crop)
    band = moisture_band(inputs.crop, inputs.soil_type)
    kc = inputs.stage.kc if inputs.stage else p["kc"]["mid"]
    root_mm = p["root_depth_m"] * 1000
    efficiency = irrigation_efficiency(inputs.irrigation_source)
    why: list[str] = []

    if inputs.soil_moisture is None:
        return {"action": "unknown", "label": "No valid soil reading", "days_until": None,
                "amount_mm": 0.0, "gross_mm": 0.0, "litres": 0,
                "why": ["No valid soil moisture reading for this plot, so advice cannot be given (G4)."],
                "inputs_used": {"crop": inputs.crop}, "daily": []}

    def to_mm(pct: float) -> float:
        return pct / 100 * root_mm

    fc_mm, refill_mm = to_mm(band["field_capacity"]), to_mm(band["refill"])
    rain_by_date = {d.date: d.rain_mm for d in inputs.forecast}
    et0 = _daily_et0(inputs, rules)
    daily, water = [], to_mm(inputs.soil_moisture)
    trigger_day = None
    for i, (day, e0, et0_source) in enumerate(et0):
        rain = rain_by_date.get(day, 0.0)
        eff = _effective_rain(rain, rules)
        etc = e0 * kc
        if trigger_day is None and water <= refill_mm:
            trigger_day = i
        daily.append({"date": day.isoformat(), "et0_mm": round(e0, 2), "et0_source": et0_source,
                      "etc_mm": round(etc, 2), "rain_mm": round(rain, 1), "effective_rain_mm": round(eff, 1),
                      "moisture_pct_start": round(water / root_mm * 100, 1)})
        water = min(water + eff - etc, max(fc_mm, water))  # rain refills up to field capacity

    stage_txt = (f"{inputs.stage.name} stage, day {inputs.stage.day}" if inputs.stage else "stage unknown (no sowing date)")
    why.append(f"Soil moisture is {inputs.soil_moisture:.1f}%"
               + (f" (reading at {inputs.reading_time})" if inputs.reading_time else "")
               + f"; refill point is {band['refill']}% and field capacity {band['field_capacity']}% "
               f"({band['basis']}).")
    why.append(f"Crop {inputs.crop or 'unknown'}, {stage_txt}: Kc {kc:.2f}. "
               f"Today ET0 {et0[0][1]:.1f} mm ({et0[0][2]}), so the crop uses about {et0[0][1] * kc:.1f} mm/day.")
    rain_next = sum(rain_by_date.get(d, 0.0) for d, _, _ in et0)
    why.append(f"Forecast rain over the next {len(et0)} days: {rain_next:.0f} mm"
               + ("." if inputs.forecast else " (no cached forecast, assuming none)."))

    def amount(day_index: int) -> float:
        start = daily[day_index]["moisture_pct_start"] / 100 * root_mm
        return max(0.0, fc_mm - start)

    action, days_until, net = "skip", None, 0.0
    if trigger_day == 0:
        need = amount(0)
        soon = rules["rain_skip_days"]
        rain_soon = sum(_effective_rain(rain_by_date.get(inputs.today + timedelta(days=i), 0.0), rules)
                        for i in range(soon))
        if need > 0 and rain_soon >= rules["rain_skip_cover"] * need:
            why.append(f"Moisture is at or below the refill point, but {rain_soon:.0f} mm of effective rain is "
                       f"forecast in the next {soon} days, which covers the {need:.0f} mm needed. Skip and recheck.")
            action, days_until = "skip", None
        else:
            action, days_until, net = "irrigate_today", 0, need
            why.append(f"Moisture is at or below the refill point: refill {need:.0f} mm to field capacity.")
    elif trigger_day is not None:
        action, days_until, net = "irrigate_in_days", trigger_day, amount(trigger_day)
        why.append(f"At the forecast crop water use and rain, moisture reaches the refill point in {trigger_day} "
                   f"day(s); about {net:.0f} mm will be needed then.")
    else:
        why.append(f"Moisture stays above the refill point for the next {len(et0)} days at forecast water use"
                   + (" and rain." if rain_next else "."))

    gross = net / efficiency if net else 0.0
    litres = round(gross * inputs.area_m2)
    if net:
        why.append(f"Irrigation efficiency {efficiency:.0%} ({inputs.irrigation_source or 'unknown source'}): "
                   f"apply {gross:.0f} mm, about {litres:,} litres for {inputs.area_m2:,.0f} m².")
    label = {"irrigate_today": "Irrigate today", "skip": "Skip irrigation",
             "irrigate_in_days": f"Irrigate in {days_until} day{'s' if days_until != 1 else ''}"}[action]
    return {
        "action": action, "label": label, "days_until": days_until,
        "amount_mm": round(net, 1), "gross_mm": round(gross, 1), "litres": litres,
        "why": why,
        "inputs_used": {
            "soil_moisture": inputs.soil_moisture, "reading_time": inputs.reading_time, "crop": inputs.crop,
            "stage": inputs.stage.as_dict() if inputs.stage else None, "kc": round(kc, 3),
            "root_depth_m": p["root_depth_m"], "moisture_band": band, "area_m2": round(inputs.area_m2, 1),
            "irrigation_efficiency": efficiency, "forecast_rain_mm": round(rain_next, 1),
            "et0_today_mm": round(et0[0][1], 2), "et0_source": et0[0][2],
        },
        "daily": daily,
    }
