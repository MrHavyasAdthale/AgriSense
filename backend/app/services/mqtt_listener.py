"""Subscribes to robot soil readings over MQTT (spec 3.7).

Topic: agrisense/{plot_id}/{device_id}/soil, payload as in spec 3.3.
The HTTP endpoint POST /api/readings accepts the same payload as a fallback.
"""
import json
import logging

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from app.config import get_settings
from app.db import SessionLocal
from app.schemas import SensorPayload
from app.services.alerts import check_plot_safely
from app.services.ingest import IngestError, ingest_reading

log = logging.getLogger("agrisense.mqtt")

SOIL_TOPIC = "agrisense/+/+/soil"


def handle_soil_message(topic: str, raw: bytes) -> None:
    parts = topic.split("/")
    if len(parts) != 4:
        log.warning("Ignoring unexpected topic %s", topic)
        return
    _, topic_plot, topic_device, _ = parts
    try:
        payload = SensorPayload.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError) as exc:
        log.warning("Bad payload on %s: %s", topic, exc)
        return
    if payload.plot_id != topic_plot or payload.device_id != topic_device:
        log.warning("Topic %s does not match payload ids, ignoring", topic)
        return
    with SessionLocal() as db:
        try:
            result = ingest_reading(db, payload)
        except IngestError as exc:
            log.warning("Rejected reading: %s", exc)
            return
        check_plot_safely(db, payload.plot_id)  # F7: alerts follow new readings within seconds
    if result.invalid_fields:
        log.info("Flagged reading from %s: %s", payload.device_id, result.invalid_fields)


class MqttListener:
    def __init__(self) -> None:
        settings = get_settings()
        self.host, self.port = settings.mqtt_host, settings.mqtt_port
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="agrisense-api")
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.connected = False

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = not reason_code.is_failure
        if self.connected:
            client.subscribe(SOIL_TOPIC, qos=1)
            log.info("MQTT connected, subscribed to %s", SOIL_TOPIC)

    def _on_message(self, client, userdata, msg):
        try:
            handle_soil_message(msg.topic, msg.payload)
        except Exception:  # never let one bad message kill the listener thread
            log.exception("Error handling MQTT message on %s", msg.topic)

    def start(self) -> None:
        self.client.connect_async(self.host, self.port, keepalive=30)
        self.client.loop_start()

    def stop(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()
