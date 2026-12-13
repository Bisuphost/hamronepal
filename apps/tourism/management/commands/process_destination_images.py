from django.core.management.base import BaseCommand

from apps.core.images import ensure_responsive_variants
from apps.tourism.models import Destination, DestinationCategory


class Command(BaseCommand):
    help = "Generate responsive WebP/AVIF variants for existing destination and category photos, keeping the originals untouched."

    def handle(self, *args, **options):
        processed = 0
        failed = 0

        for category in DestinationCategory.objects.exclude(image=""):
            if ensure_responsive_variants(category.image):
                processed += 1
            else:
                failed += 1
                self.stderr.write(f"Could not process category image: {category.image.name}")

        for destination in Destination.objects.exclude(image=""):
            if ensure_responsive_variants(destination.image):
                processed += 1
            else:
                failed += 1
                self.stderr.write(f"Could not process destination image: {destination.image.name}")

        self.stdout.write(self.style.SUCCESS(f"Processed {processed} image(s), {failed} failed."))
