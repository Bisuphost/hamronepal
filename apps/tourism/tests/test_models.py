from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.tourism.models import (
    Destination,
    EmergencyNumber,
    Festival,
    Guide,
    Itinerary,
    RecentlyViewedDestination,
    SavedPlace,
    TrekPermit,
    Trip,
    TripDestination,
    VisaFee,
)

from .factories import DestinationFactory


class SavedPlaceModelTests(TestCase):
    def test_str(self):
        user = UserFactory(email="traveler@example.com")
        destination = DestinationFactory(title="Pokhara")
        saved = SavedPlace.objects.create(user=user, destination=destination)
        self.assertIn("traveler@example.com", str(saved))
        self.assertIn("Pokhara", str(saved))

    def test_user_cannot_save_same_destination_twice(self):
        user = UserFactory()
        destination = DestinationFactory()
        SavedPlace.objects.create(user=user, destination=destination)
        with self.assertRaises(IntegrityError):
            SavedPlace.objects.create(user=user, destination=destination)


class RecentlyViewedDestinationModelTests(TestCase):
    def test_user_cannot_have_duplicate_recently_viewed_rows(self):
        user = UserFactory()
        destination = DestinationFactory()
        RecentlyViewedDestination.objects.create(user=user, destination=destination)
        with self.assertRaises(IntegrityError):
            RecentlyViewedDestination.objects.create(user=user, destination=destination)


class TripModelTests(TestCase):
    def test_str_is_title(self):
        trip = Trip.objects.create(user=UserFactory(), title="Autumn Nepal Trip")
        self.assertEqual(str(trip), "Autumn Nepal Trip")


class TripDestinationModelTests(TestCase):
    def test_ordering_follows_order_field(self):
        trip = Trip.objects.create(user=UserFactory(), title="A trip")
        second = DestinationFactory(title="Second stop")
        first = DestinationFactory(title="First stop")
        TripDestination.objects.create(trip=trip, destination=second, order=1)
        TripDestination.objects.create(trip=trip, destination=first, order=0)

        stops = list(trip.stops.all())

        self.assertEqual(stops[0].destination, first)
        self.assertEqual(stops[1].destination, second)


class PublishValidationTests(TestCase):
    """A published factual record must carry a source and a checked date -
    enforced at the model level (clean()), not just as a service convention."""

    def test_destination_cannot_publish_without_source(self):
        destination = DestinationFactory(status=Destination.Status.DRAFT, source_url="", last_verified_at=None)
        destination.status = Destination.Status.PUBLISHED
        with self.assertRaises(ValidationError):
            destination.full_clean()

    def test_destination_can_publish_with_source_and_date(self):
        destination = DestinationFactory(
            status=Destination.Status.PUBLISHED,
            source_url="https://example.gov.np/place",
            last_verified_at=timezone.localdate(),
        )
        destination.full_clean()

    def test_emergency_number_cannot_publish_without_source(self):
        number = EmergencyNumber(name="Tourist police", number="1144", status="published")
        with self.assertRaises(ValidationError):
            number.full_clean()

    def test_emergency_number_can_publish_with_source_and_date(self):
        number = EmergencyNumber(
            name="Tourist police",
            number="1144",
            status="published",
            source_url="https://www.gov.uk/foreign-travel-advice/nepal/getting-help",
            checked_on=timezone.localdate(),
        )
        number.full_clean()

    def test_visa_fee_cannot_publish_without_source(self):
        fee = VisaFee(duration_days=15, fee_usd="30.00", status="published")
        with self.assertRaises(ValidationError):
            fee.full_clean()

    def test_festival_draft_does_not_need_a_source(self):
        festival = Festival(name="Indra Jatra", start_date=timezone.localdate(), status="draft")
        festival.full_clean()

    def test_trek_permit_cannot_publish_without_source(self):
        permit = TrekPermit(route="Everest Base Camp", slug="ebc", permit_names="TIMS, Sagarmatha entry", status="published")
        with self.assertRaises(ValidationError):
            permit.full_clean()

    def test_guide_cannot_publish_without_source(self):
        guide = Guide(title="Packing for the Himalayas", slug="packing-himalayas", author=UserFactory(), status="published")
        with self.assertRaises(ValidationError):
            guide.full_clean()

    def test_itinerary_cannot_publish_without_source(self):
        itinerary = Itinerary(title="Classic 7-day loop", slug="classic-7-day-loop", days=7, status="published")
        with self.assertRaises(ValidationError):
            itinerary.full_clean()
