import datetime
import io
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from simulator.client import DeviceApiError, to_payload
from simulator.generator import generate_readings

UTC = datetime.timezone.utc


class GeneratorTests(SimpleTestCase):
    def setUp(self):
        self.end = datetime.datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
        self.start = self.end - datetime.timedelta(hours=1)

    def test_same_seed_gives_same_values(self):
        first = generate_readings(["voltage", "power"], self.start, self.end, seed=7)
        second = generate_readings(["voltage", "power"], self.start, self.end, seed=7)
        self.assertEqual(first, second)

    def test_one_row_per_sensor_per_step(self):
        rows = generate_readings(["voltage", "power"], self.start, self.end, step_minutes=5, seed=1)
        # 13 steps (inclusive of both ends) times 2 sensors
        self.assertEqual(len(rows), 26)

    def test_unknown_sensor_types_are_ignored(self):
        rows = generate_readings(["voltage", "not_a_sensor"], self.start, self.end, seed=1)
        self.assertEqual({r["sensor_type"] for r in rows}, {"voltage"})

    def test_no_supported_types_returns_nothing(self):
        self.assertEqual(generate_readings(["nope"], self.start, self.end), [])

    def test_unknown_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_readings(["voltage"], self.start, self.end, profile="weird")

    def test_energy_never_goes_down_between_calls(self):
        state = {}
        now = self.end
        values = []
        for minute in range(5):
            rows = generate_readings(
                ["energy"], now + datetime.timedelta(minutes=minute), now + datetime.timedelta(minutes=minute),
                step_minutes=1, state=state, seed=minute,
            )
            values.append(rows[0]["value"])
        self.assertEqual(values, sorted(values))

    def test_fault_profile_has_bad_or_suspect_readings_during_dip(self):
        # Asia/Dili is UTC+9, so the 10:00 local dip starts at 01:00 UTC.
        start = datetime.datetime(2026, 12, 23, 1, 0, tzinfo=UTC)
        rows = generate_readings(["voltage"], start, start + datetime.timedelta(minutes=55), profile="fault", seed=3)
        qualities = {r["quality"] for r in rows}
        self.assertTrue(qualities & {"bad", "suspect"})
        self.assertTrue(all(r["value"] < 210 for r in rows))

    def test_normal_profile_is_all_good_in_practice(self):
        rows = generate_readings(["voltage"], self.start, self.end, profile="normal", seed=11)
        self.assertGreaterEqual(sum(r["quality"] == "good" for r in rows), len(rows) - 2)


class PayloadTests(SimpleTestCase):
    def test_payload_is_utc_iso_with_z_and_string_value(self):
        local_tz_time = datetime.datetime(2026, 12, 23, 9, 30, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
        payload = to_payload({
            "sensor_type": "power", "measured_at": local_tz_time, "value": 12.3456, "quality": "good",
        })
        self.assertEqual(payload["measured_at"], "2026-12-23T00:30:00Z")
        self.assertEqual(payload["value"], "12.3456")


class SimulateDeviceCommandTests(TestCase):
    def run_command(self, *args, **options):
        out, err = io.StringIO(), io.StringIO()
        call_command("simulate_device", *args, stdout=out, stderr=err, **options)
        return out.getvalue(), err.getvalue()

    @mock.patch("simulator.management.commands.simulate_device.send_readings")
    @mock.patch("simulator.management.commands.simulate_device.fetch_sensor_types", return_value=["voltage", "power"])
    def test_backfill_reads_sensors_then_sends_batch(self, fetch, send):
        send.return_value = {"received": 26, "accepted": 26, "rejected": []}
        out, _ = self.run_command("EM-1", "--key", "k", "--hours", "1", "--seed", "1", "--url", "http://x")
        fetch.assert_called_once_with("http://x", "EM-1", "k")
        readings = send.call_args.args[3]
        self.assertEqual({r["sensor_type"] for r in readings}, {"voltage", "power"})
        self.assertIn("accepted 26", out)

    @mock.patch("simulator.management.commands.simulate_device.fetch_sensor_types", return_value=[])
    def test_device_without_sensors_stops_with_message(self, fetch):
        with self.assertRaisesMessage(CommandError, "no active sensors"):
            self.run_command("EM-1", "--key", "k")

    @mock.patch("simulator.management.commands.simulate_device.fetch_sensor_types",
                side_effect=DeviceApiError("HTTP 401: nope"))
    def test_wrong_key_stops_with_api_error(self, fetch):
        with self.assertRaisesMessage(CommandError, "HTTP 401"):
            self.run_command("EM-1", "--key", "bad")

    def test_missing_key_is_rejected(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesMessage(CommandError, "SMEC_DEVICE_KEY"):
                self.run_command("EM-1")

    @mock.patch("simulator.management.commands.simulate_device.time.sleep")
    @mock.patch("simulator.management.commands.simulate_device.send_readings")
    @mock.patch("simulator.management.commands.simulate_device.fetch_sensor_types", return_value=["voltage"])
    def test_live_mode_keeps_going_after_a_failed_send(self, fetch, send, sleep):
        send.side_effect = [DeviceApiError("network down"), {"received": 1, "accepted": 1, "rejected": []}]
        out, err = self.run_command("EM-1", "--key", "k", "--live", "--max-ticks", "2", "--interval-seconds", "1")
        self.assertEqual(send.call_count, 2)
        self.assertIn("network down", err)
        self.assertIn("accepted 1", out)
