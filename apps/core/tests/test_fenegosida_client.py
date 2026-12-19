import datetime as dt
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core import fenegosida_client
from apps.core.models import MetalRate

LOCMEM_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

SAMPLE_TODAY = [
    {
        "id": 1, "todayDate": "2026-12-18T04:54:20.67+00:00", "yestardayDate": "2026-12-17T04:55:44.778+00:00",
        "rateType": "छापावाल सुन (१० ग्राम)", "todayBaseRatePerGram": 213650.0, "yestardayBaseRatePerGram": 214250.0,
    },
    {
        "id": 2, "todayDate": "2026-12-18T04:54:20.67+00:00", "yestardayDate": "2026-12-17T04:55:44.778+00:00",
        "rateType": "छापावाल सुन (१ तोला)", "todayBaseRatePerGram": 249200.0, "yestardayBaseRatePerGram": 249900.0,
    },
    {
        "id": 3, "todayDate": "2026-12-18T04:54:20.67+00:00", "yestardayDate": "2026-12-17T04:55:44.778+00:00",
        "rateType": "असली चाँदी दर (१० ग्राम)", "todayBaseRatePerGram": 2683.5, "yestardayBaseRatePerGram": 2700.0,
    },
    {
        "id": 4, "todayDate": "2026-12-18T04:54:20.67+00:00", "yestardayDate": "2026-12-17T04:55:44.778+00:00",
        "rateType": "असली चाँदी दर (१ तोला)", "todayBaseRatePerGram": 3130.0, "yestardayBaseRatePerGram": 3150.0,
    },
    {
        "id": 5, "todayDate": "2026-12-18T04:54:20.67+00:00", "yestardayDate": "2026-12-17T04:55:44.778+00:00",
        "rateType": "तेजाबी सुन( १० ग्राम )", "todayBaseRatePerGram": 1.0, "yestardayBaseRatePerGram": 1.0,
    },
    {
        "id": 6, "todayDate": "2026-12-18T04:54:20.67+00:00", "yestardayDate": "2026-12-17T04:55:44.778+00:00",
        "rateType": "तेजाबी सुन(१ तोला)", "todayBaseRatePerGram": 1.0, "yestardayBaseRatePerGram": 1.0,
    },
]

SAMPLE_WEEKLY = {
    "goldData": [
        {"date": "17", "year": "2026", "month": "Dec", "day": "Thursday", "gm": 214250.0, "tola": 249900.0},
        {"date": "18", "year": "2026", "month": "Dec", "day": "Friday", "gm": 213650.0, "tola": 249200.0},
    ],
    "silverData": [
        {"date": "17", "year": "2026", "month": "Dec", "day": "Thursday", "gm": 2700.0, "tola": 3150.0},
        {"date": "18", "year": "2026", "month": "Dec", "day": "Friday", "gm": 2683.5, "tola": 3130.0},
    ],
    "goldInternationalRate": [{"date": "18", "year": "2026", "month": "Dec", "day": "Friday", "gm": 0, "tola": 0}],
    "silverInternationalRate": [{"date": "18", "year": "2026", "month": "Dec", "day": "Friday", "gm": 0, "tola": 0}],
    "americanDollarTodayRate": [],
}


class StoreTodayEntriesTests(TestCase):
    def test_stores_four_usable_rows_and_skips_placeholders(self):
        stored = fenegosida_client.store_today_entries(SAMPLE_TODAY)
        self.assertEqual(stored, 4)
        self.assertEqual(MetalRate.objects.count(), 4)

    def test_rows_are_bucketed_under_the_server_current_date_not_todaydate(self):
        fenegosida_client.store_today_entries(SAMPLE_TODAY)
        row = MetalRate.objects.get(metal="gold", grade="hallmark", unit="tola")
        self.assertEqual(row.rate_date, timezone.localdate())

    def test_prev_price_is_set_from_yesterday_value(self):
        fenegosida_client.store_today_entries(SAMPLE_TODAY)
        row = MetalRate.objects.get(metal="gold", grade="hallmark", unit="tola")
        self.assertEqual(row.price, 249200)
        self.assertEqual(row.prev_price, 249900)

    def test_rerun_upserts_instead_of_duplicating(self):
        fenegosida_client.store_today_entries(SAMPLE_TODAY)
        fenegosida_client.store_today_entries(SAMPLE_TODAY)
        self.assertEqual(MetalRate.objects.count(), 4)


class StoreWeeklyEntriesTests(TestCase):
    def test_stores_history_rows_for_both_metals_and_units(self):
        stored = fenegosida_client.store_weekly_entries(SAMPLE_WEEKLY["goldData"], SAMPLE_WEEKLY["silverData"])
        self.assertEqual(stored, 8)
        self.assertEqual(MetalRate.objects.count(), 8)

    def test_does_not_clobber_prev_price_set_by_today_entries(self):
        fenegosida_client.store_today_entries(SAMPLE_TODAY)
        fenegosida_client.store_weekly_entries(SAMPLE_WEEKLY["goldData"], SAMPLE_WEEKLY["silverData"])
        row = MetalRate.objects.get(metal="gold", grade="hallmark", unit="tola", rate_date=timezone.localdate())
        self.assertEqual(row.prev_price, 249900)

    def test_dates_are_reconstructed_from_year_month_day_fields(self):
        fenegosida_client.store_weekly_entries(SAMPLE_WEEKLY["goldData"], [])
        self.assertTrue(MetalRate.objects.filter(metal="gold", rate_date=dt.date(2026, 12, 17)).exists())
        self.assertTrue(MetalRate.objects.filter(metal="gold", rate_date=dt.date(2026, 12, 18)).exists())


