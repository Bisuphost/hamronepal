import datetime as dt
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from apps.core.models import MetalRate


def seed_rates(rate_date=None, gold_price="249200", prev="249900"):
    rate_date = rate_date or dt.date.today()
    MetalRate.objects.create(metal="gold", grade="hallmark", unit="tola", price=gold_price, prev_price=prev, rate_date=rate_date)
    MetalRate.objects.create(metal="gold", grade="hallmark", unit="g10", price="213650", prev_price="214250", rate_date=rate_date)
    MetalRate.objects.create(metal="silver", grade="fine", unit="tola", price="3130", prev_price="3150", rate_date=rate_date)
    MetalRate.objects.create(metal="silver", grade="fine", unit="g10", price="2683.5", prev_price="2700", rate_date=rate_date)


@mock.patch("apps.core.views.fenegosida_client.ensure_fresh", return_value=None)
class GoldSilverPriceViewTests(TestCase):
    def test_renders_with_no_query_params(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Gold & Silver Price in Nepal")
        mock_ensure_fresh.assert_called_once()

    def test_shows_both_metal_prices(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"))
        self.assertContains(response, "249200.00")
        self.assertContains(response, "3130.00")

    def test_calculator_computes_value_for_tola(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"), {"metal": "gold", "weight": "2", "unit": "tola"})
        self.assertContains(response, "498400.00")

    def test_calculator_computes_value_for_gram(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"), {"metal": "silver", "weight": "10", "unit": "gram"})
        self.assertContains(response, "2683.50")

    def test_invalid_weight_shows_error(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"), {"metal": "gold", "weight": "not-a-number", "unit": "tola"})
        self.assertContains(response, "Enter a valid weight.")

    def test_negative_weight_shows_error(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"), {"metal": "gold", "weight": "-1", "unit": "tola"})
        self.assertContains(response, "Enter a valid weight.")

    def test_unknown_metal_shows_error(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"), {"metal": "platinum", "weight": "1", "unit": "tola"})
        self.assertContains(response, "Choose gold or silver.")

    def test_htmx_request_returns_partial_only(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(
            reverse("gold_silver_price"), {"metal": "gold", "weight": "1", "unit": "tola"}, HTTP_HX_REQUEST="true"
        )
        self.assertContains(response, "249200.00")
        self.assertNotContains(response, "A few facts")

    def test_query_params_set_noindex(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"), {"metal": "gold", "weight": "1", "unit": "tola"})
        self.assertContains(response, "noindex")

    def test_no_params_are_indexable(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"))
        self.assertContains(response, "index, follow")

    def test_stale_rate_shows_warning(self, mock_ensure_fresh):
        seed_rates(rate_date=dt.date.today() - dt.timedelta(days=10))
        response = self.client.get(reverse("gold_silver_price"))
        self.assertContains(response, "more than 3 days ago")

    def test_fresh_rate_shows_no_warning(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("gold_silver_price"))
        self.assertNotContains(response, "more than 3 days ago")

    def test_no_stored_rates_does_not_crash(self, mock_ensure_fresh):
        response = self.client.get(reverse("gold_silver_price"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rate not available right now.")

    def test_price_up_shows_up_badge(self, mock_ensure_fresh):
        seed_rates(gold_price="250000", prev="249000")
        response = self.client.get(reverse("gold_silver_price"))
        self.assertContains(response, "Up")

    def test_hub_page_links_to_gold_silver_price(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("tools_hub"))
        self.assertContains(response, reverse("gold_silver_price"))
