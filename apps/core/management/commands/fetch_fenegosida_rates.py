from django.core.management.base import BaseCommand

from apps.core.fenegosida_client import fetch_and_store_recent


class Command(BaseCommand):
    help = (
        "Fetch today's gold/silver rates and the 7-day history from FENEGOSIDA's dashboard "
        "API and upsert them into the database. Safe to run repeatedly (e.g. 3x daily from "
        "cron, around 11:00/14:00/17:00 Nepal time, when FENEGOSIDA tends to republish rates) "
        "- existing rows are updated, nothing is ever deleted on failure."
    )

    def handle(self, *args, **options):
        ok, stored, error = fetch_and_store_recent()
        if not ok:
            self.stderr.write(self.style.ERROR(f"FENEGOSIDA fetch failed, existing data left untouched: {error}"))
            return
        self.stdout.write(self.style.SUCCESS(f"Stored/updated {stored} metal rate rows."))
