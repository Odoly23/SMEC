import datetime
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from locations.models import Building, Location
from machines.models import Machine
from monitoring.models import EnergySummary, PeriodType
from notifications.models import Notification
from users.models import Role

from .analytics import (
    MODEL_VERSION, backtest_mape, baseline, detect_anomalies, forecast_hours, predict_hour,
    save_new_anomalies, upsert_forecasts,
)
from .models import Anomaly, AnomalyStatus, Forecast

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only
UTC = datetime.timezone.utc
HOUR = datetime.timedelta(hours=1)
WEEK = datetime.timedelta(days=7)
# A fixed Monday at 00:00 UTC, so weekday and hour line up in every test.
BASE = datetime.datetime(2026, 11, 2, 0, tzinfo=UTC)


class MachineFixture(TestCase):
    def setUp(self):
        location = Location.objects.create(name="Campus", timezone="Asia/Dili")
        building = Building.objects.create(location=location, name="Block A", code="A")
        self.machine = Machine.objects.create(
            building=building, name="Generator 1", machine_type="generator", rated_power_kw=Decimal("50"),
        )

    def hours(self, pairs):
        EnergySummary.objects.bulk_create([
            EnergySummary(
                machine=self.machine, period_type=PeriodType.HOUR, period_start=when,
                energy_kwh=Decimal(str(kwh)), computed_at=timezone.now(),
            )
            for when, kwh in pairs
        ])


class BaselineTests(TestCase):
    def test_needs_at_least_three_past_weeks(self):
        self.assertIsNone(baseline([Decimal(5), Decimal(5)]))
        self.assertIsNotNone(baseline([Decimal(5)] * 3))

    def test_steady_history_has_expected_value_and_floored_scale(self):
        expected, scale = baseline([Decimal(5)] * 4)
        self.assertEqual(expected, Decimal(5))
        self.assertEqual(scale, Decimal("0.5"))  # 5% of 5 kWh is 0.25, so the 0.5 floor applies


class DetectionTests(MachineFixture):
    def history(self, target, value=5, weeks=4):
        self.hours([(target - w * WEEK, value) for w in range(1, weeks + 1)])

    def test_spike_is_flagged_as_higher_than_usual(self):
        target = BASE + 10 * HOUR
        self.history(target)
        self.hours([(target, 20)])
        found = detect_anomalies(self.machine, target, target + HOUR)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].reason_key, "energy_above_normal")
        self.assertEqual(found[0].expected_kwh, Decimal("5.0000"))
        self.assertEqual(found[0].actual_kwh, Decimal("20.0000"))
        self.assertGreaterEqual(found[0].score, Decimal("3.5"))

    def test_drop_is_flagged_as_lower_than_usual(self):
        target = BASE + 10 * HOUR
        self.history(target)
        self.hours([(target, 0)])
        found = detect_anomalies(self.machine, target, target + HOUR)
        self.assertEqual(found[0].reason_key, "energy_below_normal")

    def test_normal_hour_is_not_flagged(self):
        target = BASE + 10 * HOUR
        self.history(target)
        self.hours([(target, 5.2)])
        self.assertEqual(detect_anomalies(self.machine, target, target + HOUR), [])

    def test_hour_without_enough_history_is_not_flagged(self):
        target = BASE + 10 * HOUR
        self.history(target, weeks=2)
        self.hours([(target, 500)])
        self.assertEqual(detect_anomalies(self.machine, target, target + HOUR), [])

    def test_same_anomaly_is_saved_once(self):
        target = BASE + 10 * HOUR
        self.history(target)
        self.hours([(target, 20)])
        candidates = detect_anomalies(self.machine, target, target + HOUR)
        self.assertEqual(len(save_new_anomalies(candidates)), 1)
        self.assertEqual(save_new_anomalies(detect_anomalies(self.machine, target, target + HOUR)), [])
        self.assertEqual(Anomaly.objects.count(), 1)


class ForecastTests(MachineFixture):
    def test_prediction_uses_the_same_hour_in_past_weeks(self):
        target = BASE + 10 * HOUR
        self.hours([(target - w * WEEK, 4 + w) for w in range(1, 5)])  # 5, 6, 7, 8 -> median 6.5
        self.assertEqual(predict_hour(self.values(), target), Decimal("6.5"))

    def values(self):
        from .analytics import hourly_values
        return hourly_values(self.machine, BASE - 5 * WEEK, BASE + 4 * WEEK)

    def test_forecast_rows_are_stored_once_per_model_version(self):
        start = BASE + 4 * WEEK
        self.hours([(start - w * WEEK + h * HOUR, 3) for w in range(1, 5) for h in range(0, 24)])
        rows = forecast_hours(self.machine, start, 24)
        self.assertEqual(len(rows), 24)
        self.assertEqual({r.model_version for r in rows}, {MODEL_VERSION})
        upsert_forecasts(rows)
        upsert_forecasts(forecast_hours(self.machine, start, 24))
        self.assertEqual(Forecast.objects.count(), 24)

    def test_backtest_is_zero_error_for_a_repeating_pattern(self):
        start = BASE + 4 * WEEK
        self.hours([(start - w * WEEK + h * HOUR, 3) for w in range(1, 5) for h in range(0, 24)])
        self.hours([(start + h * HOUR, 3) for h in range(0, 24)])
        self.assertEqual(backtest_mape(self.machine, start, start + 24 * HOUR), Decimal("0.0"))

    def test_backtest_without_history_returns_none(self):
        self.assertIsNone(backtest_mape(self.machine, BASE, BASE + HOUR))


