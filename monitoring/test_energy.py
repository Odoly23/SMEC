import datetime
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from iot.models import Device, Sensor
from locations.models import Building, Location
from machines.models import Machine
from users.models import Role

from .energy import calculate_machine, local_floor, machine_hours
from .models import EnergySummary, PeriodType, Quality, Reading

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only
UTC = datetime.timezone.utc


def at(hour, minute=0, day=23):
    base = datetime.datetime(2026, 12, day, 0, 0, tzinfo=UTC)
    return base + datetime.timedelta(hours=hour, minutes=minute)


class EnergyTestCase(TestCase):
    def setUp(self):
        location = Location.objects.create(name="Campus", timezone="Asia/Dili")
        building = Building.objects.create(location=location, name="Block A", code="A")
        self.machine = Machine.objects.create(
            building=building, name="Generator 1", machine_type="generator", rated_power_kw=Decimal("50"),
        )
        self.device = Device(serial_number="EM-E", machine=self.machine)
        self.device.issue_api_key()
        self.device.save()

    def sensor(self, sensor_type):
        return Sensor.objects.create(device=self.device, sensor_type=sensor_type)

    def put(self, sensor, pairs, quality=Quality.GOOD):
        Reading.objects.bulk_create([
            Reading(sensor=sensor, measured_at=when, value=Decimal(str(value)), quality=quality)
            for when, value in pairs
        ])


class PowerIntegrationTests(EnergyTestCase):
    def test_two_kilowatts_for_two_hours_is_four_kwh(self):
        power = self.sensor("power")
        self.put(power, [(at(0, m), 2) for m in range(0, 121, 5)])
        hours = machine_hours(self.machine, at(0), at(2))
        self.assertAlmostEqual(float(hours[at(0)][0]), 2.0, places=4)
        self.assertAlmostEqual(float(hours[at(1)][0]), 2.0, places=4)
        self.assertIsNone(hours[at(0)][1])  # power sensors have no meter reading

    def test_gap_longer_than_30_minutes_is_not_counted(self):
        power = self.sensor("power")
        self.put(power, [(at(0, 0), 2), (at(0, 5), 2), (at(2, 0), 2)])
        hours = machine_hours(self.machine, at(0), at(3))
        self.assertAlmostEqual(float(hours[at(0)][0]), 2 * 5 / 60, places=4)
        self.assertNotIn(at(1), hours)  # the 0:05 -> 2:00 interval is unknown, so it adds nothing

    def test_bad_quality_readings_are_ignored(self):
        power = self.sensor("power")
        self.put(power, [(at(0, m), 2) for m in range(0, 61, 5)], quality=Quality.BAD)
        self.assertEqual(machine_hours(self.machine, at(0), at(1)), {})


class CounterTests(EnergyTestCase):
    def test_counter_steps_count_for_the_hour_where_they_end(self):
        counter = self.sensor("energy")
        self.put(counter, [(at(23, 55, day=22), 99.0), (at(0, 30), 102.5), (at(1, 10), 103.0)])
        hours = machine_hours(self.machine, at(0), at(2))
        self.assertEqual(hours[at(0)][0], Decimal("3.5"))  # 99.0 (before the start) -> 102.5
        self.assertEqual(hours[at(0)][1], Decimal("102.5"))
        self.assertEqual(hours[at(1)][0], Decimal("0.5"))
        self.assertEqual(hours[at(1)][1], Decimal("103.0"))

    def test_meter_reset_counts_the_new_value(self):
        counter = self.sensor("energy")
        self.put(counter, [(at(0, 0), 500), (at(0, 10), 3.0)])
        hours = machine_hours(self.machine, at(0), at(1))
        self.assertEqual(hours[at(0)][0], Decimal("3.0"))

    def test_counter_is_preferred_over_power(self):
        self.put(self.sensor("energy"), [(at(0, 0), 100), (at(0, 30), 105)])
        self.put(self.sensor("power"), [(at(0, m), 2) for m in range(0, 61, 5)])
        hours = machine_hours(self.machine, at(0), at(1))
        self.assertEqual(hours[at(0)][0], Decimal("5"))


