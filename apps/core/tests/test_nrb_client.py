import datetime as dt
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.core import nrb_client
from apps.core.models import ExchangeRate

LOCMEM_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

SAMPLE_PAYLOAD = [
    {
        "date": "2026-12-18",
        "rates": [
            {"currency": {"iso3": "USD", "name": "U.S. Dollar", "unit": 1}, "buy": "147.40", "sell": "148.00"},
            {"currency": {"iso3": "INR", "name": "Indian Rupee", "unit": 100}, "buy": "160.00", "sell": "160.15"},
        ],
    },
    {
        "date": "2026-12-19",
        "rates": [
            {"currency": {"iso3": "USD", "name": "U.S. Dollar", "unit": 1}, "buy": "147.58", "sell": "148.18"},
            {"currency": {"iso3": "INR", "name": "Indian Rupee", "unit": 100}, "buy": "160.00", "sell": "160.15"},
        ],
    },
]


def make_response(payload, pages=1):
    return {"data": {"payload": payload}, "pagination": {"page": 1, "pages": pages}}


class StoreRateEntriesTests(TestCase):
    def test_stores_every_rate_for_every_date(self):
        stored = nrb_client.store_rate_entries(SAMPLE_PAYLOAD)
        self.assertEqual(stored, 4)
        self.assertEqual(ExchangeRate.objects.count(), 4)

    def test_rerun_upserts_instead_of_duplicating(self):
        nrb_client.store_rate_entries(SAMPLE_PAYLOAD)
        nrb_client.store_rate_entries(SAMPLE_PAYLOAD)
        self.assertEqual(ExchangeRate.objects.count(), 4)

    def test_rerun_updates_changed_values(self):
        nrb_client.store_rate_entries(SAMPLE_PAYLOAD)
        updated_payload = [
            {
                "date": "2026-12-19",
                "rates": [{"currency": {"iso3": "USD", "name": "U.S. Dollar", "unit": 1}, "buy": "150.00", "sell": "150.60"}],
            }
        ]
        nrb_client.store_rate_entries(updated_payload)
        row = ExchangeRate.objects.get(iso3="USD", rate_date=dt.date(2026, 12, 19))
        self.assertEqual(str(row.buy), "150.0000")

    def test_skips_entries_missing_required_fields(self):
        broken_payload = [{"date": "2026-12-19", "rates": [{"currency": {"iso3": "USD"}, "buy": None, "sell": "148.18"}]}]
        stored = nrb_client.store_rate_entries(broken_payload)
        self.assertEqual(stored, 0)
        self.assertEqual(ExchangeRate.objects.count(), 0)


class GetLatestRatesTests(TestCase):
    def setUp(self):
        nrb_client.store_rate_entries(SAMPLE_PAYLOAD)

    def test_serves_only_the_latest_date(self):
        rates = nrb_client.get_latest_rates()
        self.assertEqual(len(rates), 2)
        self.assertEqual(rates["USD"].rate_date, dt.date(2026, 12, 19))

    def test_missing_currency_returns_none(self):
        self.assertIsNone(nrb_client.get_rate("ZZZ"))

    def test_known_currency_returns_a_rate(self):
        rate = nrb_client.get_rate("USD")
        self.assertIsNotNone(rate)
        self.assertEqual(rate.iso3, "USD")

    def test_empty_database_returns_empty_dict(self):
        ExchangeRate.objects.all().delete()
        self.assertEqual(nrb_client.get_latest_rates(), {})


class FetchAndStoreRecentTests(TestCase):
    @mock.patch("apps.core.nrb_client.fetch_recent_rates")
    def test_success_stores_rows_and_reports_ok(self, mock_fetch):
        mock_fetch.return_value = SAMPLE_PAYLOAD
        ok, stored, error = nrb_client.fetch_and_store_recent()
        self.assertTrue(ok)
        self.assertEqual(stored, 4)
        self.assertIsNone(error)

    @mock.patch("apps.core.nrb_client.fetch_recent_rates")
    def test_failure_leaves_existing_data_untouched(self, mock_fetch):
        nrb_client.store_rate_entries(SAMPLE_PAYLOAD)
        mock_fetch.side_effect = RuntimeError("NRB is down")
        ok, stored, error = nrb_client.fetch_and_store_recent()
        self.assertFalse(ok)
        self.assertEqual(stored, 0)
        self.assertIn("NRB is down", error)
        self.assertEqual(ExchangeRate.objects.count(), 4)


@override_settings(CACHES=LOCMEM_CACHE)
class EnsureFreshTests(TestCase):
    def setUp(self):
        cache.clear()

    @mock.patch("apps.core.nrb_client.fetch_and_store_recent")
    def test_does_not_refetch_when_todays_rate_already_stored(self, mock_fetch_and_store):
        ExchangeRate.objects.create(
            iso3="USD", name="U.S. Dollar", unit=1, buy="147.00", sell="148.00", rate_date=dt.date.today()
        )
        nrb_client.ensure_fresh()
        mock_fetch_and_store.assert_not_called()

    @mock.patch("apps.core.nrb_client.fetch_and_store_recent")
    def test_refetches_when_latest_rate_is_old(self, mock_fetch_and_store):
        ExchangeRate.objects.create(
            iso3="USD",
            name="U.S. Dollar",
            unit=1,
            buy="147.00",
            sell="148.00",
            rate_date=dt.date.today() - dt.timedelta(days=3),
        )
        nrb_client.ensure_fresh()
        mock_fetch_and_store.assert_called_once()

    @mock.patch("apps.core.nrb_client.fetch_and_store_recent")
    def test_second_concurrent_call_is_blocked_by_the_lock(self, mock_fetch_and_store):
        ExchangeRate.objects.create(
            iso3="USD",
            name="U.S. Dollar",
            unit=1,
            buy="147.00",
            sell="148.00",
            rate_date=dt.date.today() - dt.timedelta(days=3),
        )
        nrb_client.ensure_fresh()
        nrb_client.ensure_fresh()
        mock_fetch_and_store.assert_called_once()
