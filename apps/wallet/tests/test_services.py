from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.processes import services as process_services
from apps.processes.tests.factories import (
    ProcessFactory,
    ProcessRequirementFactory,
    ProcessSourceFactory,
    ProcessStepFactory,
)
from apps.wallet import services
from apps.wallet.models import WalletItem

from .factories import WalletItemFactory

Category = WalletItem.Category


class MaskReferenceTests(TestCase):
    def test_long_values_show_only_the_last_four(self):
        self.assertEqual(services.mask_reference("27-01-74-01234"), "•••• 1234")

    def test_spaces_are_ignored(self):
        self.assertEqual(services.mask_reference("1234 5678 9012"), "•••• 9012")

    def test_short_values_are_fully_masked(self):
        self.assertEqual(services.mask_reference("123456"), "••••••")

    def test_empty_value_stays_empty(self):
        self.assertEqual(services.mask_reference(""), "")


class FilteringTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.license = WalletItemFactory(user=self.user, category=Category.LICENSE, title="Driving license")
        self.ticket = WalletItemFactory(user=self.user, category=Category.TICKET, title="Bus ticket", issuer="Greenline")
        WalletItemFactory(title="Someone else's item")

    def test_only_the_users_own_items_are_returned(self):
        self.assertEqual(set(services.filter_items(self.user)), {self.license, self.ticket})

    def test_filters_by_category(self):
        self.assertEqual(list(services.filter_items(self.user, category=Category.TICKET)), [self.ticket])

    def test_search_matches_title_and_issuer_case_insensitively(self):
        self.assertEqual(list(services.filter_items(self.user, query="DRIVING")), [self.license])
        self.assertEqual(list(services.filter_items(self.user, query="greenline")), [self.ticket])

    def test_pinned_items_sort_first(self):
        self.ticket.is_pinned = True
        self.ticket.save()
        self.assertEqual(services.filter_items(self.user).first(), self.ticket)

    def test_invalid_category_is_ignored(self):
        self.assertEqual(services.valid_category("not-a-category"), "")
        self.assertEqual(services.valid_category(Category.TICKET), Category.TICKET)

    def test_category_filters_include_counts_and_encode_the_query(self):
        filters = services.get_category_filters(self.user, "/en/wallet/", Category.TICKET, "a b&c")

        self.assertEqual(filters[0]["label"], "All")
        self.assertEqual(filters[0]["count"], 2)
        ticket_filter = next(f for f in filters if f["key"] == Category.TICKET)
        self.assertTrue(ticket_filter["active"])
        self.assertIn("q=a+b%26c", ticket_filter["url"])
        self.assertNotIn(Category.RECEIPT, [f["key"] for f in filters])


class PinningTests(TestCase):
    def test_toggle_pin_flips_and_persists(self):
        item = WalletItemFactory()

        self.assertTrue(services.toggle_pin(item))
        item.refresh_from_db()
        self.assertTrue(item.is_pinned)
        self.assertFalse(services.toggle_pin(item))

    def test_pinned_and_recent_lists(self):
        user = UserFactory()
        pinned = WalletItemFactory(user=user, is_pinned=True)
        older = WalletItemFactory(user=user)
        newer = WalletItemFactory(user=user)

        self.assertEqual(list(services.get_pinned_items(user)), [pinned])
        self.assertEqual(list(services.get_recent_unpinned_items(user)), [newer, older])


class ItemLimitTests(TestCase):
    def test_limit_is_enforced_per_user(self):
        user = UserFactory()
        WalletItemFactory(user=user)
        WalletItemFactory(user=user)

        with patch.object(services, "MAX_ITEMS_PER_USER", 2):
            self.assertTrue(services.user_has_reached_item_limit(user))
            self.assertFalse(services.user_has_reached_item_limit(UserFactory()))


class ExpiryTests(TestCase):
    def test_expiring_items_include_expired_and_soon_but_not_later_or_undated(self):
        user = UserFactory()
        today = timezone.localdate()
        expired = WalletItemFactory(user=user, expiry_date=today - timedelta(days=2))
        soon = WalletItemFactory(user=user, expiry_date=today + timedelta(days=10))
        WalletItemFactory(user=user, expiry_date=today + timedelta(days=90))
        WalletItemFactory(user=user)

        self.assertEqual(list(services.get_expiring_items(user)), [expired, soon])


class QrTests(TestCase):
    def test_renders_an_inline_svg(self):
        svg = services.render_qr_svg("https://example.com/ticket/1")
        self.assertTrue(str(svg).startswith("<svg"))
        self.assertIn("viewBox", svg)

    def test_payload_text_never_appears_in_the_markup(self):
        svg = str(services.render_qr_svg("<script>alert(1)</script>"))
        self.assertNotIn("<script", svg)
        self.assertNotIn("alert", svg)

    def test_oversized_payload_is_reported_as_not_encodable(self):
        self.assertTrue(services.qr_is_encodable("hello"))
        self.assertFalse(services.qr_is_encodable("x" * 5000))


class ProcessChecklistTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        publisher = UserFactory()
        self.process = ProcessFactory(title="Apply for a passport")
        self.step_one = ProcessStepFactory(process=self.process, order=1, title="Book an appointment")
        ProcessStepFactory(process=self.process, order=2, title="Visit the office")
        ProcessRequirementFactory(process=self.process, order=1, name="Citizenship copy")
        ProcessSourceFactory(process=self.process)
        process_services.publish_new_version(self.process, publisher)
        self.progress = process_services.start_tracking(self.user, self.process, None)

    def test_snapshot_reflects_checked_and_unchecked_items(self):
        process_services.toggle_step_progress(self.progress, self.step_one)

        text = services.build_process_checklist_text(self.progress)

        self.assertIn("[x] 1. Book an appointment", text)
        self.assertIn("[ ] 2. Visit the office", text)
        self.assertIn("[ ] Citizenship copy", text)
        self.assertTrue(text.startswith("Status:"))

    def test_creates_a_generated_document_linked_to_the_process(self):
        item = services.create_process_checklist_item(self.user, self.progress)

        self.assertEqual(item.category, Category.GENERATED_DOCUMENT)
        self.assertEqual(item.process, self.process)
        self.assertEqual(item.title, "Apply for a passport checklist")
        self.assertIn("Visit the office", item.notes)