class CalculationTests(EnergyTestCase):
    def setUp(self):
        super().setUp()
        self.put(self.sensor("power"), [(at(0, m), 2) for m in range(0, 121, 5)])

    def test_hours_days_and_months_are_stored_and_rolled_up(self):
        self.assertEqual(calculate_machine(self.machine, at(0), at(2)), 2)
        hour_rows = EnergySummary.objects.filter(period_type=PeriodType.HOUR)
        self.assertEqual(hour_rows.count(), 2)
        day = EnergySummary.objects.get(period_type=PeriodType.DAY)
        month = EnergySummary.objects.get(period_type=PeriodType.MONTH)
        self.assertEqual(day.period_start, local_floor(at(0), PeriodType.DAY))
        self.assertAlmostEqual(float(day.energy_kwh), 4.0, places=4)
        self.assertAlmostEqual(float(month.energy_kwh), 4.0, places=4)

    def test_running_it_again_does_not_duplicate_or_change_totals(self):
        calculate_machine(self.machine, at(0), at(2))
        first = list(EnergySummary.objects.order_by("period_type", "period_start").values_list(
            "period_type", "period_start", "energy_kwh"))
        calculate_machine(self.machine, at(0), at(2))
        second = list(EnergySummary.objects.order_by("period_type", "period_start").values_list(
            "period_type", "period_start", "energy_kwh"))
        self.assertEqual(first, second)

    def test_partial_recalculation_keeps_the_full_day_total(self):
        calculate_machine(self.machine, at(0), at(2))
        calculate_machine(self.machine, at(1), at(2))  # only the second hour again
        day = EnergySummary.objects.get(period_type=PeriodType.DAY)
        self.assertAlmostEqual(float(day.energy_kwh), 4.0, places=4)

    def test_cost_uses_the_configured_tariff(self):
        with self.settings(ENERGY_TARIFF_USD_PER_KWH="0.25"):
            calculate_machine(self.machine, at(0), at(2))
        day = EnergySummary.objects.get(period_type=PeriodType.DAY)
        self.assertEqual(day.cost_usd, Decimal("1.0000"))

    def test_no_tariff_means_no_cost(self):
        calculate_machine(self.machine, at(0), at(2))
        self.assertIsNone(EnergySummary.objects.get(period_type=PeriodType.DAY).cost_usd)


class PurgeTests(EnergyTestCase):
    def test_old_readings_are_summarised_then_deleted_recent_ones_kept(self):
        power = self.sensor("power")
        now = timezone.now()
        old_base = local_floor(now - datetime.timedelta(days=400), PeriodType.HOUR)
        self.put(power, [(old_base + datetime.timedelta(minutes=m), 2) for m in range(0, 121, 5)])
        self.put(power, [(now - datetime.timedelta(minutes=1), 2)])

        out = StringIO()
        call_command("purge_readings", "--keep-days", "365", stdout=out)

        self.assertEqual(Reading.objects.count(), 1)
        self.assertTrue(Reading.objects.filter(measured_at__gte=now - datetime.timedelta(hours=1)).exists())
        totals = EnergySummary.objects.filter(period_type=PeriodType.HOUR).order_by("period_start")
        self.assertEqual(totals.count(), 2)
        self.assertAlmostEqual(float(totals[0].energy_kwh), 2.0, places=4)
        self.assertIn("Deleted", out.getvalue())

    def test_nothing_old_means_nothing_to_delete(self):
        self.put(self.sensor("power"), [(timezone.now(), 2)])
        out = StringIO()
        call_command("purge_readings", "--keep-days", "365", stdout=out)
        self.assertEqual(Reading.objects.count(), 1)
        self.assertIn("Nothing to delete", out.getvalue())


class EnergyPageTests(EnergyTestCase):
    def setUp(self):
        super().setUp()
        self.manager = User.objects.create_user(username="manager1", password=PASSWORD, role=Role.MANAGER)
        self.put(self.sensor("power"), [(at(0, m), 2) for m in range(0, 121, 5)])
        calculate_machine(self.machine, at(0), at(2))

    def test_page_needs_login(self):
        response = self.client.get(reverse("monitoring:energy"))
        self.assertEqual(response.status_code, 302)

    def test_page_shows_machine_totals_for_the_period(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("monitoring:energy"), {"from": "2026-12-22", "to": "2026-12-23"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Generator 1")
        self.assertEqual(response.context["page"], "energy")

    def test_api_returns_machine_and_daily_totals(self):
        self.client.force_login(self.manager)
        data = self.client.get(reverse("monitoring:api_energy"), {"from": "2026-12-22", "to": "2026-12-23"}).json()
        self.assertEqual(data["unit"], "kWh")
        self.assertAlmostEqual(data["machines"][0]["kwh"], 4.0, places=3)
        self.assertEqual(len(data["daily"]), 1)
        self.assertAlmostEqual(data["daily"][0][1], 4.0, places=3)
