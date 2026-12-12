"""F8 Demo Control Panel: scenario state shared by the API, the simulators and the forecast overlay."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import DemoState
from app.services.rules import load_rules

KEY = "scenarios"


def default_state() -> dict:
    return {"running": True, "all": {}, "plots": {}, "pest_requests": {}, "version": 0}


def get_state(db: Session) -> dict:
    row = db.get(DemoState, KEY)
    return dict(row.value) if row else default_state()


def _save(db: Session, state: dict) -> dict:
    state["version"] = int(state.get("version", 0)) + 1
    row = db.get(DemoState, KEY)
    if row is None:
        db.add(DemoState(key=KEY, value=state, updated_at=datetime.now(timezone.utc)))
    else:
        row.value = state
        row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return state


def set_scenario(db: Session, name: str, on: bool = True, plot_id: str | None = None) -> dict:
    spec = load_rules("demo")["scenarios"].get(name)
    if spec is None:
        raise ValueError(f"Unknown scenario {name}")
    state = get_state(db)
    if spec.get("momentary"):
        key = plot_id or "all"
        state["pest_requests"][key] = int(state["pest_requests"].get(key, 0)) + 1
        return _save(db, state)
    bucket = state["plots"].setdefault(plot_id, {}) if plot_id else state["all"]
    bucket[name] = bool(on)
    return _save(db, state)


def set_running(db: Session, running: bool) -> dict:
    state = get_state(db)
    state["running"] = running
    return _save(db, state)


def reset(db: Session) -> dict:
    state = default_state()
    state["version"] = get_state(db).get("version", 0)
    state["reset"] = True
    return _save(db, state)


def active(state: dict, name: str, plot_id: str | None) -> bool:
    return bool(state["all"].get(name) or (plot_id and state["plots"].get(plot_id, {}).get(name)))


def rain_overlay(db: Session, plot_id: str | None, today) -> dict:
    """Extra rain per date while "Heavy rain coming" is on (marked simulated in the forecast)."""
    if not active(get_state(db), "heavy_rain", plot_id):
        return {}
    return {today + timedelta(days=i): mm for i, mm in enumerate(load_rules("demo")["injected_rain_mm"]) if mm}
