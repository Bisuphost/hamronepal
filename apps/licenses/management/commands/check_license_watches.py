import time

from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.template.loader import render_to_string
from django.utils import timezone

from apps.licenses import services
from apps.licenses.models import LicenseWatch

API_CALL_DELAY_SECONDS = 4


class Command(BaseCommand):
    help = (
        "Checks pending license watches against the license status API and emails anyone "
        "whose license has been printed since they signed up. Intended to be invoked on a "
        "schedule by an external cron (this project has no in-process scheduler)."
    )

    def handle(self, *args, **options):
        pending_numbers = list(
            LicenseWatch.objects.filter(is_active=True).values_list("license_number", flat=True).distinct()
        )
        notified_count = 0

        for index, license_number in enumerate(pending_numbers):
            if index:
                time.sleep(API_CALL_DELAY_SECONDS)

            result = services.check_license(license_number)
            if not result.ok:
                self.stderr.write(f"{license_number}: {result.error}")
                continue
            if not result.is_ready:
                continue

            watches = LicenseWatch.objects.filter(license_number=license_number, is_active=True).select_related(
                "user"
            )
            for watch in watches:
                send_mail(
                    subject="Your Nepal driving license is ready",
                    message=render_to_string(
                        "licenses/email/license_ready.txt",
                        {"watch": watch, "license_data": result.data},
                    ),
                    from_email=None,
                    recipient_list=[watch.user.email],
                )
                watch.is_active = False
                watch.notified_at = timezone.now()
                watch.save(update_fields=["is_active", "notified_at"])
                notified_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Checked {len(pending_numbers)} license number(s), notified {notified_count} watcher(s)."
            )
        )
