"""One ingestion path for every protocol: HTTP, MQTT and Modbus all end here.

Each protocol only has to turn its data into a list of items shaped like the HTTP body:
    {"sensor_type": "voltage", "measured_at": "2026-12-23T10:00:00Z", "value": 220.5, "quality": "good"}
"""

from django.db import transaction
from django.utils.translation import gettext as _

from iot.models import Sensor

from .models import Reading
from .serializers import ReadingItemSerializer
from .services import mark_device_seen


def ingest_readings(device, items):
    """Validate items, apply each sensor's calibration offset, store them and mark the device seen.

    Returns {"received": n, "accepted": n, "rejected": [{"index": i, "errors": {...}}, ...]}.
    A bad item is reported and skipped; the rest of the batch is still stored.
    Repeated (sensor, measured_at) pairs are skipped, so a device can safely resend.
    """
    sensors = {s.sensor_type: s for s in device.sensors.filter(is_active=True)}
    to_store, rejected = [], []
    for index, raw in enumerate(items):
        item = ReadingItemSerializer(data=raw)
        if not item.is_valid():
            rejected.append({"index": index, "errors": item.errors})
            continue
        data = item.validated_data
        sensor = sensors.get(data["sensor_type"])
        if sensor is None:
            rejected.append({"index": index, "errors": {
                "sensor_type": [_("No active sensor of this type on this device.")]
            }})
            continue
        to_store.append(Reading(
            sensor=sensor,
            measured_at=data["measured_at"],
            # Apply the sensor's calibration offset once, at ingestion time.
            value=data["value"] + sensor.calibration_offset,
            quality=data["quality"],
        ))

    with transaction.atomic():
        if to_store:
            # ignore_conflicts: a repeated (sensor, time) is skipped, not an error.
            Reading.objects.bulk_create(to_store, batch_size=500, ignore_conflicts=True)
        mark_device_seen(device)

    return {"received": len(items), "accepted": len(to_store), "rejected": rejected}
