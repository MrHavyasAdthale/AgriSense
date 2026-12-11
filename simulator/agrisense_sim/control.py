"""Demo Control Panel (F8) link: the simulators poll GET /api/demo/state each tick.

Polling over HTTP works with either transport and needs no extra broker setup; with a few
seconds between ticks a button press shows in the app within seconds.
"""
from __future__ import annotations

import logging

import requests

log = logging.getLogger("agrisense.sim")
FLAGS = {"dry_spell": "dry_spell", "heat_wave": "heat_wave", "high_humidity": "high_humidity",
         "sensor_fault": "sensor_fault", "robot_offline": "offline"}


def fetch_state(api_url: str, session: requests.Session | None = None) -> dict | None:
    try:
        r = (session or requests).get(f"{api_url.rstrip('/')}/api/demo/state", timeout=5)
        return r.json() if r.status_code == 200 else None
    except requests.RequestException as exc:
        log.debug("Demo state not reachable: %s", exc)
        return None


def is_on(state: dict, name: str, plot_id: str) -> bool:
    return bool(state.get("all", {}).get(name) or state.get("plots", {}).get(plot_id, {}).get(name))


class SoilControl:
    """Applies scenario flags to soil units; resets models when the panel's Reset is pressed."""

    def __init__(self) -> None:
        self.version = None

    def apply(self, state: dict | None, units) -> bool:
        """Returns False while robots are stopped."""
        if not state:
            return True
        if state.get("version") != self.version:
            if state.get("reset") and self.version is not None:
                for u in units:
                    u.model.reset()
            self.version = state.get("version")
        for u in units:
            for name, attr in FLAGS.items():
                setattr(u.model.scenario, attr, is_on(state, name, u.plot_id))
        return bool(state.get("running", True))


class CameraControl:
    """Sends a diseased leaf once per "Pest spotted" press for the unit's plot (or all plots)."""

    def __init__(self) -> None:
        self.seen: dict[str, int] | None = None

    def pending(self, state: dict | None, plot_id: str) -> bool:
        if not state:
            return False
        req = state.get("pest_requests", {})
        if self.seen is None:  # first poll: ignore presses from before the simulator started
            self.seen = dict(req)
            return False
        hit = False
        for key in (plot_id, "all"):
            if int(req.get(key, 0)) > int(self.seen.get(key, 0)):
                hit = True
        return hit

    def mark(self, state: dict) -> None:
        self.seen = dict(state.get("pest_requests", {}))
