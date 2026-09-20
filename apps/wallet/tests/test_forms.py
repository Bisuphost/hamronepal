from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.tests.factories import UserFactory
from apps.wallet import services, validators
from apps.wallet.forms import WalletItemForm
from apps.wallet.models import WalletItem

from .base import PrivateMediaTestCase, make_pdf, make_png
from .factories import WalletItemFactory

Category = WalletItem.Category


class WalletItemFormTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()

    def build(self, data=None, files=None, instance=None):
        payload = {"category": Category.OTHER, "title": "Something"}
        payload.update(data or {})
        return WalletItemForm(payload, files or {}, instance=instance, user=self.user)

    def test_only_a_title_is_required(self):
        form = self.build()
        self.assertTrue(form.is_valid(), form.errors)

    def test_missing_title_is_rejected(self):
        form = self.build({"title": ""})
        self.assertFalse(form.is_valid())
        self.assertIn("title", form.errors)

    def test_save_assigns_the_owner(self):
        item = self.build({"title": "Passport"}).save()
        self.assertEqual(item.user, self.user)

    def test_qr_category_needs_content_or_a_file(self):
        form = self.build({"category": Category.QR_CODE})
        self.assertFalse(form.is_valid())
        self.assertIn("qr_payload", form.errors)

    def test_qr_category_accepts_content(self):
        self.assertTrue(self.build({"category": Category.QR_CODE, "qr_payload": "hello"}).is_valid())

    def test_qr_category_accepts_a_picture_instead(self):
        form = self.build({"category": Category.QR_CODE}, {"file": make_png()})
        self.assertTrue(form.is_valid(), form.errors)

    def test_reference_category_needs_a_number(self):
        form = self.build({"category": Category.REFERENCE_NUMBER})
        self.assertFalse(form.is_valid())
        self.assertIn("reference_number", form.errors)

    def test_qr_content_too_long_for_a_code_is_rejected_with_a_friendly_error(self):
        with patch.object(services, "qr_is_encodable", return_value=False):
            form = self.build({"qr_payload": "anything"})
            self.assertFalse(form.is_valid())
        self.assertIn("too long", form.errors["qr_payload"][0])

    def test_expiry_before_issue_date_is_rejected(self):
        form = self.build({"issued_date": "2026-06-01", "expiry_date": "2026-01-01"})
        self.assertFalse(form.is_valid())
        self.assertIn("expiry_date", form.errors)

    def test_a_full_wallet_blocks_new_items_but_not_edits(self):
        existing = WalletItemFactory(user=self.user)
        with patch.object(services, "MAX_ITEMS_PER_USER", 1):
            self.assertFalse(self.build({"title": "One too many"}).is_valid())
            self.assertTrue(self.build({"title": "Renamed"}, instance=existing).is_valid())

    def test_bad_extension_is_rejected(self):
        upload = SimpleUploadedFile("evil.html", b"<script>alert(1)</script>", content_type="text/html")
        form = self.build(files={"file": upload})
        self.assertFalse(form.is_valid())
        self.assertIn("file", form.errors)

    def test_png_extension_with_non_image_content_is_rejected(self):
        upload = SimpleUploadedFile("card.png", b"definitely not a png", content_type="image/png")
        self.assertFalse(self.build(files={"file": upload}).is_valid())

    def test_extension_that_disagrees_with_the_real_format_is_rejected(self):
        png = make_png("card.jpg")
        self.assertFalse(self.build(files={"file": png}).is_valid())

    def test_fake_pdf_is_rejected(self):
        upload = SimpleUploadedFile("policy.pdf", b"not a pdf", content_type="application/pdf")
        self.assertFalse(self.build(files={"file": upload}).is_valid())

    def test_real_pdf_and_png_are_accepted(self):
        self.assertTrue(self.build(files={"file": make_pdf()}).is_valid())
        self.assertTrue(self.build(files={"file": make_png()}).is_valid())

    def test_oversized_file_is_rejected(self):
        with patch.object(validators, "MAX_WALLET_FILE_SIZE", 10):
            form = self.build(files={"file": make_png()})
            self.assertFalse(form.is_valid())
        self.assertIn("too large", form.errors["file"][0])

    def test_remove_file_deletes_it_from_storage(self):
        item = WalletItemFactory(user=self.user, file=make_png())
        storage, name = item.file.storage, item.file.name

        form = self.build({"title": item.title, "remove_file": "on"}, instance=item)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()

        item.refresh_from_db()
        self.assertFalse(item.file)
        self.assertFalse(storage.exists(name))

    def test_replacing_a_file_deletes_the_old_one(self):
        item = WalletItemFactory(user=self.user, file=make_png())
        storage, old_name = item.file.storage, item.file.name

        form = self.build({"title": item.title}, {"file": make_pdf()}, instance=item)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()

        item.refresh_from_db()
        self.assertNotEqual(item.file.name, old_name)
        self.assertTrue(item.file.name.endswith(".pdf"))
        self.assertFalse(storage.exists(old_name))
        self.assertTrue(storage.exists(item.file.name))

    def test_saving_without_a_new_file_keeps_the_existing_one(self):
        item = WalletItemFactory(user=self.user, file=make_png())
        name = item.file.name

        form = self.build({"title": "Renamed"}, instance=item)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()

        item.refresh_from_db()
        self.assertEqual(item.file.name, name)
