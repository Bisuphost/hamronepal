from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import TestCase
from PIL import Image

from apps.core.images import RESPONSIVE_WIDTHS, ensure_responsive_variants, get_responsive_image_data
from apps.tourism.tests.factories import DestinationFactory


def _jpeg(width, height):
    buffer = BytesIO()
    Image.new("RGB", (width, height), color=(10, 20, 30)).save(buffer, format="JPEG", quality=90)
    buffer.seek(0)
    return ContentFile(buffer.read())


class ResponsiveImagePipelineTests(TestCase):
    def setUp(self):
        self.destination = DestinationFactory()
        self.addCleanup(self._cleanup_generated_files)

    def _cleanup_generated_files(self):
        if self.destination.image:
            name = self.destination.image.name
            if default_storage.exists(name):
                default_storage.delete(name)
            for width in RESPONSIVE_WIDTHS:
                for ext in ("avif", "webp"):
                    base = name.rsplit(".", 1)[0]
                    variant = f"{base}-{width}w.{ext}"
                    if default_storage.exists(variant):
                        default_storage.delete(variant)

    def test_generates_variants_at_every_applicable_width(self):
        self.destination.image.save("wide.jpg", _jpeg(1920, 1080), save=True)

        info = ensure_responsive_variants(self.destination.image)

        self.assertEqual(info["original_width"], 1920)
        self.assertEqual(len(info["variants"]), len(RESPONSIVE_WIDTHS) * 2)

    def test_skips_widths_wider_than_the_original(self):
        self.destination.image.save("small.jpg", _jpeg(600, 400), save=True)

        info = ensure_responsive_variants(self.destination.image)

        generated_widths = {width for width, _ext, _mime, _name in info["variants"]}
        self.assertEqual(generated_widths, {480})

    def test_is_idempotent(self):
        self.destination.image.save("wide.jpg", _jpeg(1920, 1080), save=True)

        first = ensure_responsive_variants(self.destination.image)
        second = ensure_responsive_variants(self.destination.image)

        self.assertEqual(sorted(first["variants"]), sorted(second["variants"]))

    def test_responsive_image_data_includes_avif_and_webp_sources(self):
        self.destination.image.save("wide.jpg", _jpeg(1920, 1080), save=True)

        data = get_responsive_image_data(self.destination.image)

        mime_types = {source["type"] for source in data["sources"]}
        self.assertEqual(mime_types, {"image/avif", "image/webp"})
        self.assertEqual(data["width"], 1920)
        self.assertEqual(data["height"], 1080)

    def test_no_image_returns_none(self):
        self.assertIsNone(get_responsive_image_data(self.destination.image))
