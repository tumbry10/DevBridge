from django.core.management.base import BaseCommand

from apps.proposals.services import expire_overdue_proposals


class Command(BaseCommand):
    help = "Mark overdue SENT proposals as EXPIRED and move requests to LOST if no other open proposal exists."

    def handle(self, *args, **options):
        result = expire_overdue_proposals()
        self.stdout.write(
            self.style.SUCCESS(
                f"Proposals expired: {result['expired']}, requests moved to LOST: {result['requests_lost']}"
            )
        )
