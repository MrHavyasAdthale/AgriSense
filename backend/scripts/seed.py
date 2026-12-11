"""Creates a demo-ready dataset (spec M11).

One demo farmer, one farm with 3 plots, past crop seasons, lab soil tests,
simulated robots (soil sensor + pest camera per plot, one rover) and two days
of simulated sensor history.

Device tokens are generated fresh on every run and written to DEVICES_FILE so
the robot simulator can authenticate. That file is git-ignored.

Usage (from backend/):  python -m scripts.seed
"""
import json
import math
import os
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete

from app.db import SessionLocal, init_db
from app.models import Device, Farm, LabSoilTest, Plot, Season, SensorReading, User
from app.services.geo import area_fields, polygon_from_lonlat
from app.services.security import hash_token, new_device_token

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DEVICES_FILE = REPO_ROOT / "simulator" / "devices.local.json"

DEMO_USER_ID = "USR-001"
DEMO_FARM_ID = "FARM-001"

# Small plots near Vijayawada, Andhra Pradesh (around the spec's example point).
# Coordinates are [lon, lat]; each ring is closed.
PLOTS = [
    {
        "id": "PLOT-001",
        "name": "North Field",
        "coords": [(80.6470, 16.5070), (80.6482, 16.5070), (80.6482, 16.5062), (80.6470, 16.5062), (80.6470, 16.5070)],
        "soil_type": "Black cotton (vertisol)",
        "irrigation_source": "Borewell",
        "current_crop": "Tomato",
        "color": "#E53935",
        "base": {"moisture": 34, "ph": 7.4, "ec": 0.6},
        "seasons": [
            ("Paddy", "BPT 5204", date(2025, 6, 20), date(2025, 11, 5), 2100, 38000, 21.5),
            ("Green gram", "LGG 460", date(2025, 12, 1), date(2026, 2, 20), 380, 12000, 72.0),
            ("Tomato", "Arka Rakshak", date(2026, 10, 15), None, None, None, None),
        ],
    },
    {
        "id": "PLOT-002",
        "name": "Canal Side",
        "coords": [(80.6485, 16.5068), (80.6496, 16.5069), (80.6497, 16.5060), (80.6486, 16.5059), (80.6485, 16.5068)],
        "soil_type": "Red loam",
        "irrigation_source": "Canal",
        "current_crop": "Paddy",
        "color": "#1E88E5",
        "base": {"moisture": 48, "ph": 6.4, "ec": 0.4},
        "seasons": [
            ("Paddy", "MTU 1010", date(2025, 7, 1), date(2025, 11, 15), 2400, 41000, 22.0),
            ("Maize", "DHM 117", date(2025, 12, 10), date(2026, 3, 30), 2900, 30000, 20.5),
            ("Paddy", "MTU 1010", date(2026, 7, 5), None, None, None, None),
        ],
    },
    {
        "id": "PLOT-003",
        "name": "South Orchard Edge",
        "coords": [(80.6472, 16.5058), (80.6484, 16.5057), (80.6483, 16.5050), (80.6471, 16.5051), (80.6472, 16.5058)],
        "soil_type": "Sandy loam",
        "irrigation_source": "Drip (borewell)",
        "current_crop": "Chilli",
        "color": "#FB8C00",
        "base": {"moisture": 26, "ph": 6.9, "ec": 0.8},
        "seasons": [
            ("Cotton", "Bunny Bt", date(2025, 6, 10), date(2025, 12, 20), 900, 45000, 68.0),
            ("Chilli", "Teja", date(2026, 8, 1), None, None, None, None),
        ],
    },
]


def reset_demo_data(db) -> None:
    db.execute(delete(User).where(User.id == DEMO_USER_ID))  # cascades to farms, plots, devices, readings
    db.commit()


