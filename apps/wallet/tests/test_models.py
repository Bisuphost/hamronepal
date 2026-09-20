from datetime import timedelta

from django.db import connection
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.wallet.models import WalletItem

from .base import PrivateMediaTestCase, make_pdf, make_png
from .factories import WalletItemFactory


def raw_column(item, column):
    with connection.cursor() as cursor:
        cursor.execute(f"select {column} from wallet_walletitem where id = %s", [item.id])
        return cursor.fetchone()[0]


class WalletItemModelTests(PrivateMediaTestCase):
    def test_str_is_the_title(self):
        self.assertEqual(str(WalletItemFactory(title="Driving license")), "Driving license")

    def test_sensitive_fields_are_encrypted_at_rest(self):
        item = WalletItemFactory(
            reference_number="27-01-74-01234", qr_payload="https://example.com/t/99", notes="private note"
        )

        for column, plain in (
            ("reference_number", "27-01-74-01234"),
            ("qr_payload", "https://example.com/t/99"),
            ("notes", "private note"),
        ):
            stored = raw_column(item, column)
            self.assertNotIn(plain, stored)
            self.assertTrue(stored.startswith("gAAAA"))

    def test_sensitive_fields_round_trip_through_the_orm(self):
        item = WalletItemFactory(reference_number="27-01-74-01234", notes="line one\nline two")
        item.refresh_from_db()
        self.assertEqual(item.reference_number, "27-01-74-01234")
        self.assertEqual(item.notes, "line one\nline two")

    def test_blank_sensitive_fields_stay_blank(self):
        item = WalletItemFactory()
        item.refresh_from_db()
        self.assertEqual(item.reference_number, "")
        self.assertEqual(raw_column(item, "reference_number"), "")

    def test_expiry_states(self):
        today = timezone.localdate()
        expired = WalletItemFactory(expiry_date=today - timedelta(days=1))
        soon = WalletItemFactory(expiry_date=today + timedelta(days=30))
        later = WalletItemFactory(expiry_date=today + timedelta(days=31))
        none = WalletItemFactory()

        self.assertTrue(expired.is_expired)
        self.assertFalse(expired.is_expiring_soon)
        self.assertTrue(soon.is_expiring_soon)
        self.assertFalse(later.is_expiring_soon)
        self.assertIsNone(none.days_until_expiry)
        self.assertFalse(none.is_expired)

    def test_uploaded_file_gets_an_unguessable_name_under_the_owners_folder(self):
        item = WalletItemFactory(file=make_png("My Citizenship Front.PNG"))

        self.assertTrue(item.file.name.startswith(f"wallet/{item.user_id}/"))
        self.assertTrue(item.file.name.endswith(".png"))
        self.assertNotIn("Citizenship", item.file.name)

    def test_file_type_helpers(self):
        image_item = WalletItemFactory(file=make_png())
        pdf_item = WalletItemFactory(file=make_pdf())
        empty_item = WalletItemFactory()

        self.assertTrue(image_item.has_image_file)
        self.assertTrue(pdf_item.has_pdf_file)
        self.assertFalse(empty_item.has_image_file or empty_item.has_pdf_file)

    def test_deleting_an_item_deletes_its_file(self):
        item = WalletItemFactory(file=make_png())
        storage, name = item.file.storage, item.file.name
        self.assertTrue(storage.exists(name))

        item.delete()

        self.assertFalse(storage.exists(name))

    def test_deleting_a_user_deletes_their_files(self):
        user = UserFactory()
        item = WalletItemFactory(user=user, file=make_png())
        storage, name = item.file.storage, item.file.name

        user.delete()

        self.assertFalse(WalletItem.objects.filter(pk=item.pk).exists())
        self.assertFalse(storage.exists(name))
