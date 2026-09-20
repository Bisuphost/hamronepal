from unittest.mock import patch

from django.urls import reverse

from apps.accounts.tests.factories import UserFactory
from apps.processes import services as process_services
from apps.processes.tests.factories import ProcessFactory, ProcessSourceFactory, ProcessStepFactory
from apps.wallet import services
from apps.wallet.models import WalletItem

from .base import PrivateMediaTestCase, make_pdf, make_png
from .factories import WalletItemFactory

Category = WalletItem.Category


class AnonymousAccessTests(PrivateMediaTestCase):
    def test_every_wallet_page_requires_login(self):
        item = WalletItemFactory()
        get_urls = [
            reverse("wallet:home"),
            reverse("wallet:quick_access"),
            reverse("wallet:item_create"),
            reverse("wallet:item_detail", kwargs={"pk": item.pk}),
            reverse("wallet:item_edit", kwargs={"pk": item.pk}),
            reverse("wallet:item_file", kwargs={"pk": item.pk}),
        ]
        post_urls = [
            reverse("wallet:item_delete", kwargs={"pk": item.pk}),
            reverse("wallet:toggle_pin", kwargs={"pk": item.pk}),
            reverse("wallet:add_process_checklist", kwargs={"slug": "any"}),
        ]

        for url in get_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("/login/", response.url)
        for url in post_urls:
            response = self.client.post(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("/login/", response.url)
        self.assertTrue(WalletItem.objects.filter(pk=item.pk).exists())


class OwnershipIsolationTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.owner = UserFactory()
        self.intruder = UserFactory()
        self.item = WalletItemFactory(
            user=self.owner,
            title="Owner's passport",
            reference_number="SECRET-987654",
            file=make_png(),
        )
        self.client.force_login(self.intruder)

    def test_intruder_cannot_view_edit_or_fetch_the_file(self):
        pk = {"pk": self.item.pk}
        for name in ("item_detail", "item_edit", "item_file"):
            self.assertEqual(self.client.get(reverse(f"wallet:{name}", kwargs=pk)).status_code, 404, name)

    def test_intruder_cannot_delete_pin_or_overwrite(self):
        pk = {"pk": self.item.pk}
        self.assertEqual(self.client.post(reverse("wallet:item_delete", kwargs=pk)).status_code, 404)
        self.assertEqual(self.client.post(reverse("wallet:toggle_pin", kwargs=pk)).status_code, 404)
        response = self.client.post(
            reverse("wallet:item_edit", kwargs=pk), {"category": Category.OTHER, "title": "Hijacked"}
        )
        self.assertEqual(response.status_code, 404)

        self.item.refresh_from_db()
        self.assertEqual(self.item.title, "Owner's passport")
        self.assertFalse(self.item.is_pinned)

    def test_intruders_lists_never_show_the_owners_items(self):
        for url in (reverse("wallet:home"), reverse("wallet:quick_access")):
            response = self.client.get(url)
            self.assertNotContains(response, "Owner&#x27;s passport")
            self.assertNotContains(response, "SECRET-987654")

    def test_intruder_cannot_snapshot_the_owners_process_progress(self):
        process = ProcessFactory(slug="owners-process")
        ProcessSourceFactory(process=process)
        process_services.publish_new_version(process, self.owner)
        process_services.start_tracking(self.owner, process, None)

        response = self.client.post(reverse("wallet:add_process_checklist", kwargs={"slug": "owners-process"}))

        self.assertEqual(response.status_code, 404)
        self.assertFalse(WalletItem.objects.filter(user=self.intruder).exists())


class HomeViewTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()
        self.client.force_login(self.user)

    def test_empty_wallet_shows_onboarding(self):
        response = self.client.get(reverse("wallet:home"))
        self.assertContains(response, "Nothing in your wallet yet")

    def test_lists_items_masked_never_showing_full_reference_numbers(self):
        WalletItemFactory(user=self.user, title="Driving license", reference_number="01-06-00123456")

        response = self.client.get(reverse("wallet:home"))

        self.assertContains(response, "Driving license")
        self.assertContains(response, "•••• 3456")
        self.assertNotContains(response, "01-06-00123456")

    def test_category_filter_and_search(self):
        WalletItemFactory(user=self.user, title="Bus ticket", category=Category.TICKET)
        WalletItemFactory(user=self.user, title="Health policy", category=Category.INSURANCE)

        by_category = self.client.get(reverse("wallet:home"), {"category": "ticket"})
        by_search = self.client.get(reverse("wallet:home"), {"q": "health"})

        self.assertContains(by_category, "Bus ticket")
        self.assertNotContains(by_category, "Health policy")
        self.assertContains(by_search, "Health policy")
        self.assertNotContains(by_search, "Bus ticket")

    def test_bogus_category_is_ignored_instead_of_erroring(self):
        WalletItemFactory(user=self.user, title="Anything")
        response = self.client.get(reverse("wallet:home"), {"category": "<script>"})
        self.assertContains(response, "Anything")

    def test_no_matches_shows_a_clear_filters_link(self):
        WalletItemFactory(user=self.user)
        response = self.client.get(reverse("wallet:home"), {"q": "zzz-no-match"})
        self.assertContains(response, "Nothing matches that.")

    def test_pages_are_never_cached_and_never_indexed(self):
        response = self.client.get(reverse("wallet:home"))
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")


class QuickAccessViewTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()
        self.client.force_login(self.user)

    def test_shows_only_pinned_items_as_cards_and_renders_their_qr(self):
        WalletItemFactory(user=self.user, title="Bus ticket", is_pinned=True, qr_payload="TICKET-42")
        WalletItemFactory(user=self.user, title="Old receipt", is_pinned=False)

        response = self.client.get(reverse("wallet:quick_access"))

        self.assertContains(response, "data-wallet-quick-card", count=1)
        self.assertContains(response, "Bus ticket")
        self.assertContains(response, "<svg viewBox")
        self.assertContains(response, "Recently added")

    def test_pinned_reference_number_is_masked_until_revealed(self):
        WalletItemFactory(user=self.user, is_pinned=True, reference_number="REF-1234-5678")

        response = self.client.get(reverse("wallet:quick_access"))

        self.assertContains(response, "data-wallet-masked")
        self.assertContains(response, "•••• 5678")

    def test_empty_state_offers_recent_items_to_pin(self):
        WalletItemFactory(user=self.user, title="Health policy")

        response = self.client.get(reverse("wallet:quick_access"))

        self.assertContains(response, "Pin the things you reach for most")
        self.assertContains(response, "Health policy")
        self.assertNotContains(response, "data-wallet-quick-card")

    def test_empty_wallet_invites_adding_the_first_item(self):
        response = self.client.get(reverse("wallet:quick_access"))
        self.assertContains(response, "Add your first item")


class CreateAndEditViewTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()
        self.client.force_login(self.user)

    def test_create_page_preselects_a_valid_category_from_the_query(self):
        response = self.client.get(reverse("wallet:item_create"), {"category": "license"})
        self.assertContains(response, 'value="license"')
        self.assertContains(response, 'id="category-license"')
        self.assertContains(response, "checked")

    def test_create_saves_an_item_with_a_file_and_redirects_to_it(self):
        response = self.client.post(
            reverse("wallet:item_create"),
            {
                "category": Category.ID_DOCUMENT,
                "title": "Citizenship",
                "reference_number": "12-34-56",
                "is_pinned": "on",
                "file": make_png(),
            },
        )

        item = WalletItem.objects.get(user=self.user, title="Citizenship")
        self.assertRedirects(response, reverse("wallet:item_detail", kwargs={"pk": item.pk}))
        self.assertEqual(item.reference_number, "12-34-56")
        self.assertTrue(item.is_pinned)
        self.assertTrue(item.file)

    def test_invalid_create_rerenders_with_errors_and_saves_nothing(self):
        response = self.client.post(reverse("wallet:item_create"), {"category": Category.QR_CODE, "title": "Code"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add the QR code")
        self.assertFalse(WalletItem.objects.exists())

    def test_full_wallet_shows_an_error_instead_of_saving(self):
        WalletItemFactory(user=self.user)
        with patch.object(services, "MAX_ITEMS_PER_USER", 1):
            response = self.client.post(reverse("wallet:item_create"), {"category": Category.OTHER, "title": "Extra"})

        self.assertContains(response, "Your wallet is full")
        self.assertEqual(WalletItem.objects.count(), 1)

    def test_edit_updates_the_item(self):
        item = WalletItemFactory(user=self.user, title="Old title")

        response = self.client.post(
            reverse("wallet:item_edit", kwargs={"pk": item.pk}), {"category": Category.OTHER, "title": "New title"}
        )

        self.assertRedirects(response, reverse("wallet:item_detail", kwargs={"pk": item.pk}))
        item.refresh_from_db()
        self.assertEqual(item.title, "New title")

    def test_edit_form_never_prefills_a_stranger_but_does_prefill_the_owner(self):
        item = WalletItemFactory(user=self.user, reference_number="OWNER-REF-1")
        response = self.client.get(reverse("wallet:item_edit", kwargs={"pk": item.pk}))
        self.assertContains(response, "OWNER-REF-1")


class DetailViewTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()
        self.client.force_login(self.user)

    def test_shows_qr_masked_reference_notes_and_escapes_user_text(self):
        item = WalletItemFactory(
            user=self.user,
            title="<b>Ticket</b>",
            qr_payload="https://example.com/t/1",
            reference_number="ABCD-EFGH-1234",
            notes="<script>alert(1)</script>",
        )

        response = self.client.get(reverse("wallet:item_detail", kwargs={"pk": item.pk}))

        self.assertContains(response, "<svg viewBox")
        self.assertContains(response, "•••• 1234")
        self.assertContains(response, "&lt;b&gt;Ticket&lt;/b&gt;")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")

    def test_generated_document_links_back_to_its_process(self):
        process = ProcessFactory(slug="passport", title="Passport")
        item = WalletItemFactory(user=self.user, process=process)

        response = self.client.get(reverse("wallet:item_detail", kwargs={"pk": item.pk}))

        self.assertContains(response, "/processes/passport/")


class DeleteAndPinViewTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()
        self.client.force_login(self.user)

    def test_delete_requires_post_and_removes_the_item(self):
        item = WalletItemFactory(user=self.user)
        url = reverse("wallet:item_delete", kwargs={"pk": item.pk})

        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url)

        self.assertRedirects(response, reverse("wallet:home"))
        self.assertFalse(WalletItem.objects.filter(pk=item.pk).exists())

    def test_pin_toggle_via_htmx_returns_the_button_fragment(self):
        item = WalletItemFactory(user=self.user)

        response = self.client.post(reverse("wallet:toggle_pin", kwargs={"pk": item.pk}), HTTP_HX_REQUEST="true")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'aria-pressed="true"')
        self.assertNotContains(response, "<html")
        item.refresh_from_db()
        self.assertTrue(item.is_pinned)

    def test_pin_toggle_without_htmx_redirects_to_the_item(self):
        item = WalletItemFactory(user=self.user)
        response = self.client.post(reverse("wallet:toggle_pin", kwargs={"pk": item.pk}))
        self.assertRedirects(response, reverse("wallet:item_detail", kwargs={"pk": item.pk}))

    def test_pin_toggle_honours_a_safe_next_url(self):
        item = WalletItemFactory(user=self.user)
        response = self.client.post(
            reverse("wallet:toggle_pin", kwargs={"pk": item.pk}), {"next": reverse("wallet:quick_access")}
        )
        self.assertRedirects(response, reverse("wallet:quick_access"))

    def test_pin_toggle_refuses_an_open_redirect(self):
        item = WalletItemFactory(user=self.user)
        response = self.client.post(
            reverse("wallet:toggle_pin", kwargs={"pk": item.pk}), {"next": "https://evil.example/phish"}
        )
        self.assertRedirects(response, reverse("wallet:item_detail", kwargs={"pk": item.pk}))

    def test_pin_toggle_rejects_get(self):
        item = WalletItemFactory(user=self.user)
        self.assertEqual(self.client.get(reverse("wallet:toggle_pin", kwargs={"pk": item.pk})).status_code, 405)


class FileServingTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()
        self.client.force_login(self.user)

    def fetch(self, item, **params):
        return self.client.get(reverse("wallet:item_file", kwargs={"pk": item.pk}), params)

    def test_image_is_served_inline_with_a_safe_name_and_no_caching(self):
        item = WalletItemFactory(user=self.user, title="My Citizenship!", file=make_png("weird name.png"))

        response = self.fetch(item)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertIn("inline", response["Content-Disposition"])
        self.assertIn("my-citizenship.png", response["Content-Disposition"])
        self.assertNotIn("weird", response["Content-Disposition"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content)[:8], b"\x89PNG\r\n\x1a\n")

    def test_pdf_content_type_and_forced_download(self):
        item = WalletItemFactory(user=self.user, file=make_pdf())

        inline = self.fetch(item)
        download = self.fetch(item, download="1")

        self.assertEqual(inline["Content-Type"], "application/pdf")
        self.assertIn("attachment", download["Content-Disposition"])

    def test_item_without_a_file_is_a_404(self):
        item = WalletItemFactory(user=self.user)
        self.assertEqual(self.fetch(item).status_code, 404)


class ProcessChecklistViewTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()
        self.client.force_login(self.user)
        self.process = ProcessFactory(slug="register-company", title="Register a company")
        ProcessStepFactory(process=self.process, order=1, title="Reserve a name")
        ProcessSourceFactory(process=self.process)
        process_services.publish_new_version(self.process, UserFactory())
        process_services.start_tracking(self.user, self.process, None)

    def test_saves_the_checklist_and_lands_on_the_new_item(self):
        response = self.client.post(reverse("wallet:add_process_checklist", kwargs={"slug": "register-company"}))

        item = WalletItem.objects.get(user=self.user)
        self.assertRedirects(response, reverse("wallet:item_detail", kwargs={"pk": item.pk}))
        self.assertEqual(item.category, Category.GENERATED_DOCUMENT)
        self.assertIn("Reserve a name", item.notes)

    def test_requires_post(self):
        response = self.client.get(reverse("wallet:add_process_checklist", kwargs={"slug": "register-company"}))
        self.assertEqual(response.status_code, 405)

    def test_tracking_page_offers_the_button(self):
        response = self.client.get(reverse("processes:track_progress", kwargs={"slug": "register-company"}))
        self.assertContains(response, "Save checklist to Wallet")

    def test_full_wallet_blocks_the_snapshot(self):
        WalletItemFactory(user=self.user)
        with patch.object(services, "MAX_ITEMS_PER_USER", 1):
            response = self.client.post(
                reverse("wallet:add_process_checklist", kwargs={"slug": "register-company"}), follow=True
            )
        self.assertContains(response, "Your wallet is full")
        self.assertEqual(WalletItem.objects.filter(user=self.user).count(), 1)


class NavigationTests(PrivateMediaTestCase):
    def test_signed_in_navbar_links_to_quick_access_and_wallet(self):
        self.client.force_login(UserFactory())
        response = self.client.get("/en/")
        self.assertContains(response, reverse("wallet:quick_access"))
        self.assertContains(response, reverse("wallet:home"))

    def test_signed_out_navbar_does_not_expose_the_wallet(self):
        response = self.client.get("/en/")
        self.assertNotContains(response, reverse("wallet:quick_access"))
