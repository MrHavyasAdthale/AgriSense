"""How a robot sends data. Identical for simulated and real units (spec 3.7)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Protocol

import requests

log = logging.getLogger("agrisense.sim")


def soil_topic(plot_id: str, device_id: str) -> str:
    return f"agrisense/{plot_id}/{device_id}/soil"


class SoilTransport(Protocol):
    def send_soil(self, payload: dict, token: str) -> bool: ...


class MqttTransport:
    def __init__(self, host: str, port: int = 1883) -> None:
        import paho.mqtt.client as mqtt

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="agrisense-simulator")
        self.client.connect(host, port, keepalive=30)
        self.client.loop_start()

    def send_soil(self, payload: dict, token: str) -> bool:
        info = self.client.publish(soil_topic(payload["plot_id"], payload["device_id"]), json.dumps(payload), qos=1)
        return info.rc == 0

    def close(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()


class HttpTransport:
    def __init__(self, api_url: str, timeout: float = 10) -> None:
        self.api_url = api_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()

    def send_soil(self, payload: dict, token: str) -> bool:
        r = self.session.post(f"{self.api_url}/api/readings", json=payload,
                              headers={"X-Device-Token": token}, timeout=self.timeout)
        if r.status_code >= 300:
            log.warning("Reading rejected (%s): %s", r.status_code, r.text[:200])
        return r.status_code < 300

    def send_image(self, device_id: str, plot_id: str, timestamp: str, image: Path, token: str) -> dict | None:
        content_type = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
        with image.open("rb") as f:
            r = self.session.post(
                f"{self.api_url}/api/devices/{device_id}/images",
                data={"plot_id": plot_id, "timestamp": timestamp},
                files={"image": (image.name, f, content_type)},
                headers={"X-Device-Token": token},
                timeout=self.timeout,
            )
        if r.status_code >= 300:
            log.warning("Image rejected (%s): %s", r.status_code, r.text[:200])
            return None
        return r.json()
