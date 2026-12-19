from unittest.mock import patch

from django.test import TestCase

from apps.accounts.tests.factories import UserFactory
from apps.tourism import services
from apps.tourism.models import Destination, Season, TrekPermit, TrekPermitFee, TripDestination

from .factories import DestinationCategoryFactory, DestinationFactory


class SearchDestinationsTests(TestCase):
    def setUp(self):
        self.heritage = DestinationCategoryFactory(name="Heritage & Culture", slug="heritage-culture")
        self.nature = DestinationCategoryFactory(name="Nature & Wildlife", slug="nature-wildlife")
        self.kathmandu = DestinationFactory(title="Kathmandu Valley", region="Kathmandu Valley", category=self.heritage)
        self.chitwan = DestinationFactory(title="Chitwan National Park", region="Chitwan, Terai", category=self.nature)
        self.draft = DestinationFactory(title="Draft Place", status=Destination.Status.DRAFT)

    def test_only_published_destinations_are_returned(self):
        results = services.search_destinations()
        self.assertNotIn(self.draft, list(results))

    def test_query_matches_title(self):
        results = services.search_destinations(query="kathmandu")
        self.assertEqual(list(results), [self.kathmandu])

    def test_query_matches_region(self):
        results = services.search_destinations(query="terai")
        self.assertEqual(list(results), [self.chitwan])

    def test_category_filter(self):
        results = services.search_destinations(category_slug="nature-wildlife")
        self.assertEqual(list(results), [self.chitwan])


