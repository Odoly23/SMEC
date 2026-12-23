import datetime
from decimal import Decimal
from unittest import mock

from channels.db import database_sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import TransactionTestCase
from django.utils import timezone

from iot.models import Device, DeviceStatus, Sensor
from users.models import Role

from .ingest import ingest_readings
from .models import Reading
from .routing import websocket_urlpatterns

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only


class SetUserMiddleware:
    """Puts a fixed user into the scope, so tests do not need a session cookie."""

    def __init__(self, inner, user):
        self.inner = inner
        self.user = user

    async def __call__(self, scope, receive, send):
        scope = dict(scope)
        scope["user"] = self.user
        return await self.inner(scope, receive, send)


def app_for(user):
    return SetUserMiddleware(URLRouter(websocket_urlpatterns), user)


class FailingLayer:
    async def group_send(self, group, message):
        raise RuntimeError("broker is down")


# TransactionTestCase: database_sync_to_async closes old connections, which would break a TestCase transaction.
class LiveUpdateTests(TransactionTestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="manager1", password=PASSWORD, role=Role.MANAGER)
        self.device = Device(serial_number="EM-LIVE", status=DeviceStatus.ONLINE)
        self.device.issue_api_key()
        self.device.save()
        self.sensor = Sensor.objects.create(
            device=self.device, sensor_type="voltage", calibration_offset=Decimal("1.5")
        )
        self.path = f"/ws/monitoring/sensor/{self.sensor.pk}/"

    def item(self, minutes_ago=1, value="220.0"):
        measured = timezone.now() - datetime.timedelta(minutes=minutes_ago)
        return {
            "sensor_type": "voltage",
            "measured_at": measured.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
            "value": value,
        }

    def ingest_committed(self, items):
        # No surrounding transaction here, so the live publish after commit runs before this returns.
        return ingest_readings(self.device, items)

    async def test_anonymous_user_cannot_connect(self):
        communicator = WebsocketCommunicator(app_for(AnonymousUser()), self.path)
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

    async def test_unknown_sensor_cannot_connect(self):
        communicator = WebsocketCommunicator(app_for(self.manager), "/ws/monitoring/sensor/999999/")
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

    async def test_signed_in_user_gets_new_points_with_calibration(self):
        communicator = WebsocketCommunicator(app_for(self.manager), self.path)
        connected, _ = await communicator.connect()
        self.assertTrue(connected)

        await database_sync_to_async(self.ingest_committed)([self.item(value="220.0")])

        message = await communicator.receive_json_from(timeout=3)
        self.assertEqual(message["type"], "points")
        self.assertEqual(message["sensor"], self.sensor.pk)
        self.assertEqual(len(message["points"]), 1)
        self.assertEqual(message["points"][0][1], 221.5)  # 220.0 + calibration offset 1.5
        await communicator.disconnect()

    async def test_other_sensor_does_not_receive_points(self):
        other = await database_sync_to_async(Sensor.objects.create)(device=self.device, sensor_type="power")
        communicator = WebsocketCommunicator(app_for(self.manager), self.path)
        await communicator.connect()
        await database_sync_to_async(self.ingest_committed)([self.item()])
        message = await communicator.receive_json_from(timeout=3)
        self.assertEqual(message["sensor"], self.sensor.pk)
        self.assertNotEqual(message["sensor"], other.pk)
        await communicator.disconnect()

    def test_live_publish_failure_does_not_fail_ingestion(self):
        with mock.patch("monitoring.live.get_channel_layer", return_value=FailingLayer()), \
                self.assertLogs("monitoring.live", level="ERROR"):
            result = self.ingest_committed([self.item()])
        self.assertEqual(result["accepted"], 1)
        self.assertEqual(Reading.objects.count(), 1)

    def test_points_are_grouped_per_sensor_and_sorted(self):
        from .ingest import _points_by_sensor

        earlier = Reading(sensor=self.sensor, measured_at=timezone.now() - datetime.timedelta(minutes=5), value=Decimal("1"))
        later = Reading(sensor=self.sensor, measured_at=timezone.now(), value=Decimal("2"))
        grouped = _points_by_sensor([later, earlier])
        points = grouped[self.sensor.pk]
        self.assertEqual(points[0][1], 1.0)
        self.assertLess(points[0][0], points[1][0])
