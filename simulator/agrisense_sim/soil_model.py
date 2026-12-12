"""Realistic simulated soil conditions (spec 3.4).

- Soil moisture falls gradually, faster in daytime heat; rises after rain or irrigation.
- Temperatures follow a day-night cycle.
- pH and EC drift slowly over days.
- Small random noise on every reading.
- Occasional dropouts and faulty values, to exercise backend validation.

Scenario flags (used by the Demo Control Panel, F8) push the model into
dry spells, heat waves, high humidity, sensor faults or offline mode.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime

IST_OFFSET_HOURS = 5.5


@dataclass
class Scenario:
    dry_spell: bool = False
    heat_wave: bool = False
    high_humidity: bool = False
    sensor_fault: bool = False
    offline: bool = False


@dataclass
class SoilModel:
    base_moisture: float = 35.0
    base_ph: float = 6.8
    base_ec: float = 0.5
    seed: int | str | None = None
    dropout_rate: float = 0.02     # chance a reading is silently lost
    fault_rate: float = 0.01       # chance of a random faulty value
    scenario: Scenario = field(default_factory=Scenario)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.moisture = self.base_moisture
        self.ph = self.base_ph
        self.ec = self.base_ec

    def reset(self) -> None:
        """Demo Control Panel "Reset": back to normal conditions."""
        self.scenario = Scenario()
        self.moisture = self.base_moisture
        self.ph = self.base_ph
        self.ec = self.base_ec

    # --- events -----------------------------------------------------------

    def add_water(self, mm: float) -> None:
        """Rain or irrigation: roughly 1 mm of water raises moisture ~0.6 %."""
        self.moisture = min(95.0, self.moisture + 0.6 * mm)

    # --- time step --------------------------------------------------------

    @staticmethod
    def day_phase(ts: datetime) -> float:
        """-1 around 3 AM local time, +1 around 3 PM."""
        local_hour = (ts.hour + ts.minute / 60 + IST_OFFSET_HOURS) % 24
        return math.sin((local_hour - 9) / 24 * 2 * math.pi)

    def step(self, ts: datetime, dt_hours: float) -> dict | None:
        """Advance the model by dt_hours and return a reading, or None for a dropout."""
        phase = self.day_phase(ts)
        heat = 6.0 if self.scenario.heat_wave else 0.0

        drying = 0.15 + 0.12 * max(phase, 0) + (0.9 if self.scenario.dry_spell else 0.0) + heat * 0.02
        self.moisture = max(3.0, self.moisture - drying * dt_hours)

        self.ph += self.rng.gauss(0, 0.004) * dt_hours + (self.base_ph - self.ph) * 0.01 * dt_hours
        self.ec += self.rng.gauss(0, 0.002) * dt_hours + (self.base_ec - self.ec) * 0.01 * dt_hours

        if self.scenario.offline:
            return None
        if self.rng.random() < self.dropout_rate:
            return None

        air_temp = 27 + 6 * phase + heat + self.rng.gauss(0, 0.4)
        humidity = 90 + self.rng.gauss(0, 2) if self.scenario.high_humidity else 65 - 15 * phase + self.rng.gauss(0, 2)
        reading = {
            "soil_moisture": round(self.moisture + self.rng.gauss(0, 0.3), 1),
            "soil_temp": round(24 + 3 * phase + heat * 0.6 + self.rng.gauss(0, 0.2), 1),
            "ph": round(self.ph + self.rng.gauss(0, 0.02), 2),
            "ec": round(max(0.0, self.ec + self.rng.gauss(0, 0.01)), 2),
            "air_temp": round(air_temp, 1),
            "humidity": round(min(100.0, max(10.0, humidity)), 1),
        }
        if self.scenario.sensor_fault or self.rng.random() < self.fault_rate:
            reading.update(self._faulty_values())
        return reading

    def _faulty_values(self) -> dict:
        return self.rng.choice([
            {"soil_moisture": -12.0},
            {"soil_moisture": 180.0},
            {"ph": 14.2},
            {"soil_temp": 85.0},
            {"ec": -1.0},
        ])
