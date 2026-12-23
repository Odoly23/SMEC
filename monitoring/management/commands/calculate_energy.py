import datetime

from django.core.management.base import BaseCommand
from django.utils import timezone

from machines.models import Machine

from monitoring.energy import calculate_machine, local_floor
from monitoring.models import PeriodType


class Command(BaseCommand):
    help = (
        "Calculate hourly energy per machine for the last --days (local time), then the day and month totals. "
        "Safe to run often; run it hourly (cron or systemd timer)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=2, help="How many days back to recalculate.")
        parser.add_argument("--machine", type=int, default=None, help="Only this machine (primary key).")

    def handle(self, *args, **options):
        now = timezone.now()
        start = local_floor(now - datetime.timedelta(days=options["days"]), PeriodType.DAY)
        end = local_floor(now, PeriodType.HOUR) + datetime.timedelta(hours=1)  # include the current hour
        machines = Machine.objects.all()
        if options["machine"]:
            machines = machines.filter(pk=options["machine"])
        total = 0
        for machine in machines:
            total += calculate_machine(machine, start, end)
        self.stdout.write(f"Calculated {total} machine-hours from {start:%Y-%m-%d %H:%M} UTC.")
