import datetime

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from machines.models import Machine

from monitoring.energy import calculate_machine, local_floor
from monitoring.models import PeriodType, Reading

BATCH = 5000


class Command(BaseCommand):
    help = (
        "Delete raw readings older than the retention period. Hourly energy totals are calculated first "
        "and kept. Readings of devices not assigned to a machine are deleted without totals."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--keep-days", type=int, default=settings.READING_RETENTION_DAYS,
            help="Keep raw readings for this many days (default: READING_RETENTION_DAYS).",
        )

    def handle(self, *args, **options):
        # Cut at a whole hour, so the last hour kept is complete and its totals are never half-deleted.
        cutoff = local_floor(timezone.now() - datetime.timedelta(days=options["keep_days"]), PeriodType.HOUR)
        oldest = (
            Reading.objects.filter(measured_at__lt=cutoff)
            .order_by("measured_at")
            .values_list("measured_at", flat=True)
            .first()
        )
        if oldest is None:
            self.stdout.write("Nothing to delete.")
            return

        # Totals first. This is idempotent, so readings already summarised are only recalculated.
        start = local_floor(oldest, PeriodType.HOUR)
        for machine in Machine.objects.all():
            calculate_machine(machine, start, cutoff)

        deleted = 0
        while True:
            ids = list(Reading.objects.filter(measured_at__lt=cutoff).values_list("pk", flat=True)[:BATCH])
            if not ids:
                break
            deleted += Reading.objects.filter(pk__in=ids).delete()[0]
        self.stdout.write(f"Deleted {deleted} readings older than {cutoff:%Y-%m-%d %H:%M} UTC.")
