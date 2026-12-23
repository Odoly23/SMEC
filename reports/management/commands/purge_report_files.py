from django.conf import settings
from django.core.management.base import BaseCommand

from reports.services import purge_old_files


class Command(BaseCommand):
    help = (
        "Delete generated report files older than --days. The request record stays, without the file. "
        "Run daily from cron."
    )

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=settings.REPORT_RETENTION_DAYS)

    def handle(self, *args, **options):
        removed = purge_old_files(options["days"])
        self.stdout.write(f"Removed {removed} report file(s) older than {options['days']} day(s).")
