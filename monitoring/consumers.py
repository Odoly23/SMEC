from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from iot.models import Sensor

from .live import sensor_group

CLOSE_FORBIDDEN = 4403
CLOSE_NOT_FOUND = 4404


class SensorLiveConsumer(AsyncJsonWebsocketConsumer):
    """Streams new readings of one sensor to the browser that opened the sensor page.

    Only signed-in users with a monitoring role may connect. The browser only receives;
    it sends nothing that changes data.
    """

    async def connect(self):
        from .views import MONITOR_ROLES  # imported here to keep module load light

        user = self.scope.get("user")
        if user is None or not user.is_authenticated or getattr(user, "role", None) not in MONITOR_ROLES:
            await self.close(code=CLOSE_FORBIDDEN)
            return
        self.sensor_id = int(self.scope["url_route"]["kwargs"]["pk"])
        exists = await database_sync_to_async(Sensor.objects.filter(pk=self.sensor_id).exists)()
        if not exists:
            await self.close(code=CLOSE_NOT_FOUND)
            return
        self.group = sensor_group(self.sensor_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        group = getattr(self, "group", None)
        if group:
            await self.channel_layer.group_discard(group, self.channel_name)

    async def readings_points(self, event):
        # Called for each message sent to the group by monitoring.live.publish_points.
        await self.send_json({"type": "points", "sensor": event["sensor"], "points": event["points"]})
