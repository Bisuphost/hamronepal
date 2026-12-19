import datetime as dt
from decimal import Decimal

from django.test import SimpleTestCase

from apps.core import currency


def make_rate(iso3="USD", unit=1, buy="147.50", sell="148.10", rate_date=dt.date(2026, 12, 19)):
    return currency.Rate(
        iso3=iso3,
        name=iso3,
        unit=unit,
        buy=Decimal(buy),
        sell=Decimal(sell),
        rate_date=rate_date,
    )


class ParseAmountTests(SimpleTestCase):
    def test_parses_a_plain_number(self):
        self.assertEqual(currency.parse_amount("100"), Decimal("100"))

    def test_parses_a_decimal(self):
        self.assertEqual(currency.parse_amount("12.50"), Decimal("12.50"))

    def test_strips_whitespace(self):
        self.assertEqual(currency.parse_amount("  100  "), Decimal("100"))

    def test_rejects_empty_string(self):
        self.assertIsNone(currency.parse_amount(""))

    def test_rejects_none(self):
        self.assertIsNone(currency.parse_amount(None))

    def test_rejects_non_numeric_text(self):
        self.assertIsNone(currency.parse_amount("abc"))

    def test_rejects_nan(self):
        self.assertIsNone(currency.parse_amount("NaN"))

    def test_rejects_infinity(self):
        self.assertIsNone(currency.parse_amount("Infinity"))


class ConvertUnitOneTests(SimpleTestCase):
    """A unit=1 currency, e.g. USD: buy/sell are NPR per 1 unit."""

    def setUp(self):
        self.rate = make_rate(iso3="USD", unit=1, buy="147.50", sell="148.10")

    def test_to_npr_uses_buy_rate(self):
        result = currency.convert(Decimal("10"), self.rate, currency.TO_NPR)
        self.assertEqual(result.result, Decimal("1475.00"))

    def test_from_npr_uses_sell_rate(self):
        result = currency.convert(Decimal("1481"), self.rate, currency.FROM_NPR)
        self.assertEqual(result.result, Decimal("10.00"))


class ConvertUnitHundredTests(SimpleTestCase):
    """A unit=100 currency, e.g. INR: buy/sell are NPR per 100 units."""

    def setUp(self):
        self.rate = make_rate(iso3="INR", unit=100, buy="160.00", sell="160.15")

    def test_to_npr_divides_by_unit(self):
        result = currency.convert(Decimal("100"), self.rate, currency.TO_NPR)
        self.assertEqual(result.result, Decimal("160.00"))

    def test_from_npr_multiplies_by_unit(self):
        result = currency.convert(Decimal("160.15"), self.rate, currency.FROM_NPR)
        self.assertEqual(result.result, Decimal("100.00"))


class ConvertEdgeCaseTests(SimpleTestCase):
    def setUp(self):
        self.rate = make_rate()

    def test_zero_amount_converts_to_zero(self):
        result = currency.convert(Decimal("0"), self.rate, currency.TO_NPR)
        self.assertEqual(result.result, Decimal("0.00"))

    def test_negative_amount_raises(self):
        with self.assertRaises(currency.ConversionError):
            currency.convert(Decimal("-5"), self.rate, currency.TO_NPR)

    def test_huge_amount_still_computes(self):
        result = currency.convert(Decimal("1000000000"), self.rate, currency.TO_NPR)
        self.assertEqual(result.result, Decimal("147500000000.00"))

    def test_unknown_direction_raises(self):
        with self.assertRaises(currency.ConversionError):
            currency.convert(Decimal("10"), self.rate, "sideways")

    def test_zero_sell_rate_raises_on_from_npr(self):
        rate = make_rate(sell="0")
        with self.assertRaises(currency.ConversionError):
            currency.convert(Decimal("10"), rate, currency.FROM_NPR)


class IsStaleTests(SimpleTestCase):
    def test_fresh_rate_is_not_stale(self):
        today = dt.date(2026, 12, 19)
        self.assertFalse(currency.is_stale(dt.date(2026, 12, 18), today))

    def test_rate_older_than_threshold_is_stale(self):
        today = dt.date(2026, 12, 19)
        self.assertTrue(currency.is_stale(dt.date(2026, 12, 1), today))

    def test_rate_exactly_at_threshold_is_not_stale(self):
        today = dt.date(2026, 12, 19)
        self.assertFalse(currency.is_stale(today - dt.timedelta(days=currency.STALE_AFTER_DAYS), today))
