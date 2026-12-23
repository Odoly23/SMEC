"""Live updates: new readings are pushed to one channel group per sensor.

The group name is the only shared rule between the publisher (ingestion) and the consumers (browsers).
"""

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


def sensor_group(sensor_id):
    return f"sensor-{sensor_id}"


def publish_points(points_by_sensor):
    """Send [[epoch_ms, value], ...] for each sensor to its group.

    Called after the database commit, so browsers never see a reading that was rolled back.
    A broken channel layer is logged and must not fail the ingestion itself.
    """
    layer = get_channel_layer()
    if layer is None:
        return
    for sensor_id, points in points_by_sensor.items():
        try:
            async_to_sync(layer.group_send)(sensor_group(sensor_id), {
                "type": "readings.points",
                "sensor": sensor_id,
                "points": points,
            })
        except Exception:
            logger.exception("Live update failed for sensor %s", sensor_id)
