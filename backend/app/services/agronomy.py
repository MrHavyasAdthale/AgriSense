"""Crop, soil and growth-stage lookups from backend/config/crops.yaml (spec M13)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.services.rules import load_rules

STAGES = ["initial", "development", "mid", "late"]


def _key(name: str | None) -> str:
    return " ".join((name or "").lower().replace("_", " ").split())


def crop_id(name: str | None) -> str | None:
    """Plot / season crop name -> crop id used in config and knowledge metadata ("Paddy" -> "rice")."""
    if not name:
        return None
    wanted = _key(name)
    for cid, spec in load_rules("crops")["crops"].items():
        if wanted == _key(cid) or wanted in {_key(a) for a in spec.get("aliases", [])}:
            return cid
    return wanted.replace(" ", "_")


def crop_params(name: str | None) -> dict:
    rules = load_rules("crops")
    params = dict(rules["default"])
    params.update(rules["crops"].get(crop_id(name) or "", {}))
    params["id"] = crop_id(name)
    params["known"] = (crop_id(name) or "") in rules["crops"]
    return params


def soil_params(soil_type: str | None) -> dict:
    rules = load_rules("crops")
    text = _key(soil_type)
    for name, spec in rules["soils"].items():
        if any(word in text for word in spec["match"]):
            return {"name": name, **spec}
    name = rules["default_soil"]
    return {"name": name, **rules["soils"][name]}


def irrigation_efficiency(source: str | None) -> float:
    table = load_rules("crops")["irrigation_efficiency"]
    text = _key(source)
    for word, value in table.items():
        if word != "default" and word in text:
            return float(value)
    return float(table["default"])


@dataclass
class Stage:
    name: str
    day: int          # days since sowing (0 = sowing day)
    kc: float
    season_days: int  # total length of the season from config

    def as_dict(self) -> dict:
        return {"name": self.name, "day": self.day, "kc": round(self.kc, 3), "season_days": self.season_days}


def growth_stage(crop: str | None, sowing: date | None, today: date) -> Stage | None:
    """FAO-56 crop coefficient curve: flat initial, linear rise, flat mid, linear fall."""
    if sowing is None:
        return None
    p = crop_params(crop)
    ini, dev, mid, late = p["stage_days"]
    kc = p["kc"]
    day = max(0, (today - sowing).days)
    total = ini + dev + mid + late
    if day < ini:
        return Stage("initial", day, kc["initial"], total)
    if day < ini + dev:
        frac = (day - ini) / dev
        return Stage("development", day, kc["initial"] + frac * (kc["mid"] - kc["initial"]), total)
    if day < ini + dev + mid:
        return Stage("mid", day, kc["mid"], total)
    if day < total:
        frac = (day - ini - dev - mid) / late
        return Stage("late", day, kc["mid"] + frac * (kc["end"] - kc["mid"]), total)
    return Stage("harvest_due", day, kc["end"], total)
