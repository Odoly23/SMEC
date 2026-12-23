import datetime

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from iot.models import Device, DeviceStatus
from notifications.services import notify_device_offline


class Command(BaseCommand):
    help = (
        "Mark online devices offline when they have not sent data for --minutes, "
        "and notify administrators once per device. Run it every few minutes (cron or systemd timer)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--minutes", type=int, default=15)

    def handle(self, *args, **options):
        cutoff = timezone.now() - datetime.timedelta(minutes=options["minutes"])
        stale = Device.objects.filter(status=DeviceStatus.ONLINE).filter(
            Q(last_seen_at__lt=cutoff) | Q(last_seen_at__isnull=True)
        )
        count = 0
        for device in stale:
            last_seen = device.last_seen_at
            device.status = DeviceStatus.OFFLINE
            device.save(update_fields=["status", "updated_at"])
            # Only online -> offline is notified, so the next run does not repeat it.
            notify_device_offline(device, last_seen)
            count += 1
        self.stdout.write(f"{count} device(s) marked offline.")
