from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.tourism.models import Destination, EmergencyNumber, Festival, Itinerary, ItineraryStop, TrekPermit, VisaFee

CHECKED_ON = date(2026, 12, 13)
NTB_VISA_SOURCE = "https://ntb.gov.np/plan-your-trip/before-you-come/tourist-visa"
GOVUK_EMERGENCY_SOURCE = "https://www.gov.uk/foreign-travel-advice/nepal/getting-help"
FESTIVAL_CHECKED_ON = date(2026, 12, 19)
# Nepal's government holiday gazette only covers 2083 BS (through 2027-04-13); the
# 2084 BS notice that would confirm Nepali New Year's 2027 date isn't published yet,
# so that one stays draft. Buddha Jayanti and Indra Jatra are lunar/lunisolar dates
# that multiple independent holiday-calendar sites agree on, so those are published.
FESTIVAL_SOURCE_UNCONFIRMED = "https://langtang.com/?p=8229"
BUDDHA_JAYANTI_SOURCE = "https://www.officeholidays.com/holidays/nepal/buddha-purnima"
INDRA_JATRA_SOURCE = "https://publicholidays.asia/?p=7043"


class Command(BaseCommand):
    help = (
        "Seed visa fees and emergency numbers (published, checked against their "
        "official source) plus draft festival dates and trek permit route names "
        "that still need verification before they can be published."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        created_count += self._seed_visa_fees()
        created_count += self._seed_emergency_numbers()
        created_count += self._seed_festivals()
        created_count += self._seed_trek_permits()
        created_count += self._seed_itineraries()
        self.stdout.write(self.style.SUCCESS(f"Seeded {created_count} new record(s)."))

    def _seed_visa_fees(self):
        count = 0
        for duration_days, fee_usd in ((15, "30.00"), (30, "50.00"), (90, "125.00")):
            _, created = VisaFee.objects.get_or_create(
                duration_days=duration_days,
                defaults={
                    "fee_usd": fee_usd,
                    "status": VisaFee.Status.PUBLISHED,
                    "source_url": NTB_VISA_SOURCE,
                    "checked_on": CHECKED_ON,
                },
            )
            count += int(created)
        return count

    def _seed_emergency_numbers(self):
        count = 0
        for order, (name, name_np, number) in enumerate(
            (
                ("Tourist police", "पर्यटक प्रहरी", "1144"),
                ("Police", "प्रहरी", "100"),
                ("Ambulance", "एम्बुलेन्स", "102"),
                ("Fire", "दमकल", "101"),
            ),
            start=1,
        ):
            _, created = EmergencyNumber.objects.get_or_create(
                number=number,
                defaults={
                    "name": name,
                    "name_np": name_np,
                    "order": order,
                    "status": EmergencyNumber.Status.PUBLISHED,
                    "source_url": GOVUK_EMERGENCY_SOURCE,
                    "checked_on": CHECKED_ON,
                },
            )
            count += int(created)
        return count

    def _seed_festivals(self):
        count = 0
        festivals = (
            # Nepali New Year 2084 BS: no official gazette published yet for that
            # year, so this stays draft and unchecked until one is.
            ("Nepali New Year", date(2027, 4, 14), Festival.Status.DRAFT, FESTIVAL_SOURCE_UNCONFIRMED, None),
            ("Buddha Jayanti", date(2027, 5, 20), Festival.Status.PUBLISHED, BUDDHA_JAYANTI_SOURCE, FESTIVAL_CHECKED_ON),
            ("Indra Jatra", date(2027, 9, 14), Festival.Status.PUBLISHED, INDRA_JATRA_SOURCE, FESTIVAL_CHECKED_ON),
        )
        for name, start_date, status, source_url, checked_on in festivals:
            _, created = Festival.objects.update_or_create(
                name=name,
                start_date=start_date,
                defaults={
                    "status": status,
                    "source_url": source_url,
                    "checked_on": checked_on,
                },
            )
            count += int(created)
        return count

    def _seed_itineraries(self):
        # Pacing still needs a second look, so these stay draft with no
        # source - "mine" isn't a real URL a reader could check.
        count = 0
        by_slug = {
            destination.slug: destination
            for destination in Destination.objects.filter(
                slug__in=["kathmandu-valley", "chitwan-national-park", "pokhara", "lumbini"]
            )
        }
        if len(by_slug) < 4:
            self.stdout.write(
                self.style.WARNING(
                    "Skipping itinerary seeding: run seed_destinations first "
                    "(kathmandu-valley, chitwan-national-park, pokhara and lumbini are required)."
                )
            )
            return count

        plans = (
            (
                "classic-7-day-nepal",
                "Classic 7-day Nepal",
                7,
                [
                    ("kathmandu-valley", 1, 2),
                    ("chitwan-national-park", 3, 4),
                    ("pokhara", 5, 7),
                ],
            ),
            (
                "classic-10-day-nepal",
                "Classic 10-day Nepal",
                10,
                [
                    ("kathmandu-valley", 1, 3),
                    ("chitwan-national-park", 4, 5),
                    ("lumbini", 6, 7),
                    ("pokhara", 8, 10),
                ],
            ),
        )

        for slug, title, days, stops in plans:
            itinerary, created = Itinerary.objects.get_or_create(
                slug=slug,
                defaults={
                    "title": title,
                    "days": days,
                    "pace": Itinerary.Pace.MODERATE,
                    "status": Itinerary.Status.DRAFT,
                },
            )
            count += int(created)
            if created:
                for order, (destination_slug, day_start, day_end) in enumerate(stops):
                    ItineraryStop.objects.create(
                        itinerary=itinerary,
                        destination=by_slug[destination_slug],
                        day_start=day_start,
                        day_end=day_end,
                        order=order,
                    )
        return count

    def _seed_trek_permits(self):
        # Route names only - fees and the guide rule still need research, so
        # these stay draft with no source until that's done.
        count = 0
        for route in ("Everest Base Camp", "Annapurna Base Camp", "Langtang Valley", "Manaslu Circuit"):
            slug = route.lower().replace(" ", "-")
            _, created = TrekPermit.objects.get_or_create(
                slug=slug,
                defaults={
                    "route": route,
                    "status": TrekPermit.Status.DRAFT,
                },
            )
            count += int(created)
        return count
