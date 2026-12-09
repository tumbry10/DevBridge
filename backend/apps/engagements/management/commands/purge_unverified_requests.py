from django.core.management.base import BaseCommand

from apps.engagements.services import purge_unverified_requests


class Command(BaseCommand):
    help = "Purge UNVERIFIED guest service requests older than 7 days."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=7,
            help="Age threshold in days for purging unverified guest requests.",
        )

    def handle(self, *args, **options):
        count = purge_unverified_requests(older_than_days=options["days"])
        self.stdout.write(self.style.SUCCESS(f"Purged {count} unverified guest request(s)."))
