from django.core.management.base import BaseCommand

from apps.core.nrb_client import DEFAULT_LOOKBACK_DAYS, fetch_and_store_recent


class Command(BaseCommand):
    help = (
        "Fetch the last 7 days of official buy/sell rates from the Nepal Rastra Bank forex "
        "API and upsert them into the database. Safe to run daily (e.g. from cron or a "
        "systemd timer) - existing rows are updated, nothing is ever deleted on failure."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=DEFAULT_LOOKBACK_DAYS,
            help="How many days back to fetch (default: %(default)s).",
        )

    def handle(self, *args, **options):
        ok, stored, error = fetch_and_store_recent(days=options["days"])
        if not ok:
            self.stderr.write(self.style.ERROR(f"NRB fetch failed, existing data left untouched: {error}"))
            return
        self.stdout.write(self.style.SUCCESS(f"Stored/updated {stored} exchange rate rows."))
