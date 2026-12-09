from getpass import getpass

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.services import create_engineer_account
from apps.core.exceptions import DomainError


class Command(BaseCommand):
    help = "Provision the single DevBridge engineer account (role=ENGINEER, staff, superuser)."

    def add_arguments(self, parser):
        parser.add_argument("--email", type=str, help="Engineer email address")
        parser.add_argument("--password", type=str, help="Engineer password")
        parser.add_argument("--display-name", type=str, help="Engineer public display name")

    def handle(self, *args, **options):
        email = options.get("email") or input("Engineer email: ").strip()
        display_name = options.get("display_name") or input("Display name: ").strip()
        password = options.get("password")

        if not password:
            password = getpass("Password: ")
            confirm = getpass("Confirm password: ")
            if password != confirm:
                raise CommandError("Passwords do not match.")

        try:
            user = create_engineer_account(
                email=email,
                password=password,
                display_name=display_name,
            )
        except DomainError as exc:
            raise CommandError(exc.message) from exc

        self.stdout.write(
            self.style.SUCCESS(f"Engineer account provisioned: {user.email} ({user.public_id})")
        )
