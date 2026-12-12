"""Run the simulated field robots.

Examples (from simulator/):
  python -m agrisense_sim soil --transport http --api-url http://localhost:8000
  python -m agrisense_sim soil --transport mqtt --mqtt-host localhost --interval 60 --speed 30
  python -m agrisense_sim camera --plot PLOT-001 --once

--interval is real seconds between readings; --speed is how many simulated
seconds pass per real second (demo speed-up).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agrisense_sim.control import CameraControl, SoilControl, fetch_state
from agrisense_sim.soil_model import SoilModel
from agrisense_sim.transport import HttpTransport, MqttTransport
from agrisense_sim.units import CameraUnit, SoilUnit

HERE = Path(__file__).resolve().parent.parent
DEFAULT_DEVICES = Path(os.environ.get("DEVICES_FILE", HERE / "devices.local.json"))
DEFAULT_IMAGES = HERE / "sample_images"


def load_devices(path: Path) -> dict[str, dict]:
    if not path.exists():
        raise SystemExit(f"{path} not found. Run the backend seed script first (it writes device tokens).")
    return json.loads(path.read_text())["devices"]


def build_soil_units(devices: dict, plot: str | None) -> list[SoilUnit]:
    units = []
    for device_id, info in devices.items():
        if info["unit_type"] != "soil_sensor" or (plot and info["plot_id"] != plot):
            continue
        base = info.get("base", {})
        model = SoilModel(base_moisture=base.get("moisture", 35), base_ph=base.get("ph", 6.8),
                          base_ec=base.get("ec", 0.5), seed=device_id)
        units.append(SoilUnit(device_id, info["plot_id"], info["token"], model, rng=random.Random(device_id)))
    return units


def build_camera_units(devices: dict, plot: str | None, image_dir: Path) -> list[CameraUnit]:
    return [
        CameraUnit(device_id, info["plot_id"], info["token"], image_dir)
        for device_id, info in devices.items()
        if info["unit_type"] == "pest_camera" and (not plot or info["plot_id"] == plot)
    ]


def run_soil(args) -> None:
    devices = load_devices(args.devices_file)
    units = build_soil_units(devices, args.plot)
    if not units:
        raise SystemExit("No soil sensor units found")
    transport = MqttTransport(args.mqtt_host, args.mqtt_port) if args.transport == "mqtt" else HttpTransport(args.api_url)
    sim_time = datetime.now(timezone.utc)
    dt_hours = args.interval * args.speed / 3600
    logging.info("Simulating %d soil units (SIMULATED data), every %ss, %.2f sim-hours per tick",
                 len(units), args.interval, dt_hours)
    control = SoilControl()
    while True:
        sim_time += timedelta(hours=dt_hours)
        # Readings carry real time so the app shows them as current; the sped-up
        # sim_time drives the day-night cycle.
        now = datetime.now(timezone.utc)
        running = control.apply(fetch_state(args.api_url), units) if not args.no_control else True
        if running:
            for unit in units:
                unit.tick(transport, now, dt_hours, sim_time)
        if args.once:
            break
        time.sleep(args.interval)


def run_camera(args) -> None:
    devices = load_devices(args.devices_file)
    units = build_camera_units(devices, args.plot, args.images)
    if not units:
        raise SystemExit("No pest camera units found")
    transport = HttpTransport(args.api_url)
    control = CameraControl()
    last_scheduled = 0.0
    while True:
        state = None if args.no_control else fetch_state(args.api_url)
        if state and not state.get("running", True):
            time.sleep(args.poll)
            continue
        due = time.monotonic() - last_scheduled >= args.interval
        for unit in units:
            if state and control.pending(state, unit.plot_id):
                unit.tick(transport, datetime.now(timezone.utc), "diseased")  # F8 "Pest spotted"
            elif due:
                unit.tick(transport, datetime.now(timezone.utc), args.subfolder)
        if state:
            control.mark(state)
        if due:
            last_scheduled = time.monotonic()
        if args.once:
            break
        time.sleep(args.poll)


def main() -> None:
    parser = argparse.ArgumentParser(prog="agrisense_sim", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--devices-file", type=Path, default=DEFAULT_DEVICES)
    parser.add_argument("--api-url", default=os.environ.get("API_URL", "http://localhost:8000"))
    parser.add_argument("--plot", help="Only simulate robots on this plot")
    parser.add_argument("--once", action="store_true", help="Send one round and exit")
    parser.add_argument("--no-control", action="store_true", help="Ignore the Demo Control Panel")
    sub = parser.add_subparsers(dest="command", required=True)

    soil = sub.add_parser("soil", help="Soil sensor units")
    soil.add_argument("--transport", choices=["mqtt", "http"], default=os.environ.get("TRANSPORT", "mqtt"))
    soil.add_argument("--mqtt-host", default=os.environ.get("MQTT_HOST", "localhost"))
    soil.add_argument("--mqtt-port", type=int, default=int(os.environ.get("MQTT_PORT", 1883)))
    soil.add_argument("--interval", type=float, default=60, help="Real seconds between readings (default 60)")
    soil.add_argument("--speed", type=float, default=1, help="Simulated seconds per real second (default 1)")
    soil.set_defaults(func=run_soil)

    cam = sub.add_parser("camera", help="Pest camera units")
    cam.add_argument("--images", type=Path, default=DEFAULT_IMAGES)
    cam.add_argument("--subfolder", help="Only pick images from this subfolder, e.g. diseased")
    cam.add_argument("--interval", type=float, default=300, help="Seconds between scheduled images")
    cam.add_argument("--poll", type=float, default=3, help="Seconds between Demo Control Panel checks")
    cam.set_defaults(func=run_camera)

    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args.func(args)


if __name__ == "__main__":
    main()
