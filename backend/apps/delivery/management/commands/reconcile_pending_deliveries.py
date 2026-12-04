from django.core.management.base import BaseCommand

from apps.delivery.reconciliation import DeliveryReconciliationService


class Command(BaseCommand):
    help = "Settles stale UNKNOWN delivery attempts and releases orphaned wallet reservations."

    def add_arguments(self, parser):
        parser.add_argument(
            "--stale-minutes",
            type=int,
            default=10,
            help="Age threshold in minutes before UNKNOWN attempts are auto-released (default: 10).",
        )

    def handle(self, *args, **options):
        summary = DeliveryReconciliationService.reconcile_stale_unknown_attempts(
            stale_minutes=options["stale_minutes"]
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Reconciliation completed: checked={summary['checked']}, "
                f"released={summary['released']}, skipped={summary['skipped']}"
            )
        )
