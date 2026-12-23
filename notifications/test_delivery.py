import urllib.error
from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from locations.models import Building, Location
from machines.models import Machine
from users.models import Role

from .models import Channel, Notification, NotificationPreference, NotificationStatus
from .services import notify

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only
TOKEN = "123456:TEST-ONLY-TOKEN"  # test fixture only, not a real bot token
TELEGRAM = dict(TELEGRAM_BOT_TOKEN=TOKEN, SITE_URL="https://smec.test", NOTIFICATION_MAX_ATTEMPTS=3)


def telegram_ok():
    response = mock.MagicMock()
    response.read.return_value = b'{"ok": true, "result": {}}'
    cm = mock.MagicMock()
    cm.__enter__.return_value = response
    return cm


class QueueTestCase(TestCase):
    def setUp(self):
        location = Location.objects.create(name="Campus", timezone="Asia/Dili")
        building = Building.objects.create(location=location, name="Block A", code="A")
        self.machine = Machine.objects.create(
            building=building, name="Generator 1", machine_type="generator", rated_power_kw="50",
        )
        self.admin = User.objects.create_user(
            username="admin1", password=PASSWORD, role=Role.ADMINISTRATOR, email="admin@example.org",
        )
        self.operator = User.objects.create_user(username="op1", password=PASSWORD, role=Role.OPERATOR)

    def prefs(self, user, **fields):
        return NotificationPreference.objects.create(user=user, **fields)

    def fire(self):
        return notify([self.admin], "machine_fault", {"machine": "Generator 1", "location": "Campus"},
                      url=self.machine.get_absolute_url())


class QueueingTests(QueueTestCase):
    def test_no_preferences_means_in_app_only(self):
        self.fire()
        self.assertEqual(list(Notification.objects.values_list("channel", flat=True)), [Channel.IN_APP])

    def test_email_is_queued_when_enabled_and_address_exists(self):
        self.prefs(self.admin, email_enabled=True)
        self.fire()
        queued = Notification.objects.get(channel=Channel.EMAIL)
        self.assertEqual(queued.status, NotificationStatus.PENDING)
        self.assertEqual(queued.recipient, self.admin)

    def test_email_is_not_queued_without_an_address(self):
        self.prefs(self.operator, email_enabled=True)
        notify([self.operator], "machine_fault", {"machine": "x", "location": "y"})
        self.assertFalse(Notification.objects.filter(channel=Channel.EMAIL).exists())

    @override_settings(TELEGRAM_BOT_TOKEN="")
    def test_telegram_is_not_queued_without_a_bot_token(self):
        self.prefs(self.admin, telegram_enabled=True, telegram_chat_id="42")
        self.fire()
        self.assertFalse(Notification.objects.filter(channel=Channel.TELEGRAM).exists())

    @override_settings(**TELEGRAM)
    def test_telegram_is_not_queued_without_a_chat_id(self):
        self.prefs(self.admin, telegram_enabled=True, telegram_chat_id="")
        self.fire()
        self.assertFalse(Notification.objects.filter(channel=Channel.TELEGRAM).exists())


class SendTests(QueueTestCase):
    def test_email_is_sent_with_absolute_link_and_marked_sent(self):
        self.prefs(self.admin, email_enabled=True)
        self.fire()
        out = StringIO()
        with override_settings(SITE_URL="https://smec.test"):
            call_command("send_notifications", stdout=out)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["admin@example.org"])
        self.assertIn("https://smec.test/machines/", message.body)
        email = Notification.objects.get(channel=Channel.EMAIL)
        self.assertEqual(email.status, NotificationStatus.SENT)
        self.assertIsNotNone(email.sent_at)
        self.assertIn("Sent 1", out.getvalue())

    @override_settings(**TELEGRAM)
    def test_telegram_sends_the_chat_id_and_text(self):
        self.prefs(self.admin, telegram_enabled=True, telegram_chat_id="-100123")
        self.fire()
        with mock.patch("notifications.delivery.urllib.request.urlopen", return_value=telegram_ok()) as opener:
            call_command("send_notifications", stdout=StringIO())
        request = opener.call_args.args[0]
        self.assertIn(f"/bot{TOKEN}/sendMessage", request.full_url)
        body = request.data.decode("utf-8")
        self.assertIn('"chat_id": "-100123"', body)
        self.assertIn("Generator 1", body)
        self.assertEqual(Notification.objects.get(channel=Channel.TELEGRAM).status, NotificationStatus.SENT)

    @override_settings(**TELEGRAM)
    def test_failure_is_recorded_without_the_token(self):
        self.prefs(self.admin, telegram_enabled=True, telegram_chat_id="42")
        self.fire()
        error = urllib.error.URLError(f"connection refused for bot{TOKEN}")
        with mock.patch("notifications.delivery.urllib.request.urlopen", side_effect=error):
            call_command("send_notifications", stdout=StringIO())
        row = Notification.objects.get(channel=Channel.TELEGRAM)
        self.assertEqual(row.attempts, 1)
        self.assertEqual(row.status, NotificationStatus.PENDING)
        self.assertNotIn(TOKEN, row.last_error)
        self.assertIn("***", row.last_error)

    @override_settings(**TELEGRAM)
    def test_gives_up_after_the_maximum_number_of_attempts(self):
        self.prefs(self.admin, telegram_enabled=True, telegram_chat_id="42")
        self.fire()
        with mock.patch("notifications.delivery.urllib.request.urlopen", side_effect=OSError("down")):
            for _run in range(3):
                call_command("send_notifications", stdout=StringIO())
        row = Notification.objects.get(channel=Channel.TELEGRAM)
        self.assertEqual(row.status, NotificationStatus.FAILED)
        self.assertEqual(row.attempts, 3)
        # Once failed, it is not tried again.
        with mock.patch("notifications.delivery.urllib.request.urlopen") as opener:
            call_command("send_notifications", stdout=StringIO())
        opener.assert_not_called()

    @override_settings(**TELEGRAM)
    def test_one_broken_message_does_not_stop_the_others(self):
        self.prefs(self.admin, telegram_enabled=True, telegram_chat_id="42")
        self.prefs(self.operator, telegram_enabled=True, telegram_chat_id="77")
        notify([self.admin, self.operator], "device_offline", {"serial": "EM-1", "last_seen": "-"})
        responses = [OSError("first fails"), telegram_ok()]
        with mock.patch("notifications.delivery.urllib.request.urlopen", side_effect=responses):
            call_command("send_notifications", stdout=StringIO())
        statuses = sorted(Notification.objects.filter(channel=Channel.TELEGRAM).values_list("status", flat=True))
        self.assertEqual(statuses, [NotificationStatus.PENDING, NotificationStatus.SENT])


