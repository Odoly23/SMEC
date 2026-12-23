import csv
import datetime
import io
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from iot.models import Device, DeviceStatus, Sensor
from users.decorators import allowed_users
from users.models import Role

from .models import Reading

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only


def iso_z(dt):
    return dt.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z")


class MonitoringTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="manager1", password=PASSWORD, role=Role.MANAGER)
        self.client.force_login(self.user)
        self.device, self.key = self.make_device("EM-1")
        self.voltage = Sensor.objects.create(
            device=self.device, sensor_type="voltage", calibration_offset=Decimal("1.5")
        )
        self.other_device, _ = self.make_device("EM-2")
        self.other_sensor = Sensor.objects.create(device=self.other_device, sensor_type="voltage")

    def make_device(self, serial):
        device = Device(serial_number=serial, status=DeviceStatus.OFFLINE)
        key = device.issue_api_key()
        device.save()
        return device, key

    def post_readings(self, readings, serial=None, key=None):
        headers = {
            "X-Device-Serial": serial or self.device.serial_number,
            "X-Device-Key": key or self.key,
        }
        return self.client.post(
            reverse("monitoring:api_readings"),
            data=json.dumps({"readings": readings}),
            content_type="application/json",
            headers=headers,
        )

    def reading_item(self, minutes_ago=10, value="220.0", sensor_type="voltage", **extra):
        item = {
            "sensor_type": sensor_type,
            "measured_at": iso_z(timezone.now() - datetime.timedelta(minutes=minutes_ago)),
            "value": value,
        }
        item.update(extra)
        return item

    def make_reading(self, sensor, minutes_ago, value):
        return Reading.objects.create(
            sensor=sensor,
            measured_at=timezone.now() - datetime.timedelta(minutes=minutes_ago),
            value=Decimal(value),
        )


class DeviceIngestionTests(MonitoringTestCase):
    def test_readings_are_stored_with_calibration_offset(self):
        response = self.post_readings([self.reading_item(value="220.0")])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["accepted"], 1)
        reading = Reading.objects.get()
        self.assertEqual(reading.value, Decimal("221.5000"))  # 220.0 + offset 1.5
        self.assertEqual(reading.quality, "good")

    def test_device_retry_does_not_duplicate_readings(self):
        item = self.reading_item()
        self.post_readings([item])
        self.post_readings([item])
        self.assertEqual(Reading.objects.count(), 1)

    def test_missing_or_wrong_credentials_get_401(self):
        url = reverse("monitoring:api_readings")
        body = json.dumps({"readings": [self.reading_item()]})
        self.assertEqual(self.client.post(url, body, content_type="application/json").status_code, 401)
        self.assertEqual(self.post_readings([self.reading_item()], key="wrong").status_code, 401)
        self.assertEqual(self.post_readings([self.reading_item()], serial="NOPE").status_code, 401)
        self.assertFalse(Reading.objects.exists())

    def test_key_of_another_device_is_rejected(self):
        response = self.post_readings([self.reading_item()], serial="EM-2", key=self.key)
        self.assertEqual(response.status_code, 401)

    def test_disabled_device_gets_403(self):
        self.device.status = DeviceStatus.DISABLED
        self.device.save()
        response = self.post_readings([self.reading_item()])
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Reading.objects.exists())

    def test_partial_batch_stores_valid_items_and_reports_the_rest(self):
        future = iso_z(timezone.now() + datetime.timedelta(hours=1))
        response = self.post_readings([
            self.reading_item(),
            self.reading_item(minutes_ago=5, value="not-a-number"),
            {"sensor_type": "voltage", "measured_at": future, "value": "1"},
            {"sensor_type": "voltage", "measured_at": "2026-12-23T10:00:00", "value": "1"},
            self.reading_item(sensor_type="current"),
            self.reading_item(sensor_type="power"),
        ])
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["received"], 6)
        self.assertEqual(body["accepted"], 1)
        self.assertEqual([r["index"] for r in body["rejected"]], [1, 2, 3, 4, 5])
        self.assertIn("measured_at", body["rejected"][2]["errors"])
        self.assertIn("sensor_type", body["rejected"][4]["errors"])

    def test_inactive_sensor_is_rejected(self):
        self.voltage.is_active = False
        self.voltage.save()
        response = self.post_readings([self.reading_item()])
        self.assertEqual(response.json()["accepted"], 0)

    def test_batch_size_limits(self):
        self.assertEqual(self.post_readings([]).status_code, 400)
        self.assertEqual(self.post_readings([self.reading_item()] * 501).status_code, 400)
        self.assertEqual(self.client.post(
            reverse("monitoring:api_readings"), "[]", content_type="application/json",
            headers={"X-Device-Serial": "EM-1", "X-Device-Key": self.key},
        ).status_code, 400)

    def test_device_is_marked_online_after_sending(self):
        self.post_readings([self.reading_item()])
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, DeviceStatus.ONLINE)
        self.assertIsNotNone(self.device.last_seen_at)

    def test_api_does_not_need_csrf_token(self):
        from django.test import Client

        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("monitoring:api_readings"),
            data=json.dumps({"readings": [self.reading_item()]}),
            content_type="application/json",
            headers={"X-Device-Serial": "EM-1", "X-Device-Key": self.key},
        )
        self.assertEqual(response.status_code, 200)


