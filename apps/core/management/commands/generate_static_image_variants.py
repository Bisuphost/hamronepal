from django.core.management.base import BaseCommand

from apps.core.images import ensure_static_image_variants

STATIC_IMAGE_PATHS = (
    "img/bgnew.jpg",
)


class Command(BaseCommand):
    help = (
        "Generate responsive WebP/AVIF variants for static (non-uploaded) site images, such as "
        "the homepage hero photo. Re-run this after replacing one of those files, then "
        "collectstatic, to pick up the new size and variants."
    )

    def handle(self, *args, **options):
        processed = 0
        failed = 0

        for relative_path in STATIC_IMAGE_PATHS:
            if ensure_static_image_variants(relative_path):
                processed += 1
            else:
                failed += 1
                self.stderr.write(f"Could not process static image: {relative_path}")

        self.stdout.write(self.style.SUCCESS(f"Processed {processed} image(s), {failed} failed."))
