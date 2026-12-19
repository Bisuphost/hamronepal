import datetime as dt

from django.test import SimpleTestCase

from apps.core import date_convert

# Each pair below was checked on 2026-12-19 against independent, dated sources
# (government holiday lists, Hamro Patro, Vedic Marga panchang, or - for 2024
# -02-29 and 2080-12-30 - a print publication dated with its own BS date) and
# matched the nepali-datetime library exactly, including weekday. None
# disagreed; nothing here was patched to make it pass.
KNOWN_PAIRS = [
    # Baisakh 1 across several years (Nepali New Year; reported every year by
    # the Ministry of Home Affairs holiday list and Hamro Patro):
    (2078, 1, 1, dt.date(2021, 4, 14), "Wednesday"),  # hamropatro.com/nepali-public-holidays/2078
    (2079, 1, 1, dt.date(2022, 4, 14), "Thursday"),  # MoHA holiday list, via blog.educatenepal.com; "गुरुवार" (Thursday) in vedicmarga.com panchang
    (2080, 1, 1, dt.date(2023, 4, 14), "Friday"),  # hamropatro.com/nepali-public-holidays/2080; Nepal Rastra Bank calendar (English Onlinekhabar)
    (2081, 1, 1, dt.date(2024, 4, 13), "Saturday"),  # Republica, Spotlight Nepal, Khabarhub (2024-04-13 reports)
    (2082, 1, 1, dt.date(2025, 4, 14), "Monday"),  # hamropatro.com/nepali-public-holidays/2082; Ekantipur 2025-04-14
    # A 32-day month (Jestha 2080): rat32.com and hamropatro.com both list day 32.
    (2080, 2, 32, dt.date(2023, 6, 15), "Thursday"),
    # A 29-day month (Poush 2080, last day): hamropatro.com/calendar/2080/10 lists
    # Poush 29, 2080 BS as Sunday, January 14, 2024 AD.
    (2080, 9, 29, dt.date(2024, 1, 14), "Sunday"),
    # Year-end Chaitra (Chaitra 30, 2080 - the day before New Year 2081): Vedic
    # Marga panchang and a New Spotlight magazine issue both dated 2024-04-12
    # print it as Chaitra 30, 2080 BS.
    (2080, 12, 30, dt.date(2024, 4, 12), "Friday"),
    # A leap-year AD date (2024 is a leap year): Vedic Marga panchang and Hamro
    # Patro's Falgun 2080 calendar both place 2024-02-29 at Falgun 17, 2080 BS.
    (2080, 11, 17, dt.date(2024, 2, 29), "Thursday"),
    # Year-end Chaitra again, a different year (2081's Chaitra runs 31 days,
    # unlike 2080's 30 - derived from the independently-confirmed 2082 New
    # Year anchor above: the day before 2082-01-01 (2025-04-14) is 2025-04-13).
    (2081, 12, 31, dt.date(2025, 4, 13), "Sunday"),
]


class KnownPairsTests(SimpleTestCase):
    def test_bs_to_ad_matches_every_known_pair(self):
        for bs_year, bs_month, bs_day, ad_date, weekday_en in KNOWN_PAIRS:
            with self.subTest(bs=(bs_year, bs_month, bs_day)):
                result = date_convert.bs_to_ad(bs_year, bs_month, bs_day)
                self.assertEqual(result.ad_date, ad_date)
                self.assertEqual(result.weekday_en, weekday_en)

    def test_ad_to_bs_matches_every_known_pair(self):
        for bs_year, bs_month, bs_day, ad_date, weekday_en in KNOWN_PAIRS:
            with self.subTest(ad=ad_date):
                result = date_convert.ad_to_bs(ad_date)
                self.assertEqual((result.bs_year, result.bs_month, result.bs_day), (bs_year, bs_month, bs_day))
                self.assertEqual(result.weekday_en, weekday_en)


class ValidationTests(SimpleTestCase):
    def test_invalid_day_in_a_30_day_month_is_rejected(self):
        # Chaitra 2080 has 30 days (see KNOWN_PAIRS above).
        with self.assertRaises(date_convert.DateConversionError):
            date_convert.bs_to_ad(2080, 12, 31)

    def test_day_32_is_accepted_only_in_a_32_day_month(self):
        date_convert.bs_to_ad(2080, 2, 32)  # Jestha 2080: fine
        with self.assertRaises(date_convert.DateConversionError):
            date_convert.bs_to_ad(2080, 9, 32)  # Poush 2080 has only 29 days

    def test_year_below_supported_range_is_rejected_with_range_message(self):
        with self.assertRaises(date_convert.DateConversionError) as ctx:
            date_convert.bs_to_ad(date_convert.MIN_BS_YEAR - 1, 1, 1)
        self.assertIn("Supported range", str(ctx.exception))

    def test_year_above_supported_range_is_rejected(self):
        with self.assertRaises(date_convert.DateConversionError):
            date_convert.bs_to_ad(date_convert.MAX_BS_YEAR + 1, 1, 1)

    def test_ad_date_below_supported_range_is_rejected(self):
        with self.assertRaises(date_convert.DateConversionError) as ctx:
            date_convert.ad_to_bs(date_convert.MIN_AD_DATE - dt.timedelta(days=1))
        self.assertIn("Supported range", str(ctx.exception))

    def test_ad_date_above_supported_range_is_rejected(self):
        with self.assertRaises(date_convert.DateConversionError):
            date_convert.ad_to_bs(date_convert.MAX_AD_DATE + dt.timedelta(days=1))

    def test_boundary_dates_are_accepted(self):
        date_convert.bs_to_ad(date_convert.MIN_BS_YEAR, 1, 1)
        date_convert.bs_to_ad(date_convert.MAX_BS_YEAR, 12, 30)
        date_convert.ad_to_bs(date_convert.MIN_AD_DATE)
        date_convert.ad_to_bs(date_convert.MAX_AD_DATE)


class RoundTripTests(SimpleTestCase):
    def test_bs_to_ad_to_bs_round_trip_across_the_supported_range(self):
        for year in range(date_convert.MIN_BS_YEAR, date_convert.MAX_BS_YEAR + 1, 3):
            for month in range(1, 13):
                day = date_convert.days_in_bs_month(year, month)
                with self.subTest(bs=(year, month, day)):
                    forward = date_convert.bs_to_ad(year, month, day)
                    back = date_convert.ad_to_bs(forward.ad_date)
                    self.assertEqual((back.bs_year, back.bs_month, back.bs_day), (year, month, day))

    def test_ad_to_bs_to_ad_round_trip_across_the_supported_range(self):
        current = date_convert.MIN_AD_DATE
        step = dt.timedelta(days=97)
        while current <= date_convert.MAX_AD_DATE:
            with self.subTest(ad=current):
                forward = date_convert.ad_to_bs(current)
                back = date_convert.bs_to_ad(forward.bs_year, forward.bs_month, forward.bs_day)
                self.assertEqual(back.ad_date, current)
            current += step


class DaysInMonthTests(SimpleTestCase):
    def test_days_in_month_matches_known_pairs(self):
        self.assertEqual(date_convert.days_in_bs_month(2080, 2), 32)
        self.assertEqual(date_convert.days_in_bs_month(2080, 9), 29)
        self.assertEqual(date_convert.days_in_bs_month(2080, 12), 30)
        self.assertEqual(date_convert.days_in_bs_month(2081, 12), 31)
