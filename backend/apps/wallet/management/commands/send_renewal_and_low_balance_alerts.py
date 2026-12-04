from django.core.management.base import BaseCommand
from common.notifications import run_1week_renewal_and_low_balance_notifications


class Command(BaseCommand):
    help = "Sends 1-week advance renewal reminders and low wallet balance notification emails."

    def handle(self, *args, **options):
        summary = run_1week_renewal_and_low_balance_notifications()
        self.stdout.write(
            self.style.SUCCESS(
                f"Completed notifications: renewal_reminders_sent={summary['renewal_reminders_sent']}, "
                f"low_balance_alerts_sent={summary['low_balance_alerts_sent']}"
            )
        )