class GetRateTests(TestCase):
    def setUp(self):
        fenegosida_client.store_today_entries(SAMPLE_TODAY)

    def test_known_metal_returns_a_combined_rate(self):
        rate = fenegosida_client.get_rate("gold", "hallmark")
        self.assertIsNotNone(rate)
        self.assertEqual(rate.price_tola, 249200)
        self.assertEqual(rate.price_g10, 213650)

    def test_missing_grade_returns_none(self):
        self.assertIsNone(fenegosida_client.get_rate("gold", "tejabi"))

    def test_empty_database_returns_none(self):
        MetalRate.objects.all().delete()
        self.assertIsNone(fenegosida_client.get_rate("gold", "hallmark"))

    def test_missing_one_unit_returns_none(self):
        MetalRate.objects.filter(metal="gold", unit="g10").delete()
        self.assertIsNone(fenegosida_client.get_rate("gold", "hallmark"))


class GetWeekHistoryTests(TestCase):
    def test_returns_oldest_first(self):
        fenegosida_client.store_weekly_entries(SAMPLE_WEEKLY["goldData"], [])
        history = fenegosida_client.get_week_history("gold", "hallmark", "tola")
        self.assertEqual([row.rate_date for row in history], [dt.date(2026, 12, 17), dt.date(2026, 12, 18)])


class FetchAndStoreRecentTests(TestCase):
    @mock.patch("apps.core.fenegosida_client.fetch_weekly")
    @mock.patch("apps.core.fenegosida_client.fetch_today")
    def test_success_stores_rows_and_reports_ok(self, mock_today, mock_weekly):
        mock_today.return_value = SAMPLE_TODAY
        mock_weekly.return_value = SAMPLE_WEEKLY
        ok, stored, error = fenegosida_client.fetch_and_store_recent()
        self.assertTrue(ok)
        self.assertEqual(stored, 12)
        self.assertIsNone(error)

    @mock.patch("apps.core.fenegosida_client.fetch_today")
    def test_failure_leaves_existing_data_untouched(self, mock_today):
        fenegosida_client.store_today_entries(SAMPLE_TODAY)
        mock_today.side_effect = RuntimeError("FENEGOSIDA is down")
        ok, stored, error = fenegosida_client.fetch_and_store_recent()
        self.assertFalse(ok)
        self.assertEqual(stored, 0)
        self.assertIn("FENEGOSIDA is down", error)
        self.assertEqual(MetalRate.objects.count(), 4)


@override_settings(CACHES=LOCMEM_CACHE)
class EnsureFreshTests(TestCase):
    def setUp(self):
        cache.clear()

    @mock.patch("apps.core.fenegosida_client.fetch_and_store_recent")
    def test_does_not_refetch_when_recently_fetched(self, mock_fetch_and_store):
        MetalRate.objects.create(
            metal="gold", grade="hallmark", unit="tola", price="249200", rate_date=timezone.localdate()
        )
        fenegosida_client.ensure_fresh()
        mock_fetch_and_store.assert_not_called()

    @mock.patch("apps.core.fenegosida_client.fetch_and_store_recent")
    def test_refetches_when_latest_fetch_is_older_than_six_hours(self, mock_fetch_and_store):
        row = MetalRate.objects.create(
            metal="gold", grade="hallmark", unit="tola", price="249200", rate_date=timezone.localdate()
        )
        MetalRate.objects.filter(pk=row.pk).update(fetched_at=timezone.now() - dt.timedelta(hours=7))
        fenegosida_client.ensure_fresh()
        mock_fetch_and_store.assert_called_once()

    @mock.patch("apps.core.fenegosida_client.fetch_and_store_recent")
    def test_second_concurrent_call_is_blocked_by_the_lock(self, mock_fetch_and_store):
        row = MetalRate.objects.create(
            metal="gold", grade="hallmark", unit="tola", price="249200", rate_date=timezone.localdate()
        )
        MetalRate.objects.filter(pk=row.pk).update(fetched_at=timezone.now() - dt.timedelta(hours=7))
        fenegosida_client.ensure_fresh()
        fenegosida_client.ensure_fresh()
        mock_fetch_and_store.assert_called_once()

    @mock.patch("apps.core.fenegosida_client.fetch_and_store_recent")
    def test_empty_database_triggers_refetch(self, mock_fetch_and_store):
        fenegosida_client.ensure_fresh()
        mock_fetch_and_store.assert_called_once()
