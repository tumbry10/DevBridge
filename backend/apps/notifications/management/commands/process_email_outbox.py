from django.core.management.base import BaseCommand

from apps.notifications.services import process_outbox_batch


class Command(BaseCommand):
    help = "Process queued EmailOutbox rows and deliver pending emails."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=50,
            help="Maximum number of queued emails to process in one run.",
        )

    def handle(self, *args, **options):
        counts = process_outbox_batch(limit=options["limit"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Email outbox processed: sent={counts['sent']}, "
                f"retried={counts['retried']}, failed={counts['failed']}"
            )
        )

