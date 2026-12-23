import datetime
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone, translation

from iot.models import Device, DeviceStatus
from locations.models import Building, Location
from machines.models import Machine, MachineStatus
from users.models import Role

from .models import Notification, NotificationStatus
from .services import notify_device_offline, notify_machine_status_change, render_notification

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only


class NotificationTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="admin1", password=PASSWORD, role=Role.ADMINISTRATOR)
        self.tech = User.objects.create_user(
            username="tech1", password=PASSWORD, role=Role.TECHNICIAN, preferred_language="en"
        )
        self.operator = User.objects.create_user(username="op1", password=PASSWORD, role=Role.OPERATOR)
        self.location = Location.objects.create(name="Campus Dili", timezone="Asia/Dili")
        self.building = Building.objects.create(location=self.location, name="Block A", code="A")
        self.machine = Machine.objects.create(
            building=self.building, name="Generator 1", machine_type="generator",
            rated_power_kw="50", status=MachineStatus.RUNNING,
        )
        self.machine.technicians.add(self.tech)


class MachineStatusNotificationTests(NotificationTestCase):
    def test_fault_notifies_technician_and_admins_once_each(self):
        count = notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        self.assertEqual(count, 2)
        recipients = set(Notification.objects.values_list("recipient__username", flat=True))
        self.assertEqual(recipients, {"tech1", "admin1"})

    def test_operator_is_not_notified(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        self.assertFalse(Notification.objects.filter(recipient=self.operator).exists())

    def test_no_change_no_notification(self):
        self.assertEqual(notify_machine_status_change(self.machine, MachineStatus.FAULT, MachineStatus.FAULT), 0)
        self.assertFalse(Notification.objects.exists())

    def test_running_is_not_a_notification(self):
        self.assertEqual(notify_machine_status_change(self.machine, MachineStatus.STOPPED, MachineStatus.RUNNING), 0)

    def test_editing_machine_status_in_form_creates_notification(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("machines:update", args=[self.machine.pk]),
            {
                "name": "Generator 1", "building": self.building.pk, "machine_type": "generator",
                "rated_power_kw": "50", "status": MachineStatus.FAULT, "installed_at": "",
                "technicians": [self.tech.pk],
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Notification.objects.filter(title_key="machine_fault", recipient=self.tech).exists())


class RenderTests(NotificationTestCase):
    def test_text_follows_recipient_language(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        notification = Notification.objects.get(recipient=self.tech)
        title, message = render_notification(notification)
        self.assertEqual(title, "Machine fault")
        self.assertIn("Generator 1 at Campus Dili", message)

    def test_render_does_not_change_active_language(self):
        notification = Notification.objects.create(
            recipient=self.admin, title_key="device_offline", message_params={"serial": "EM-1", "last_seen": "-"},
            language="en",
        )
        with translation.override("pt"):
            render_notification(notification)
            self.assertEqual(translation.get_language(), "pt")


class BadgeApiTests(NotificationTestCase):
    def test_badge_counts_unread_only(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("notifications:api_badge")).json(), {"value": 1})
        Notification.objects.filter(recipient=self.admin).update(read_at=timezone.now())
        self.assertEqual(self.client.get(reverse("notifications:api_badge")).json(), {"value": 0})

    def test_badge_is_per_user(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(reverse("notifications:api_badge")).json(), {"value": 0})

    def test_api_needs_login(self):
        response = self.client.get(reverse("notifications:api_badge"))
        self.assertIn(response.status_code, (401, 403))

    def test_latest_returns_translated_items_with_open_link(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        self.client.force_login(self.tech)
        results = self.client.get(reverse("notifications:api_latest")).json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Machine fault")
        self.assertFalse(results[0]["is_read"])
        self.assertTrue(results[0]["open_url"].startswith("/notifications/open/"))


class OpenAndReadTests(NotificationTestCase):
    def test_open_marks_read_and_redirects_to_link(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        notification = Notification.objects.get(recipient=self.tech)
        self.client.force_login(self.tech)
        response = self.client.get(reverse("notifications:open", args=[notification.pk]))
        self.assertRedirects(response, self.machine.get_absolute_url(), fetch_redirect_response=False)
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_other_user_cannot_open_it(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        notification = Notification.objects.get(recipient=self.tech)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("notifications:open", args=[notification.pk])).status_code, 404)

    def test_read_all_only_touches_own_items(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        self.client.force_login(self.tech)
        self.client.post(reverse("notifications:read_all"))
        self.assertTrue(Notification.objects.filter(recipient=self.tech, read_at__isnull=False).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.admin, read_at__isnull=True).exists())

    def test_list_page_uses_if_else_page_and_shows_unread(self):
        notify_machine_status_change(self.machine, MachineStatus.RUNNING, MachineStatus.FAULT)
        self.client.force_login(self.tech)
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page"], "list")
        self.assertContains(response, "Machine fault")


class DeviceOfflineTests(NotificationTestCase):
    def make_device(self, serial, status=DeviceStatus.ONLINE, last_seen=None):
        device = Device(serial_number=serial, status=status, last_seen_at=last_seen)
        device.issue_api_key()
        device.save()
        return device

    def test_stale_device_goes_offline_and_admins_are_notified_once(self):
        stale = self.make_device("EM-OLD", last_seen=timezone.now() - datetime.timedelta(hours=1))
        out = StringIO()
        call_command("check_device_status", minutes=15, stdout=out)
        stale.refresh_from_db()
        self.assertEqual(stale.status, DeviceStatus.OFFLINE)
        self.assertEqual(Notification.objects.filter(title_key="device_offline", recipient=self.admin).count(), 1)
        # Running again must not repeat the notice: the device is already offline.
        call_command("check_device_status", minutes=15, stdout=StringIO())
        self.assertEqual(Notification.objects.filter(title_key="device_offline").count(), 1)

    def test_fresh_and_disabled_devices_are_left_alone(self):
        self.make_device("EM-NEW", last_seen=timezone.now())
        self.make_device("EM-OFF", status=DeviceStatus.DISABLED, last_seen=timezone.now() - datetime.timedelta(days=1))
        call_command("check_device_status", minutes=15, stdout=StringIO())
        self.assertFalse(Notification.objects.exists())
        self.assertEqual(Device.objects.get(serial_number="EM-OFF").status, DeviceStatus.DISABLED)
