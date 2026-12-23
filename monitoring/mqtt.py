"""MQTT devices publish readings to the topic smec/<serial>/readings.

The payload is the same JSON body as the HTTP API: {"readings": [...]}.
SMEC does not check a device key here. Access control is the broker's job: give each
device its own broker account that may only publish to its own topic (see docs/PRODUCTION.md).
"""

import json

from iot.models import Device, DeviceStatus, Protocol

from .ingest import ingest_readings
from .serializers import MAX_BATCH

SUBSCRIBE_FILTER = "smec/+/readings"


class MqttMessageError(Exception):
    """The message cannot be used. The listener logs it and keeps running."""


def serial_from_topic(topic):
    parts = topic.split("/")
    if len(parts) != 3 or parts[0] != "smec" or parts[2] != "readings" or not parts[1]:
        raise MqttMessageError(f"Topic must look like smec/<serial>/readings, got {topic!r}.")
    return parts[1]


def handle_message(topic, payload):
    """Store the readings from one MQTT message and return the ingest result."""
    serial = serial_from_topic(topic)
    device = Device.objects.filter(serial_number=serial, protocol=Protocol.MQTT).first()
    if device is None:
        raise MqttMessageError(f"No MQTT device with serial {serial!r}.")
    if device.status == DeviceStatus.DISABLED:
        raise MqttMessageError(f"Device {serial!r} is disabled.")
    try:
        body = json.loads(payload)
    except (ValueError, UnicodeDecodeError) as exc:
        raise MqttMessageError(f"Payload from {serial!r} is not JSON.") from exc
    items = body.get("readings") if isinstance(body, dict) else None
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_BATCH:
        raise MqttMessageError(f"Payload from {serial!r} needs a readings list with 1 to {MAX_BATCH} items.")
    return ingest_readings(device, items)
