from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.licenses.models import LicenseWatch
from apps.licenses.services import LicenseCheckResult


class CheckViewTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()
        response = self.client.get("/en/license/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_renders_without_a_number(self):
        response = self.client.get("/en/license/")
        self.assertEqual(response.status_code, 200)

    def test_shows_ready_result(self):
        ready = LicenseCheckResult(ok=True, is_ready=True, data={"license_number": "01-01-12345678", "office": "EKANTAKUNA"})
        with patch("apps.licenses.views.services.check_license", return_value=ready):
            response = self.client.get("/en/license/", {"number": "01-01-12345678"})
        self.assertContains(response, "EKANTAKUNA")
        self.assertContains(response, "License Printed!")

    def test_shows_watch_form_when_not_ready(self):
        pending = LicenseCheckResult(ok=True, is_ready=False, data=None)
        meta = {"last_updated": None, "next_scheduled_run": timezone.now() + timedelta(hours=5), "total_records": 100}
        with patch("apps.licenses.views.services.check_license", return_value=pending), patch(
            "apps.licenses.views.services.get_meta", return_value=meta
        ):
            response = self.client.get("/en/license/", {"number": "01-01-12345678"})
        self.assertContains(response, "Not Printed Yet")
        self.assertContains(response, "Next scheduled sync")
        self.assertContains(response, 'action="/en/license/notify/"')

    def test_shows_already_watching_state(self):
        LicenseWatch.objects.create(user=self.user, license_number="01-01-12345678")
        pending = LicenseCheckResult(ok=True, is_ready=False, data=None)
        with patch("apps.licenses.views.services.check_license", return_value=pending):
            response = self.client.get("/en/license/", {"number": "01-01-12345678"})
        self.assertContains(response, "You're on the list")
        self.assertNotContains(response, 'action="/en/license/notify/"')

    def test_handles_meta_lookup_failure_gracefully(self):
        pending = LicenseCheckResult(ok=True, is_ready=False, data=None)
        with patch("apps.licenses.views.services.check_license", return_value=pending), patch(
            "apps.licenses.views.services.get_meta", return_value=None
        ):
            response = self.client.get("/en/license/", {"number": "01-01-12345678"})
        self.assertContains(response, "Not Printed Yet")
        self.assertNotContains(response, "Next scheduled sync")

    def test_invalid_number_shows_form_error(self):
        response = self.client.get("/en/license/", {"number": "garbage"})
        self.assertContains(response, "Enter a license number in the format")


class SubscribeViewTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()
        response = self.client.post("/en/license/notify/", {"number": "01-01-12345678"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_creates_watch_for_logged_in_user(self):
        response = self.client.post("/en/license/notify/", {"number": "01-01-12345678"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            LicenseWatch.objects.filter(user=self.user, license_number="01-01-12345678", is_active=True).exists()
        )

    def test_rejects_invalid_number(self):
        self.client.post("/en/license/notify/", {"number": "garbage"})
        self.assertFalse(LicenseWatch.objects.filter(user=self.user).exists())

    def test_get_not_allowed(self):
        response = self.client.get("/en/license/notify/")
        self.assertEqual(response.status_code, 405)


class UnsubscribeViewTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.client.force_login(self.user)
        self.watch = LicenseWatch.objects.create(user=self.user, license_number="01-01-12345678")

    def test_requires_login(self):
        self.client.logout()
        response = self.client.post(f"/en/license/notify/{self.watch.pk}/cancel/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_cancels_own_watch(self):
        response = self.client.post(f"/en/license/notify/{self.watch.pk}/cancel/")
        self.assertEqual(response.status_code, 302)
        self.watch.refresh_from_db()
        self.assertFalse(self.watch.is_active)

    def test_cannot_cancel_another_users_watch(self):
        other_watch = LicenseWatch.objects.create(user=UserFactory(), license_number="02-02-87654321")
        response = self.client.post(f"/en/license/notify/{other_watch.pk}/cancel/")
        self.assertEqual(response.status_code, 404)
        other_watch.refresh_from_db()
        self.assertTrue(other_watch.is_active)
