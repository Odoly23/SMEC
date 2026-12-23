import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from iot.models import Device, DeviceStatus, Protocol
from notifications.services import notify_device_offline

from monitoring.modbus import ModbusReadError, poll_device


class Command(BaseCommand):
    help = (
        "Poll every Modbus TCP device every --interval seconds and store its readings. "
        "A device that cannot be reached is marked offline; administrators are notified once."
    )

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=int, default=10, help="Seconds between polls.")
        parser.add_argument("--max-cycles", type=int, default=0, help="Stop after this many cycles (0 = forever).")

    def handle(self, *args, **options):
        cycles = 0
        self.stdout.write(f"Polling Modbus devices every {options['interval']} s. Press Ctrl+C to stop.")
        try:
            while True:
                close_old_connections()
                self.poll_all()
                cycles += 1
                if options["max_cycles"] and cycles >= options["max_cycles"]:
                    break
                time.sleep(options["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Stopped.")

    def poll_all(self):
        devices = Device.objects.filter(protocol=Protocol.MODBUS_TCP).exclude(status=DeviceStatus.DISABLED)
        for device in devices:
            now = f"{timezone.now():%H:%M:%S}"
            try:
                result = poll_device(device)
            except ModbusReadError as exc:
                self.stderr.write(f"{now} {device.serial_number}: {exc}")
                self.mark_offline(device)
                continue
            self.stdout.write(f"{now} {device.serial_number}: accepted {result['accepted']}")
            for error in result["errors"]:
                self.stderr.write(f"{now} {device.serial_number}: {error}")

    def mark_offline(self, device):
        # Only an online device is marked offline, so the administrators get one notice per outage.
        if device.status != DeviceStatus.ONLINE:
            return
        device.status = DeviceStatus.OFFLINE
        device.save(update_fields=["status", "updated_at"])
        notify_device_offline(device, device.last_seen_at)