class MonitoringPageTests(MonitoringTestCase):
    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("monitoring:list"))
        self.assertRedirects(response, f"{reverse('users:login')}?next={reverse('monitoring:list')}")

    def test_list_shows_readings_in_range(self):
        self.make_reading(self.voltage, minutes_ago=30, value="230.0000")
        response = self.client.get(reverse("monitoring:list"))
        self.assertEqual(response.context["page"], "list")
        self.assertContains(response, "230.0000")

    def test_date_filter_excludes_old_readings(self):
        old = self.make_reading(self.voltage, minutes_ago=60 * 24 * 30, value="111.0000")
        self.make_reading(self.voltage, minutes_ago=30, value="222.0000")
        today = timezone.localdate().isoformat()
        response = self.client.get(reverse("monitoring:list"), {"from": today, "to": today})
        self.assertContains(response, "222.0000")
        self.assertNotContains(response, "111.0000")
        self.assertTrue(Reading.objects.filter(pk=old.pk).exists())

    def test_device_filter(self):
        self.make_reading(self.voltage, minutes_ago=30, value="230.0000")
        self.make_reading(self.other_sensor, minutes_ago=30, value="999.0000")
        response = self.client.get(reverse("monitoring:list"), {"device": self.device.pk})
        self.assertContains(response, "230.0000")
        self.assertNotContains(response, "999.0000")

    def test_reversed_dates_are_swapped(self):
        response = self.client.get(reverse("monitoring:list"), {"from": "2026-12-20", "to": "2026-12-10"})
        self.assertEqual(response.context["filters"]["from"], "2026-12-10")
        self.assertEqual(response.context["filters"]["to"], "2026-12-20")

    def test_sensor_page_shows_statistics(self):
        self.make_reading(self.voltage, minutes_ago=30, value="200.0000")
        self.make_reading(self.voltage, minutes_ago=20, value="240.0000")
        response = self.client.get(reverse("monitoring:sensor", args=[self.voltage.pk]),
                                   {"from": timezone.localdate().isoformat(), "to": timezone.localdate().isoformat()})
        self.assertEqual(response.context["page"], "detail")
        self.assertEqual(response.context["stats"]["total"], 2)
        self.assertEqual(response.context["stats"]["maximum"], Decimal("240.0000"))
        self.assertEqual(response.context["stats"]["minimum"], Decimal("200.0000"))
        self.assertContains(response, "chart_sensor")

    def test_sensor_page_for_missing_sensor_returns_404(self):
        self.assertEqual(self.client.get(reverse("monitoring:sensor", args=[99999])).status_code, 404)

    def test_empty_period_message(self):
        self.client.post(reverse("main:change_language"), {"language": "en", "next": "/"})
        response = self.client.get(reverse("monitoring:list"), {"from": "2000-01-01", "to": "2000-01-02"})
        self.assertContains(response, "No readings in this period.")


class CsvExportTests(MonitoringTestCase):
    def test_export_is_csv_with_bom_and_rows(self):
        self.make_reading(self.voltage, minutes_ago=30, value="230.0000")
        today = timezone.localdate().isoformat()
        response = self.client.get(reverse("monitoring:export"), {"from": today, "to": today})
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment", response["Content-Disposition"])
        content = b"".join(response.streaming_content).decode("utf-8")
        self.assertTrue(content.startswith("\ufeff"))
        rows = list(csv.reader(io.StringIO(content.lstrip("\ufeff"))))
        self.assertEqual(len(rows), 2)  # header + one reading
        self.assertEqual(rows[1][1], "EM-1")
        self.assertEqual(rows[1][6], "230.0000")

    def test_export_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("monitoring:export")).status_code, 302)


class SeriesApiTests(MonitoringTestCase):
    def test_series_returns_sorted_millisecond_pairs(self):
        earlier = self.make_reading(self.voltage, minutes_ago=40, value="210.0000")
        later = self.make_reading(self.voltage, minutes_ago=10, value="220.0000")
        today = timezone.localdate().isoformat()
        response = self.client.get(reverse("monitoring:api_series", args=[self.voltage.pk]),
                                   {"from": today, "to": today})
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["unit"], "V")
        self.assertFalse(body["truncated"])
        data = body["series"][0]["data"]
        self.assertEqual(data[0], [int(earlier.measured_at.timestamp() * 1000), 210.0])
        self.assertEqual(data[1], [int(later.measured_at.timestamp() * 1000), 220.0])

    def test_series_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("monitoring:api_series", args=[self.voltage.pk]))
        self.assertIn(response.status_code, (401, 403))

    def test_series_for_missing_sensor_returns_404(self):
        self.assertEqual(self.client.get(reverse("monitoring:api_series", args=[99999])).status_code, 404)


class RoleDecoratorTests(TestCase):
    def test_role_not_in_list_gets_permission_denied(self):
        @allowed_users(allowed_roles=[Role.ADMINISTRATOR])
        def view(request):
            return "ok"

        request = RequestFactory().get("/")
        request.user = User(username="op", role=Role.OPERATOR)
        with self.assertRaises(PermissionDenied):
            view(request)

        request.user = User(username="adm", role=Role.ADMINISTRATOR)
        self.assertEqual(view(request), "ok")


class MonitoringTranslationTests(MonitoringTestCase):
    def test_page_is_in_tetun_by_default(self):
        response = self.client.get(reverse("monitoring:list"))
        self.assertEqual(response["Content-Language"], "tet")
        self.assertContains(response, "Monitorizasaun")
