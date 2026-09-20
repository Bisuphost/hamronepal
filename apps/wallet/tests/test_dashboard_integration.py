from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.dashboard import services as dashboard_services
from apps.dashboard.models import Notification

from .base import PrivateMediaTestCase
from .factories import WalletItemFactory


class WalletExpiryNotificationTests(PrivateMediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = UserFactory()
        self.today = timezone.localdate()

    def test_expiring_item_creates_a_notification_linking_to_it(self):
        item = WalletItemFactory(user=self.user, title="Driving license", expiry_date=self.today + timedelta(days=5))

        dashboard_services.sync_notifications(self.user)

        notification = Notification.objects.get(user=self.user, category=Notification.Category.WALLET_EXPIRY)
        self.assertEqual(notification.related_wallet_item, item)
        self.assertIn("Driving license", notification.message)
        self.assertEqual(notification.level, Notification.Level.WARNING)
        self.assertEqual(
            dashboard_services.get_notification_action_url(notification),
            reverse("wallet:item_detail", kwargs={"pk": item.pk}),
        )

    def test_syncing_twice_does_not_duplicate(self):
        WalletItemFactory(user=self.user, expiry_date=self.today + timedelta(days=5))

        dashboard_services.sync_notifications(self.user)
        dashboard_services.sync_notifications(self.user)

        self.assertEqual(Notification.objects.filter(user=self.user).count(), 1)

    def test_expired_item_is_a_danger_notification(self):
        WalletItemFactory(user=self.user, expiry_date=self.today - timedelta(days=3))
        dashboard_services.sync_notifications(self.user)
        self.assertEqual(Notification.objects.get(user=self.user).level, Notification.Level.DANGER)

    def test_far_off_and_undated_items_do_not_notify(self):
        WalletItemFactory(user=self.user, expiry_date=self.today + timedelta(days=400))
        WalletItemFactory(user=self.user)
        dashboard_services.sync_notifications(self.user)
        self.assertFalse(Notification.objects.filter(user=self.user).exists())

    def test_other_users_items_never_notify_this_user(self):
        WalletItemFactory(expiry_date=self.today + timedelta(days=2))
        dashboard_services.sync_notifications(self.user)
        self.assertFalse(Notification.objects.filter(user=self.user).exists())

    def test_deleting_the_item_keeps_the_notification_but_unlinks_it(self):
        item = WalletItemFactory(user=self.user, expiry_date=self.today + timedelta(days=5))
        dashboard_services.sync_notifications(self.user)

        item.delete()

        notification = Notification.objects.get(user=self.user)
        self.assertIsNone(notification.related_wallet_item)
        self.assertEqual(dashboard_services.get_notification_action_url(notification), reverse("wallet:home"))


class WalletDeadlineTests(PrivateMediaTestCase):
    def test_wallet_expiries_appear_in_deadlines_with_a_link(self):
        user = UserFactory()
        item = WalletItemFactory(user=user, title="Insurance", expiry_date=timezone.localdate() + timedelta(days=9))

        deadlines = dashboard_services.get_deadlines(user)

        wallet_deadlines = [d for d in deadlines if d["kind"] == "wallet"]
        self.assertEqual(len(wallet_deadlines), 1)
        self.assertEqual(wallet_deadlines[0]["title"], "Insurance")
        self.assertEqual(wallet_deadlines[0]["url"], reverse("wallet:item_detail", kwargs={"pk": item.pk}))

    def test_deadlines_page_renders_wallet_items(self):
        user = UserFactory()
        WalletItemFactory(user=user, title="Club membership", expiry_date=timezone.localdate() + timedelta(days=9))
        self.client.force_login(user)

        response = self.client.get(reverse("dashboard:deadlines"))

        self.assertContains(response, "Club membership")

    def test_expiring_soon_stat_counts_wallet_items(self):
        user = UserFactory()
        today = timezone.localdate()
        WalletItemFactory(user=user, expiry_date=today + timedelta(days=3))
        WalletItemFactory(user=user, expiry_date=today - timedelta(days=3))
        WalletItemFactory(user=user, expiry_date=today + timedelta(days=200))

        context = dashboard_services.get_dashboard_context(user)

        self.assertEqual(context["stats"]["expiring_soon_count"], 2)

    def test_dashboard_shows_a_wallet_summary_card(self):
        user = UserFactory()
        WalletItemFactory(user=user)
        self.client.force_login(user)

        response = self.client.get(reverse("core:dashboard"))

        self.assertContains(response, reverse("wallet:quick_access"))
        self.assertContains(response, "kept private")


class WalletAdminTests(PrivateMediaTestCase):
    def test_admin_change_page_never_exposes_sensitive_fields(self):
        admin_user = User.objects.create_superuser(email="root@example.com", password="x")
        item = WalletItemFactory(reference_number="TOP-SECRET-555", qr_payload="QR-SECRET", notes="NOTE-SECRET")
        self.client.force_login(admin_user)

        response = self.client.get(f"/admin/wallet/walletitem/{item.pk}/change/")

        self.assertEqual(response.status_code, 200)
        for secret in ("TOP-SECRET-555", "QR-SECRET", "NOTE-SECRET"):
            self.assertNotContains(response, secret)

    def test_staff_without_superuser_cannot_see_the_wallet_in_admin(self):
        staff = User.objects.create_user(email="staff@example.com", password="x", is_staff=True)
        self.client.force_login(staff)
        response = self.client.get("/admin/wallet/walletitem/")
        self.assertIn(response.status_code, (302, 403))
