import datetime as dt
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from apps.core.models import ExchangeRate


def seed_rates(rate_date=None):
    rate_date = rate_date or dt.date.today()
    ExchangeRate.objects.create(iso3="USD", name="U.S. Dollar", unit=1, buy="147.40", sell="148.00", rate_date=rate_date)
    ExchangeRate.objects.create(iso3="INR", name="Indian Rupee", unit=100, buy="160.00", sell="160.15", rate_date=rate_date)


@mock.patch("apps.core.views.nrb_client.ensure_fresh", return_value=None)
class CurrencyConverterViewTests(TestCase):
    def test_renders_with_no_query_params(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Currency Converter")
        mock_ensure_fresh.assert_called_once()

    def test_converts_to_npr_with_valid_params(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter"), {"amount": "100", "cur": "USD", "dir": "to_npr"})
        self.assertContains(response, "14740.00")

    def test_converts_from_npr_with_valid_params(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter"), {"amount": "160.15", "cur": "INR", "dir": "from_npr"})
        self.assertContains(response, "100.00")

    def test_invalid_amount_shows_error(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter"), {"amount": "not-a-number", "cur": "USD"})
        self.assertContains(response, "Enter a valid amount.")

    def test_unknown_currency_shows_error(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter"), {"cur": "ZZZ"})
        self.assertContains(response, "isn&#x27;t available")

    def test_htmx_request_returns_partial_only(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(
            reverse("currency_converter"), {"amount": "100", "cur": "USD"}, HTTP_HX_REQUEST="true"
        )
        self.assertContains(response, "NPR 14740.00")
        self.assertNotContains(response, "Rates today")

    def test_query_params_set_noindex(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter"), {"amount": "100"})
        self.assertContains(response, "noindex")

    def test_no_params_are_indexable(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter"))
        self.assertContains(response, "index, follow")

    def test_stale_rate_shows_warning(self, mock_ensure_fresh):
        seed_rates(rate_date=dt.date.today() - dt.timedelta(days=10))
        response = self.client.get(reverse("currency_converter"))
        self.assertContains(response, "older than usual")

    def test_fresh_rate_shows_no_warning(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter"))
        self.assertNotContains(response, "older than usual")

    def test_no_stored_rates_does_not_crash(self, mock_ensure_fresh):
        response = self.client.get(reverse("currency_converter"))
        self.assertEqual(response.status_code, 200)

    def test_forced_currency_subpage_hides_select(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter_usd"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="currency-select"')
        self.assertContains(response, "USD to NPR")

    def test_forced_currency_subpage_is_indexable_with_no_params(self, mock_ensure_fresh):
        seed_rates()
        response = self.client.get(reverse("currency_converter_usd"))
        self.assertContains(response, "index, follow")