class ChannelSeparationTests(QueueTestCase):
    def test_badge_list_and_read_all_ignore_email_and_telegram_rows(self):
        self.prefs(self.admin, email_enabled=True, telegram_enabled=True, telegram_chat_id="42")
        with override_settings(**TELEGRAM):
            self.fire()
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("notifications:api_badge")).json()["value"], 1)
        latest = self.client.get(reverse("notifications:api_latest")).json()["results"]
        self.assertEqual(len(latest), 1)
        page = self.client.get(reverse("notifications:list"))
        self.assertEqual(len(page.context["rows"]), 1)
        self.assertEqual(page.context["unread"], 1)

    def test_opening_an_email_row_is_not_possible_from_the_app(self):
        self.prefs(self.admin, email_enabled=True)
        self.fire()
        email = Notification.objects.get(channel=Channel.EMAIL)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("notifications:open", args=[email.pk])).status_code, 404)


class SettingsPageTests(QueueTestCase):
    def test_page_needs_login(self):
        self.assertEqual(self.client.get(reverse("notifications:settings")).status_code, 302)

    def test_defaults_are_off_and_saving_works(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("notifications:settings")).status_code, 200)
        with override_settings(**TELEGRAM):
            response = self.client.post(reverse("notifications:settings"), {
                "email_enabled": "on", "telegram_enabled": "on", "telegram_chat_id": " -100123 ",
            })
        self.assertEqual(response.status_code, 302)
        prefs = NotificationPreference.objects.get(user=self.admin)
        self.assertTrue(prefs.email_enabled)
        self.assertTrue(prefs.telegram_enabled)
        self.assertEqual(prefs.telegram_chat_id, "-100123")

    def test_email_needs_an_address_on_the_account(self):
        self.client.force_login(self.operator)
        response = self.client.post(reverse("notifications:settings"), {"email_enabled": "on"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors.get("email_enabled"))
        self.assertFalse(NotificationPreference.objects.get(user=self.operator).email_enabled)

    def test_telegram_needs_a_numeric_chat_id(self):
        self.client.force_login(self.admin)
        with override_settings(**TELEGRAM):
            response = self.client.post(reverse("notifications:settings"), {
                "telegram_enabled": "on", "telegram_chat_id": "abc",
            })
        self.assertTrue(response.context["form"].errors.get("telegram_chat_id"))

    def test_telegram_cannot_be_turned_on_without_a_bot_token(self):
        self.client.force_login(self.admin)
        with override_settings(TELEGRAM_BOT_TOKEN=""):
            response = self.client.post(reverse("notifications:settings"), {
                "telegram_enabled": "on", "telegram_chat_id": "42",
            })
        self.assertTrue(response.context["form"].errors.get("telegram_enabled"))

    def test_settings_belong_to_each_user(self):
        self.operator.email = "op@example.org"
        self.operator.save(update_fields=["email"])
        self.client.force_login(self.operator)
        self.client.post(reverse("notifications:settings"), {"email_enabled": "on"})
        self.assertTrue(NotificationPreference.objects.get(user=self.operator).email_enabled)
        self.assertFalse(NotificationPreference.objects.filter(user=self.admin).exists())