class SavedPlaceServiceTests(TestCase):
    def test_toggle_saves_then_unsaves(self):
        user = UserFactory()
        destination = DestinationFactory()

        first_toggle = services.toggle_saved_place(user, destination)
        second_toggle = services.toggle_saved_place(user, destination)

        self.assertTrue(first_toggle)
        self.assertFalse(second_toggle)

    def test_get_saved_destination_ids_empty_for_anonymous(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertEqual(services.get_saved_destination_ids(AnonymousUser()), set())


class SeasonServiceTests(TestCase):
    def test_get_destinations_in_season_filters_by_current_season(self):
        autumn_destination = DestinationFactory(title="Autumn pick", best_season=Season.AUTUMN)
        DestinationFactory(title="Winter pick", best_season=Season.WINTER)

        with patch("apps.tourism.services.current_season", return_value=Season.AUTUMN):
            results = services.get_destinations_in_season()

        self.assertEqual([d.title for d in results], ["Autumn pick"])

    def test_no_current_season_returns_empty(self):
        DestinationFactory(best_season=Season.AUTUMN)

        with patch("apps.tourism.services.current_season", return_value=None):
            results = services.get_destinations_in_season()

        self.assertEqual(results, [])


class FeaturedDestinationsOrderingTests(TestCase):
    def test_good_now_destinations_are_sorted_first(self):
        not_now = DestinationFactory(title="Not in season", best_months=[1])
        good_now = DestinationFactory(title="Good right now", best_months=[6])

        with patch("apps.tourism.services.timezone") as mock_timezone:
            mock_timezone.localdate.return_value.month = 6
            results = services.get_featured_destinations(limit=5)

        self.assertEqual(list(results), [good_now, not_now])


class DestinationsForMonthTests(TestCase):
    def test_filters_by_exact_month(self):
        DestinationFactory(title="April pick", best_months=[4])
        DestinationFactory(title="Other month", best_months=[9])

        result = services.get_destinations_for_month(4)

        self.assertEqual(result["month"], 4)
        self.assertEqual([d.title for d in result["destinations"]], ["April pick"])

    def test_falls_back_to_season_when_no_destination_has_the_exact_month(self):
        destination = DestinationFactory(title="Autumn pick", best_season=Season.AUTUMN, best_months=[])

        result = services.get_destinations_for_month(9)

        self.assertEqual([d.title for d in result["destinations"]], [destination.title])

    def test_defaults_to_current_month(self):
        with patch("apps.tourism.services.timezone") as mock_timezone:
            mock_timezone.localdate.return_value.month = 7
            result = services.get_destinations_for_month()

        self.assertEqual(result["month"], 7)


class TripServiceTests(TestCase):
    def test_add_destination_to_trip(self):
        user = UserFactory()
        trip = services.create_trip(user, title="A trip")
        destination = DestinationFactory()

        stop = services.add_destination_to_trip(trip, destination)

        self.assertIsNotNone(stop)
        self.assertEqual(trip.stops.count(), 1)

    def test_adding_same_destination_twice_does_not_duplicate(self):
        user = UserFactory()
        trip = services.create_trip(user, title="A trip")
        destination = DestinationFactory()

        services.add_destination_to_trip(trip, destination)
        second_attempt = services.add_destination_to_trip(trip, destination)

        self.assertIsNone(second_attempt)
        self.assertEqual(trip.stops.count(), 1)

    def test_remove_trip_destination(self):
        user = UserFactory()
        trip = services.create_trip(user, title="A trip")
        destination = DestinationFactory()
        stop = services.add_destination_to_trip(trip, destination)

        services.remove_trip_destination(stop)

        self.assertFalse(TripDestination.objects.filter(pk=stop.pk).exists())

    def test_get_trip_destination_ids(self):
        user = UserFactory()
        trip = services.create_trip(user, title="A trip")
        destination = DestinationFactory()
        services.add_destination_to_trip(trip, destination)

        self.assertEqual(services.get_trip_destination_ids(trip), {destination.id})


class PermitFeeLineServiceTests(TestCase):
    def setUp(self):
        self.permit = TrekPermit.objects.create(route="Everest Base Camp", slug="everest-base-camp")

    def test_published_fee_matching_nationality_is_returned_verified(self):
        TrekPermitFee.objects.create(
            trek_permit=self.permit,
            name="Park entry",
            amount=30,
            currency="USD",
            unit=TrekPermitFee.Unit.PER_PERSON,
            applies_to="Foreign nationals",
            status=TrekPermitFee.Status.PUBLISHED,
            source_url="https://example.com",
            checked_on="2026-01-01",
        )

        lines = services.get_permit_fee_lines(self.permit, "Foreign nationals")

        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].amount, 30)

    def test_fee_for_a_different_nationality_is_excluded(self):
        TrekPermitFee.objects.create(
            trek_permit=self.permit,
            name="Park entry",
            amount=15,
            currency="USD",
            unit=TrekPermitFee.Unit.PER_PERSON,
            applies_to="SAARC nationals",
            status=TrekPermitFee.Status.PUBLISHED,
            source_url="https://example.com",
            checked_on="2026-01-01",
        )

        lines = services.get_permit_fee_lines(self.permit, "Foreign nationals")

        self.assertEqual(len(lines), 1)
        self.assertIsNone(lines[0].amount)

    def test_draft_fee_is_shown_as_unverified(self):
        TrekPermitFee.objects.create(
            trek_permit=self.permit,
            name="Park entry",
            amount=30,
            currency="USD",
            unit=TrekPermitFee.Unit.PER_PERSON,
            applies_to="Foreign nationals",
            status=TrekPermitFee.Status.DRAFT,
        )

        lines = services.get_permit_fee_lines(self.permit, "Foreign nationals")

        self.assertEqual(len(lines), 1)
        self.assertIsNone(lines[0].amount)

    def test_calculator_nationalities_are_distinct_applies_to_values(self):
        TrekPermitFee.objects.create(
            trek_permit=self.permit, name="A", amount=1, unit=TrekPermitFee.Unit.PER_PERSON,
            applies_to="Foreign nationals",
        )
        TrekPermitFee.objects.create(
            trek_permit=self.permit, name="B", amount=1, unit=TrekPermitFee.Unit.PER_PERSON,
            applies_to="SAARC nationals",
        )
        TrekPermitFee.objects.create(
            trek_permit=self.permit, name="C", amount=1, unit=TrekPermitFee.Unit.PER_PERSON,
            applies_to="Foreign nationals",
        )

        self.assertEqual(
            sorted(services.get_calculator_nationalities()), ["Foreign nationals", "SAARC nationals"]
        )