def backfill_readings(db, device: Device, base: dict, hours: int = 48) -> None:
    """Hourly simulated readings: day-night temperature, falling moisture, noise."""
    rng = random.Random(device.id)
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    moisture = base["moisture"] + 6
    for h in range(hours, 0, -1):
        ts = now - timedelta(hours=h)
        local_hour = (ts.hour + 5.5) % 24  # IST
        day_phase = math.sin((local_hour - 9) / 24 * 2 * math.pi)
        moisture = max(5.0, moisture - 0.12 - 0.08 * max(day_phase, 0) + rng.gauss(0, 0.15))
        air_temp = 27 + 6 * day_phase + rng.gauss(0, 0.5)
        db.add(
            SensorReading(
                device_id=device.id,
                plot_id=device.plot_id,
                timestamp=ts,
                received_at=ts,
                mode="simulated",
                soil_moisture=round(moisture, 1),
                soil_temp=round(24 + 3 * day_phase + rng.gauss(0, 0.3), 1),
                ph=round(base["ph"] + rng.gauss(0, 0.03), 2),
                ec=round(base["ec"] + rng.gauss(0, 0.02), 2),
                air_temp=round(air_temp, 1),
                humidity=round(min(100, max(20, 65 - 15 * day_phase + rng.gauss(0, 2))), 1),
                quality_flag="ok",
                invalid_fields=[],
            )
        )
    device.last_seen = now - timedelta(hours=1)
    device.status = "online"


def seed(devices_file: Path) -> dict:
    init_db()
    tokens: dict[str, dict] = {}
    with SessionLocal() as db:
        reset_demo_data(db)

        db.add(User(id=DEMO_USER_ID, name="Ravi Kumar (demo)", phone="+910000000001",
                    preferred_language="te", role="farmer"))
        if db.get(User, "USR-ADMIN") is None:
            db.add(User(id="USR-ADMIN", name="Demo Admin", phone="+910000000099",
                        preferred_language="en", role="admin"))
        db.add(Farm(id=DEMO_FARM_ID, user_id=DEMO_USER_ID, name="Ravi's Farm",
                    village="Gollapudi", district="NTR"))
        db.flush()

        for spec in PLOTS:
            poly = polygon_from_lonlat(spec["coords"])
            db.add(Plot(
                id=spec["id"], farm_id=DEMO_FARM_ID, name=spec["name"],
                boundary=f"SRID=4326;{poly.wkt}", soil_type=spec["soil_type"],
                irrigation_source=spec["irrigation_source"], current_crop=spec["current_crop"],
                color=spec["color"], **area_fields(db, poly),
            ))
            db.flush()

            for crop, variety, sown, harvested, yield_kg, cost, price in spec["seasons"]:
                db.add(Season(plot_id=spec["id"], crop=crop, variety=variety, sowing_date=sown,
                              harvest_date=harvested, yield_kg=yield_kg, total_cost=cost,
                              sale_price=price))

            db.add(LabSoilTest(plot_id=spec["id"], date=date(2026, 5, 12), n=210, p=18, k=260,
                               organic_carbon=0.52, ph=spec["base"]["ph"], ec=spec["base"]["ec"],
                               micronutrients={"zn": 0.7, "fe": 4.2}, source="soil_health_card"))

            n = spec["id"].split("-")[1]
            units = [(f"DEV-S{n}", "soil_sensor"), (f"DEV-C{n}", "pest_camera")]
            if spec["id"] == "PLOT-001":
                units.append(("DEV-R001", "rover"))
            for device_id, unit_type in units:
                token = new_device_token()
                device = Device(id=device_id, plot_id=spec["id"], mode="simulated",
                                unit_type=unit_type, status="unknown", battery=95, signal=-70,
                                token_hash=hash_token(token))
                db.add(device)
                db.flush()
                if unit_type == "soil_sensor":
                    backfill_readings(db, device, spec["base"])
                tokens[device_id] = {
                    "plot_id": spec["id"],
                    "unit_type": unit_type,
                    "token": token,
                    "base": spec["base"],
                    "boundary": [list(c) for c in spec["coords"]],
                }
        db.commit()

    devices_file.parent.mkdir(parents=True, exist_ok=True)
    devices_file.write_text(json.dumps({"devices": tokens}, indent=2))
    return tokens


def main() -> None:
    devices_file = Path(os.environ.get("DEVICES_FILE", DEFAULT_DEVICES_FILE))
    tokens = seed(devices_file)
    print(f"Seeded demo farmer {DEMO_USER_ID} with {len(PLOTS)} plots and {len(tokens)} simulated devices.")
    print(f"Device tokens written to {devices_file}")


if __name__ == "__main__":
    main()
