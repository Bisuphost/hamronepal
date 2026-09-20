import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image


def make_png(name="card.png", size=(2, 2)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color="blue").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def make_pdf(name="policy.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF", content_type="application/pdf")


class PrivateMediaTestCase(TestCase):
    def setUp(self):
        super().setUp()
        self.private_media_dir = tempfile.mkdtemp()
        override = override_settings(PRIVATE_MEDIA_ROOT=self.private_media_dir)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.private_media_dir, True)
