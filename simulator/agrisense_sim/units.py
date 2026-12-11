"""Simulated robot units: one soil sensor unit and one pest camera unit per plot."""
from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from agrisense_sim.soil_model import SoilModel
from agrisense_sim.transport import HttpTransport, SoilTransport

log = logging.getLogger("agrisense.sim")

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


@dataclass
class SoilUnit:
    device_id: str
    plot_id: str
    token: str
    model: SoilModel
    battery: float = 95.0
    signal: int = -70
    rng: random.Random = field(default_factory=random.Random)

    def build_payload(self, ts: datetime, dt_hours: float, sim_ts: datetime | None = None) -> dict | None:
        """ts is the reading's timestamp; sim_ts (default ts) drives the day-night cycle."""
        values = self.model.step(sim_ts or ts, dt_hours)
        self.battery = max(5.0, self.battery - 0.05 * dt_hours)
        if values is None:
            return None
        self.signal = max(-110, min(-50, self.signal + self.rng.randint(-2, 2)))
        return {
            "device_id": self.device_id,
            "plot_id": self.plot_id,
            "timestamp": ts.isoformat().replace("+00:00", "Z"),
            **values,
            "battery": round(self.battery),
            "signal": self.signal,
        }

    def tick(self, transport: SoilTransport, ts: datetime, dt_hours: float,
             sim_ts: datetime | None = None) -> dict | None:
        payload = self.build_payload(ts, dt_hours, sim_ts)
        if payload is None:
            log.info("%s: no reading this cycle (dropout or offline)", self.device_id)
            return None
        transport.send_soil(payload, self.token)
        log.info("%s -> moisture %.1f%%, pH %.2f", self.device_id, payload["soil_moisture"], payload["ph"])
        return payload


@dataclass
class CameraUnit:
    device_id: str
    plot_id: str
    token: str
    image_dir: Path
    rng: random.Random = field(default_factory=random.Random)

    def images(self, subfolder: str | None = None) -> list[Path]:
        """Real photos if any are present, otherwise the generated placeholders."""
        folder = self.image_dir / subfolder if subfolder else self.image_dir
        found = sorted(p for p in folder.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES)
        real = [p for p in found if not p.name.startswith("placeholder_")]
        return real or found

    def pick_image(self, subfolder: str | None = None) -> Path | None:
        candidates = self.images(subfolder)
        return self.rng.choice(candidates) if candidates else None

    def tick(self, transport: HttpTransport, ts: datetime, subfolder: str | None = None) -> dict | None:
        image = self.pick_image(subfolder)
        if image is None:
            log.warning("%s: no images found in %s", self.device_id, self.image_dir)
            return None
        result = transport.send_image(self.device_id, self.plot_id, ts.isoformat(), image, self.token)
        log.info("%s uploaded %s", self.device_id, image.name)
        return result
