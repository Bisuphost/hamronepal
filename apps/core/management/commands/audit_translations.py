from django.core.management.base import BaseCommand

from apps.core.translation_audit import missing_translation
from apps.processes.models import Process
from apps.tourism.models import Destination, DestinationCategory


class Command(BaseCommand):
    help = (
        "List published content records whose Nepali translation is missing "
        "(title, summary or description). These are automatically noindexed "
        "on /np/ until translated - see apps/core/translation_audit.py."
    )

    def handle(self, *args, **options):
        found = False

        for process in Process.objects.filter(status=Process.Status.PUBLISHED):
            if missing_translation(process):
                found = True
                self.stdout.write(f"process: {process.slug}")

        for destination in Destination.objects.filter(status=Destination.Status.PUBLISHED):
            if missing_translation(destination):
                found = True
                self.stdout.write(f"destination: {destination.slug}")

        for category in DestinationCategory.objects.all():
            if missing_translation(category, fields=("name", "description")):
                found = True
                self.stdout.write(f"destination category: {category.slug}")

        if not found:
            self.stdout.write(self.style.SUCCESS("No untranslated published content found."))
