import datetime
import os
import time

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from simulator.client import DeviceApiError, fetch_sensor_types, send_readings
from simulator.generator import PROFILES, generate_readings


class Command(BaseCommand):
    help = (
        "Simulate a device: read its active sensors from SMEC, then send generated readings "
        "through the device API. Backfill sends the last --hours of data once; --live keeps sending."
    )

    def add_arguments(self, parser):
        parser.add_argument("serial", help="Serial number of the device registered in SMEC.")
        parser.add_argument("--url", default="http://127.0.0.1:8000", help="Base URL of the SMEC server.")
        parser.add_argument(
            "--key",
            default="",
            help="Device key shown once on the device page. If empty, SMEC_DEVICE_KEY is used.",
        )
        parser.add_argument("--profile", choices=PROFILES, default="normal")
        parser.add_argument("--hours", type=float, default=1.0, help="Backfill window in hours.")
        parser.add_argument("--step-minutes", type=int, default=5, help="Backfill spacing in minutes.")
        parser.add_argument("--seed", type=int, default=None, help="Same seed gives the same values.")
        parser.add_argument("--live", action="store_true", help="Send one reading per sensor every interval.")
        parser.add_argument("--interval-seconds", type=int, default=60)
        parser.add_argument(
            "--max-ticks", type=int, default=0, help="Live mode only: stop after this many sends (0 = until Ctrl+C)."
        )

    def handle(self, *args, **options):
        key = options["key"] or os.environ.get("SMEC_DEVICE_KEY", "")
        if not key:
            raise CommandError("Give the device key with --key or set SMEC_DEVICE_KEY.")
        serial, url = options["serial"], options["url"]
        try:
            sensor_types = fetch_sensor_types(url, serial, key)
        except DeviceApiError as exc:
            raise CommandError(str(exc)) from exc
        if not sensor_types:
            raise CommandError("This device has no active sensors. Add sensors in SMEC first.")
        self.stdout.write(f"Sensors for {serial}: {', '.join(sensor_types)}")

        if options["live"]:
            self.run_live(url, serial, key, sensor_types, options)
        else:
            self.run_backfill(url, serial, key, sensor_types, options)

    def run_backfill(self, url, serial, key, sensor_types, options):
        end = timezone.now()
        start = end - datetime.timedelta(hours=options["hours"])
        readings = generate_readings(
            sensor_types, start, end,
            step_minutes=options["step_minutes"], profile=options["profile"], seed=options["seed"],
        )
        if not readings:
            raise CommandError("Nothing to send for the given window.")
        totals = send_readings(url, serial, key, readings)
        self.stdout.write(
            f"Sent {len(readings)} readings: accepted {totals['accepted']}, rejected {len(totals['rejected'])}."
        )
        for item in totals["rejected"][:10]:
            self.stderr.write(f"  item {item['index']}: {item['errors']}")

    def run_live(self, url, serial, key, sensor_types, options):
        state = {}
        ticks = 0
        self.stdout.write("Live mode. Press Ctrl+C to stop.")
        try:
            while True:
                now = timezone.now()
                seed = None if options["seed"] is None else options["seed"] + ticks
                readings = generate_readings(
                    sensor_types, now, now, step_minutes=1,
                    profile=options["profile"], seed=seed, state=state,
                )
                try:
                    totals = send_readings(url, serial, key, readings)
                    self.stdout.write(f"{now:%H:%M:%S} sent {len(readings)}, accepted {totals['accepted']}")
                except DeviceApiError as exc:
                    # A real device keeps running and retries later.
                    self.stderr.write(f"{now:%H:%M:%S} failed: {exc}")
                ticks += 1
                if options["max_ticks"] and ticks >= options["max_ticks"]:
                    break
                time.sleep(options["interval_seconds"])
        except KeyboardInterrupt:
            self.stdout.write("Stopped.")
