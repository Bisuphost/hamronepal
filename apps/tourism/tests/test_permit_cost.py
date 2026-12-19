from decimal import Decimal

from django.test import SimpleTestCase

from apps.tourism.permit_cost import (
    FeeLine,
    UNIT_PER_GROUP,
    UNIT_PER_PERSON,
    UNIT_PER_PERSON_PER_DAY,
    calculate_permit_cost,
)


class CalculatePermitCostTests(SimpleTestCase):
    def test_per_person_fee_scales_with_travellers(self):
        lines = [FeeLine(name="Park entry", amount=Decimal("30"), currency="USD", unit=UNIT_PER_PERSON)]

        result = calculate_permit_cost(lines, people=3, days=1)

        self.assertEqual(result.lines[0].computed_total, Decimal("90"))
        self.assertEqual(result.currency_totals[0].group_total, Decimal("90"))
        self.assertEqual(result.currency_totals[0].per_person, Decimal("30"))

    def test_per_person_per_day_fee_scales_with_travellers_and_days(self):
        lines = [FeeLine(name="TIMS", amount=Decimal("10"), currency="USD", unit=UNIT_PER_PERSON_PER_DAY)]

        result = calculate_permit_cost(lines, people=2, days=5)

        self.assertEqual(result.lines[0].computed_total, Decimal("100"))
        self.assertEqual(result.currency_totals[0].group_total, Decimal("100"))

    def test_per_group_fee_is_flat_regardless_of_travellers(self):
        lines = [FeeLine(name="Special permit", amount=Decimal("500"), currency="USD", unit=UNIT_PER_GROUP)]

        result = calculate_permit_cost(lines, people=10, days=7)

        self.assertEqual(result.lines[0].computed_total, Decimal("500"))
        self.assertEqual(result.currency_totals[0].group_total, Decimal("500"))
        self.assertEqual(result.currency_totals[0].per_person, Decimal("50"))

    def test_multiple_travellers_and_mixed_units_combine_correctly(self):
        lines = [
            FeeLine(name="Park entry", amount=Decimal("30"), currency="USD", unit=UNIT_PER_PERSON),
            FeeLine(name="TIMS", amount=Decimal("10"), currency="USD", unit=UNIT_PER_PERSON_PER_DAY),
        ]

        result = calculate_permit_cost(lines, people=4, days=6)

        # (30 * 4) + (10 * 4 * 6) = 120 + 240 = 360
        self.assertEqual(result.currency_totals[0].group_total, Decimal("360"))
        self.assertEqual(result.currency_totals[0].per_person, Decimal("90"))

    def test_missing_fee_line_is_excluded_from_total_and_flagged(self):
        lines = [
            FeeLine(name="Park entry", amount=Decimal("30"), currency="USD", unit=UNIT_PER_PERSON),
            FeeLine(name="Special permit", amount=None),
        ]

        result = calculate_permit_cost(lines, people=2, days=1)

        self.assertTrue(result.has_unverified)
        self.assertFalse(result.lines[1].verified)
        self.assertIsNone(result.lines[1].computed_total)
        # Only the verified $30/person line counts toward the total.
        self.assertEqual(result.currency_totals[0].group_total, Decimal("60"))

    def test_all_lines_missing_produces_no_currency_totals(self):
        lines = [FeeLine(name="Special permit", amount=None)]

        result = calculate_permit_cost(lines, people=2, days=1)

        self.assertTrue(result.has_unverified)
        self.assertEqual(result.currency_totals, [])

    def test_mixed_currencies_are_totalled_separately(self):
        lines = [
            FeeLine(name="Park entry", amount=Decimal("30"), currency="USD", unit=UNIT_PER_PERSON),
            FeeLine(name="Local fee", amount=Decimal("1000"), currency="NPR", unit=UNIT_PER_PERSON),
        ]

        result = calculate_permit_cost(lines, people=2, days=1)

        totals_by_currency = {t.currency: t.group_total for t in result.currency_totals}
        self.assertEqual(totals_by_currency, {"USD": Decimal("60"), "NPR": Decimal("2000")})

    def test_rejects_zero_travellers(self):
        with self.assertRaises(ValueError):
            calculate_permit_cost([], people=0, days=1)

    def test_rejects_zero_days(self):
        with self.assertRaises(ValueError):
            calculate_permit_cost([], people=1, days=0)
