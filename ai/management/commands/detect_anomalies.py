import datetime

from django.core.management.base import BaseCommand
from django.urls import reverse
from django.utils import timezone

from notifications.services import notify, recipients_for_admins

from ai.analytics import detect_anomalies, current_hour_start, machines_with_energy, save_new_anomalies
from monitoring.energy import local_floor
from monitoring.models import PeriodType


class Command(BaseCommand):
    help = (
        "Look for unusual energy use in the last --hours completed hours and notify administrators and managers "
        "about new anomalies. Run it hourly, after calculate_energy."
    )

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24)

    def handle(self, *args, **options):
        end = current_hour_start()  # the current hour is not complete yet
        start = end - datetime.timedelta(hours=options["hours"])
        candidates = []
        for machine in machines_with_energy():
            candidates.extend(detect_anomalies(machine, start, end))
        new = save_new_anomalies(candidates)

        recipients = list(recipients_for_admins())
        url = reverse("ai:anomalies")
        for item in new:
            hour = timezone.localtime(item.detected_at).strftime("%Y-%m-%d %H:%M")
            notify(
                recipients, "energy_anomaly",
                {
                    "machine": item.machine.name,
                    "actual": str(item.actual_kwh.normalize()),
                    "expected": str(item.expected_kwh.normalize()),
                    "hour": hour,
                },
                url=url,
            )
        self.stdout.write(f"{len(new)} new anomaly(ies) in the last {options['hours']} hours.")
