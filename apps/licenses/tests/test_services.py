import json
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from apps.accounts.tests.factories import UserFactory
from apps.licenses import services
from apps.licenses.models import LicenseWatch


class DevanagariConversionTests(SimpleTestCase):
    def test_converts_devanagari_digits_to_ascii(self):
        self.assertEqual(services.devanagari_to_ascii_digits("०१-०१-१२३४५६७८"), "01-01-12345678")

    def test_leaves_non_digits_untouched(self):
        self.assertEqual(services.devanagari_to_ascii_digits("01-01-12345678"), "01-01-12345678")

    def test_empty_input(self):
        self.assertEqual(services.devanagari_to_ascii_digits(""), "")


class ValidateLicenseNumberTests(SimpleTestCase):
    def test_valid_ascii_format(self):
        self.assertTrue(services.validate_license_number("01-01-12345678"))

    def test_valid_devanagari_format(self):
        self.assertTrue(services.validate_license_number("०१-०१-१२३४५६७८"))

    def test_rejects_wrong_shape(self):
        self.assertFalse(services.validate_license_number("12345"))

    def test_rejects_empty(self):
        self.assertFalse(services.validate_license_number(""))


class FormatLicenseNumberTests(SimpleTestCase):
    def test_formats_raw_digits(self):
        self.assertEqual(services.format_license_number("010112345678"), "01-01-12345678")

    def test_formats_devanagari_digits(self):
        self.assertEqual(services.format_license_number("०१०११२३४५६७८"), "01-01-12345678")

    def test_truncates_past_twelve_digits(self):
        self.assertEqual(services.format_license_number("0101123456789999"), "01-01-12345678")

    def test_partial_input(self):
        self.assertEqual(services.format_license_number("0101"), "01-01")
        self.assertEqual(services.format_license_number("01"), "01")


class CheckLicenseTests(SimpleTestCase):
    def test_rejects_invalid_format_without_calling_api(self):
        with patch("apps.licenses.services.urllib.request.urlopen") as urlopen:
            result = services.check_license("not-a-license")
        urlopen.assert_not_called()
        self.assertFalse(result.ok)
        self.assertFalse(result.is_ready)

    def _mock_response(self, payload):
        response = MagicMock()
        response.read.return_value = json.dumps(payload).encode("utf-8")
        response.__enter__.return_value = response
        return response

    def test_ready_license(self):
        payload = {"status": "success", "data": {"license_number": "01-01-12345678", "office": "EKANTAKUNA"}}
        with patch("apps.licenses.services.urllib.request.urlopen", return_value=self._mock_response(payload)):
            result = services.check_license("01-01-12345678")
        self.assertTrue(result.ok)
        self.assertTrue(result.is_ready)
        self.assertEqual(result.data["office"], "EKANTAKUNA")

    def test_not_ready_license(self):
        payload = {"status": "success", "data": None}
        with patch("apps.licenses.services.urllib.request.urlopen", return_value=self._mock_response(payload)):
            result = services.check_license("01-01-12345678")
        self.assertTrue(result.ok)
        self.assertFalse(result.is_ready)
        self.assertIsNone(result.data)

    def test_http_error_is_surfaced(self):
        error = HTTPError(url="", code=429, msg="Too Many Requests", hdrs=None, fp=None)
        error.read = lambda: json.dumps({"error": "Rate limit exceeded"}).encode("utf-8")
        with patch("apps.licenses.services.urllib.request.urlopen", side_effect=error):
            result = services.check_license("01-01-12345678")
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "Rate limit exceeded")

    def test_connection_error_is_surfaced(self):
        with patch("apps.licenses.services.urllib.request.urlopen", side_effect=URLError("boom")):
            result = services.check_license("01-01-12345678")
        self.assertFalse(result.ok)
        self.assertFalse(result.is_ready)


class GetMetaTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _mock_response(self, payload):
        response = MagicMock()
        response.read.return_value = json.dumps(payload).encode("utf-8")
        response.__enter__.return_value = response
        return response

    def test_parses_and_caches_meta(self):
        payload = {
            "status": "success",
            "data": {
                "lastUpdated": "2026-10-15T19:06:55.920Z",
                "nextScheduledRun": "2026-11-01T15:15:00.000Z",
                "totalRecords": 1185710,
            },
        }
        with patch(
            "apps.licenses.services.urllib.request.urlopen", return_value=self._mock_response(payload)
        ) as urlopen:
            meta = services.get_meta()
            cached_meta = services.get_meta()

        urlopen.assert_called_once()
        self.assertEqual(meta["total_records"], 1185710)
        self.assertIsNotNone(meta["next_scheduled_run"])
        self.assertEqual(cached_meta, meta)

    def test_returns_none_on_failure(self):
        with patch("apps.licenses.services.urllib.request.urlopen", side_effect=URLError("boom")):
            meta = services.get_meta()
        self.assertIsNone(meta)


class WatchQueryTests(TestCase):
    def setUp(self):
        self.user = UserFactory()

    def test_get_active_watches_excludes_inactive_and_other_users(self):
        LicenseWatch.objects.create(user=self.user, license_number="01-01-12345678")
        LicenseWatch.objects.create(user=self.user, license_number="02-02-87654321", is_active=False)
        LicenseWatch.objects.create(user=UserFactory(), license_number="03-03-11112222")

        active_numbers = set(services.get_active_watches(self.user).values_list("license_number", flat=True))
        self.assertEqual(active_numbers, {"01-01-12345678"})

    def test_is_watching(self):
        LicenseWatch.objects.create(user=self.user, license_number="01-01-12345678")
        self.assertTrue(services.is_watching(self.user, "01-01-12345678"))
        self.assertFalse(services.is_watching(self.user, "09-09-99999999"))
