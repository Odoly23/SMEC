from django.core.management.base import BaseCommand

from notifications.delivery import deliver, pending_queue


class Command(BaseCommand):
    help = (
        "Send queued email and Telegram notifications. Run every minute from cron. "
        "Use flock so two runs never send the same message twice."
    )

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=200, help="Most messages to try in one run.")

    def handle(self, *args, **options):
        sent = failed = 0
        for notification in list(pending_queue(options["limit"])):
            if deliver(notification):
                sent += 1
            else:
                failed += 1
        self.stdout.write(f"Sent {sent}; failed attempts {failed}.")