class CommandTests(MachineFixture):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_user(username="admin1", password=PASSWORD, role=Role.ADMINISTRATOR)
        self.now_hour = timezone.now().replace(minute=0, second=0, microsecond=0)
        spike = self.now_hour - 3 * HOUR
        self.hours([(spike - w * WEEK, 5) for w in range(1, 5)])
        self.hours([(spike, 30)])
        self.spike = spike

    def test_detect_command_saves_once_and_notifies_admins(self):
        out = StringIO()
        call_command("detect_anomalies", "--hours", "24", stdout=out)
        self.assertEqual(Anomaly.objects.count(), 1)
        self.assertIn("1 new anomaly", out.getvalue())
        self.assertTrue(Notification.objects.filter(recipient=self.admin, title_key="energy_anomaly").exists())

        call_command("detect_anomalies", "--hours", "24", stdout=StringIO())
        self.assertEqual(Anomaly.objects.count(), 1)
        self.assertEqual(Notification.objects.filter(title_key="energy_anomaly").count(), 1)

    def test_forecast_command_stores_hours_and_reports_accuracy(self):
        taken = {self.spike, self.spike - WEEK, self.spike - 2 * WEEK, self.spike - 3 * WEEK, self.spike - 4 * WEEK}
        history = {
            self.now_hour - w * WEEK + h * HOUR
            for w in range(1, 5) for h in range(-24 * 7, 0)
        } - taken
        self.hours([(when, 5) for when in sorted(history)])
        out = StringIO()
        call_command("forecast_consumption", "--hours", "6", "--backtest", "7", stdout=out)
        self.assertEqual(Forecast.objects.filter(machine=self.machine).count(), 6)
        self.assertIn("mean error", out.getvalue())


class AnomalyPageTests(MachineFixture):
    def setUp(self):
        super().setUp()
        self.users = {
            role: User.objects.create_user(username=f"{role}1", password=PASSWORD, role=role)
            for role in [Role.ADMINISTRATOR, Role.MANAGER, Role.TECHNICIAN, Role.OPERATOR]
        }
        self.anomaly = Anomaly.objects.create(
            machine=self.machine, detected_at=BASE, score=Decimal("4.2"),
            reason_key="energy_above_normal", actual_kwh=Decimal("20"), expected_kwh=Decimal("5"),
        )

    def test_page_needs_login(self):
        self.assertEqual(self.client.get(reverse("ai:anomalies")).status_code, 302)

    def test_operator_can_see_but_not_decide(self):
        self.client.force_login(self.users[Role.OPERATOR])
        response = self.client.get(reverse("ai:anomalies"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Generator 1")
        self.assertFalse(response.context["can_decide"])
        self.client.post(reverse("ai:anomaly_status", args=[self.anomaly.pk]), {"status": "resolved"})
        self.anomaly.refresh_from_db()
        self.assertEqual(self.anomaly.status, AnomalyStatus.OPEN)

    def test_manager_can_mark_false_positive(self):
        self.client.force_login(self.users[Role.MANAGER])
        response = self.client.post(
            reverse("ai:anomaly_status", args=[self.anomaly.pk]),
            {"status": AnomalyStatus.FALSE_POSITIVE, "next": reverse("ai:anomalies")},
        )
        self.assertEqual(response.status_code, 302)
        self.anomaly.refresh_from_db()
        self.assertEqual(self.anomaly.status, AnomalyStatus.FALSE_POSITIVE)

    def test_unknown_status_is_ignored(self):
        self.client.force_login(self.users[Role.TECHNICIAN])
        self.client.post(reverse("ai:anomaly_status", args=[self.anomaly.pk]), {"status": "deleted"})
        self.anomaly.refresh_from_db()
        self.assertEqual(self.anomaly.status, AnomalyStatus.OPEN)

    def test_filter_by_status(self):
        self.client.force_login(self.users[Role.MANAGER])
        response = self.client.get(reverse("ai:anomalies"), {"status": "resolved"})
        self.assertEqual(len(response.context["page_obj"]), 0)

    def test_forecast_page_and_api(self):
        self.client.force_login(self.users[Role.OPERATOR])
        page = self.client.get(reverse("ai:forecast"), {"machine": self.machine.pk})
        self.assertEqual(page.status_code, 200)
        data = self.client.get(reverse("ai:api_forecast"), {"machine": self.machine.pk}).json()
        self.assertEqual(data["unit"], "kWh")
        self.assertEqual(data["model_version"], MODEL_VERSION)
        self.assertIn("forecast", data)
        self.assertIn("actual", data)

    def test_api_unknown_machine_is_404(self):
        self.client.force_login(self.users[Role.OPERATOR])
        self.assertEqual(self.client.get(reverse("ai:api_forecast"), {"machine": 99999}).status_code, 404)

    def test_api_needs_login(self):
        self.assertNotEqual(self.client.get(reverse("ai:api_forecast"), {"machine": self.machine.pk}).status_code, 200)
