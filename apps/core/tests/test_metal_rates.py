import datetime as dt
from decimal import Decimal

from django.test import SimpleTestCase

from apps.core import metal_rates


def make_rate(metal="gold", grade="hallmark", price_tola="249200", price_g10="213650",
              prev_tola="249900", prev_g10="214250", rate_date=dt.date(2026, 12, 19)):
    return metal_rates.MetalPriceRate(
        metal=metal,
        grade=grade,
        price_tola=Decimal(price_tola),
        price_g10=Decimal(price_g10),
        rate_date=rate_date,
        prev_price_tola=Decimal(prev_tola) if prev_tola is not None else None,
        prev_price_g10=Decimal(prev_g10) if prev_g10 is not None else None,
    )


class TolaConstantTests(SimpleTestCase):
    """The tola-to-gram constant, cross-checked against FENEGOSIDA's own
    published per-10g vs per-tola rates (real data fetched 2026-12-18)."""

    def test_gold_derived_constant_matches_within_tolerance(self):
        derived = Decimal("249200") / Decimal("213650") * 10
        self.assertAlmostEqual(derived, metal_rates.TOLA_GRAMS, delta=Decimal("0.01"))

    def test_silver_derived_constant_matches_within_tolerance(self):
        derived = Decimal("3130.00") / Decimal("2683.50") * 10
        self.assertAlmostEqual(derived, metal_rates.TOLA_GRAMS, delta=Decimal("0.01"))


class ParseRateTypeTests(SimpleTestCase):
    def test_gold_hallmark_10g(self):
        self.assertEqual(
            metal_rates.parse_rate_type("छापावाल सुन (१० ग्राम)", 213650.0),
            ("gold", "hallmark", "g10"),
        )

    def test_gold_hallmark_tola(self):
        self.assertEqual(
            metal_rates.parse_rate_type("छापावाल सुन (१ तोला)", 249200.0),
            ("gold", "hallmark", "tola"),
        )

    def test_silver_fine_10g(self):
        self.assertEqual(
            metal_rates.parse_rate_type("असली चाँदी दर (१० ग्राम)", 2683.5),
            ("silver", "fine", "g10"),
        )

    def test_silver_fine_tola(self):
        self.assertEqual(
            metal_rates.parse_rate_type("असली चाँदी दर (१ तोला)", 3130.0),
            ("silver", "fine", "tola"),
        )

    def test_unknown_rate_type_is_ignored(self):
        self.assertIsNone(metal_rates.parse_rate_type("something unexpected", 1000.0))

    def test_placeholder_value_is_ignored(self):
        self.assertIsNone(metal_rates.parse_rate_type("तेजाबी सुन( १० ग्राम )", 1.0))

    def test_zero_value_is_ignored(self):
        self.assertIsNone(metal_rates.parse_rate_type("छापावाल सुन (१० ग्राम)", 0))

    def test_none_value_is_ignored(self):
        self.assertIsNone(metal_rates.parse_rate_type("छापावाल सुन (१० ग्राम)", None))


class ComputeChangeTests(SimpleTestCase):
    def test_price_up(self):
        result = metal_rates.compute_change(Decimal("100"), Decimal("90"))
        self.assertEqual(result.abs_change, Decimal("10"))
        self.assertEqual(result.direction, "up")

    def test_price_down(self):
        result = metal_rates.compute_change(Decimal("90"), Decimal("100"))
        self.assertEqual(result.abs_change, Decimal("10"))
        self.assertEqual(result.direction, "down")

    def test_price_flat(self):
        result = metal_rates.compute_change(Decimal("100"), Decimal("100"))
        self.assertEqual(result.direction, "flat")

    def test_pct_change_is_computed(self):
        result = metal_rates.compute_change(Decimal("110"), Decimal("100"))
        self.assertEqual(result.pct_change, Decimal("10.00"))

    def test_pct_and_abs_change_are_always_non_negative(self):
        result = metal_rates.compute_change(Decimal("90"), Decimal("100"))
        self.assertGreaterEqual(result.abs_change, 0)
        self.assertGreaterEqual(result.pct_change, 0)

    def test_no_yesterday_value_returns_none(self):
        self.assertIsNone(metal_rates.compute_change(Decimal("100"), None))

    def test_zero_yesterday_value_returns_none(self):
        self.assertIsNone(metal_rates.compute_change(Decimal("100"), Decimal("0")))


class PriceForWeightTests(SimpleTestCase):
    def setUp(self):
        self.rate = make_rate()

    def test_in_tola(self):
        result = metal_rates.price_for_weight(self.rate, Decimal("2"), metal_rates.TOLA)
        self.assertEqual(result, Decimal("498400.00"))

    def test_in_10g(self):
        result = metal_rates.price_for_weight(self.rate, Decimal("1"), metal_rates.TEN_GRAM)
        self.assertEqual(result, Decimal("213650.00"))

    def test_in_gram(self):
        result = metal_rates.price_for_weight(self.rate, Decimal("1"), metal_rates.GRAM)
        self.assertEqual(result, Decimal("21365.00"))

    def test_zero_weight(self):
        result = metal_rates.price_for_weight(self.rate, Decimal("0"), metal_rates.GRAM)
        self.assertEqual(result, Decimal("0.00"))

    def test_negative_weight_raises(self):
        with self.assertRaises(ValueError):
            metal_rates.price_for_weight(self.rate, Decimal("-1"), metal_rates.GRAM)

    def test_unknown_unit_raises(self):
        with self.assertRaises(ValueError):
            metal_rates.price_for_weight(self.rate, Decimal("1"), "ounce")


class IsStaleTests(SimpleTestCase):
    def test_fresh_rate_is_not_stale(self):
        today = dt.date(2026, 12, 19)
        self.assertFalse(metal_rates.is_stale(dt.date(2026, 12, 18), today))

    def test_rate_older_than_threshold_is_stale(self):
        today = dt.date(2026, 12, 19)
        self.assertTrue(metal_rates.is_stale(dt.date(2026, 12, 1), today))

    def test_rate_exactly_at_threshold_is_not_stale(self):
        today = dt.date(2026, 12, 19)
        self.assertFalse(metal_rates.is_stale(today - dt.timedelta(days=metal_rates.STALE_AFTER_DAYS), today))


class SparklinePointsTests(SimpleTestCase):
    def test_fewer_than_two_values_returns_empty(self):
        self.assertEqual(metal_rates.sparkline_points([]), [])
        self.assertEqual(metal_rates.sparkline_points([Decimal("100")]), [])

    def test_returns_one_point_per_value(self):
        points = metal_rates.sparkline_points([Decimal("100"), Decimal("110"), Decimal("90")])
        self.assertEqual(len(points), 3)

    def test_highest_value_is_at_the_top(self):
        points = metal_rates.sparkline_points([Decimal("100"), Decimal("200")], height=40, padding=4)
        self.assertLess(points[1][1], points[0][1])

    def test_flat_series_does_not_divide_by_zero(self):
        points = metal_rates.sparkline_points([Decimal("100"), Decimal("100"), Decimal("100")])
        self.assertEqual(len(points), 3)

    def test_points_span_the_full_width(self):
        points = metal_rates.sparkline_points([Decimal("1"), Decimal("2")], width=100, padding=4)
        self.assertEqual(points[0][0], 4)
        self.assertEqual(points[-1][0], 96)
