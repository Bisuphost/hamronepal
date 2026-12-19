from django.test import TestCase

from apps.accounts.tests.factories import UserFactory
from apps.tourism.models import Guide, Itinerary, SavedPlace, Trip, TrekPermit, TrekPermitFee, TripDestination

from .factories import DestinationFactory


class PublicBrowsingTests(TestCase):
    def test_home_is_public(self):
        response = self.client.get("/en/tourism/")
        self.assertRedirects(response, "/en/", status_code=301)

    def test_bare_tourism_url_redirects_to_language_homepage(self):
        response = self.client.get("/tourism/")
        self.assertRedirects(response, "/en/", status_code=301, fetch_redirect_response=False)

    def test_destination_list_is_public(self):
        DestinationFactory(title="Pokhara")
        response = self.client.get("/en/tourism/destinations/")
        self.assertContains(response, "Pokhara")

    def test_destination_list_is_indexed_without_filters(self):
        response = self.client.get("/en/tourism/destinations/")
        self.assertContains(response, '<meta name="robots" content="index, follow">')

    def test_destination_list_is_noindexed_with_any_filter_param(self):
        for params in (
            {"category": "heritage"},
            {"season": "autumn"},
            {"interest": "unesco"},
            {"province": "p3"},
            {"month": "4"},
        ):
            response = self.client.get("/en/tourism/destinations/", params)
            self.assertContains(response, '<meta name="robots" content="noindex, follow">', msg_prefix=str(params))

    def test_destination_detail_is_public(self):
        destination = DestinationFactory(title="Lumbini")
        response = self.client.get(f"/en/tourism/destinations/{destination.slug}/")
        self.assertContains(response, "Lumbini")

    def test_draft_destination_404s(self):
        destination = DestinationFactory(title="Unpublished Place")
        destination.status = destination.Status.DRAFT
        destination.save()
        response = self.client.get(f"/en/tourism/destinations/{destination.slug}/")
        self.assertEqual(response.status_code, 404)

    def test_untranslated_destination_is_noindexed_on_nepali_page(self):
        destination = DestinationFactory(title="Lumbini")
        response = self.client.get(f"/np/tourism/destinations/{destination.slug}/")
        self.assertContains(response, '<meta name="robots" content="noindex, follow">')

    def test_untranslated_destination_is_indexed_on_english_page(self):
        destination = DestinationFactory(title="Lumbini")
        response = self.client.get(f"/en/tourism/destinations/{destination.slug}/")
        self.assertNotContains(response, '<meta name="robots" content="noindex, nofollow">')

    def test_translated_destination_is_indexed_on_nepali_page(self):
        destination = DestinationFactory(title="Lumbini")
        destination.title_np = "लुम्बिनी"
        destination.summary_np = "परीक्षणका लागि एउटा गन्तव्य।"
        destination.save()
        response = self.client.get(f"/np/tourism/destinations/{destination.slug}/")
        self.assertNotContains(response, '<meta name="robots" content="noindex, nofollow">')


class ToggleSavedViewTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.destination = DestinationFactory()

    def test_requires_login(self):
        response = self.client.post(f"/en/tourism/destinations/{self.destination.slug}/save/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_toggle_saves_then_unsaves(self):
        self.client.force_login(self.user)
        url = f"/en/tourism/destinations/{self.destination.slug}/save/"

        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(SavedPlace.objects.filter(user=self.user, destination=self.destination).exists())

        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(SavedPlace.objects.filter(user=self.user, destination=self.destination).exists())

    def test_get_not_allowed(self):
        self.client.force_login(self.user)
        response = self.client.get(f"/en/tourism/destinations/{self.destination.slug}/save/")
        self.assertEqual(response.status_code, 405)


class SavedPlacesViewTests(TestCase):
    def test_requires_login(self):
        response = self.client.get("/en/tourism/saved/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_never_shows_another_users_saved_place(self):
        user = UserFactory()
        other_user = UserFactory()
        destination = DestinationFactory(title="Someone else's saved place")
        SavedPlace.objects.create(user=other_user, destination=destination)

        self.client.force_login(user)
        response = self.client.get("/en/tourism/saved/")

        self.assertNotContains(response, "Someone else's saved place")


class TripListViewTests(TestCase):
    def test_anonymous_visitor_can_preview_the_planner(self):
        response = self.client.get("/en/tourism/trips/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Create trip")

    def test_never_shows_another_users_trip(self):
        user = UserFactory()
        other_user = UserFactory()
        Trip.objects.create(user=other_user, title="Someone else's trip")

        self.client.force_login(user)
        response = self.client.get("/en/tourism/trips/")

        self.assertNotContains(response, "Someone else's trip")

    def test_is_noindexed_and_nofollowed(self):
        response = self.client.get("/en/tourism/trips/")
        self.assertContains(response, '<meta name="robots" content="noindex, nofollow">')


class TripCreateViewTests(TestCase):
    def test_requires_login(self):
        response = self.client.post("/en/tourism/trips/create/", {"title": "A trip"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_creates_trip_for_current_user(self):
        user = UserFactory()
        self.client.force_login(user)

        response = self.client.post("/en/tourism/trips/create/", {"title": "My Nepal Trip"})

        trip = Trip.objects.get(user=user, title="My Nepal Trip")
        self.assertRedirects(response, f"/en/tourism/trips/{trip.pk}/")


class TripOwnershipIsolationTests(TestCase):
    def setUp(self):
        self.owner = UserFactory()
        self.intruder = UserFactory()
        self.trip = Trip.objects.create(user=self.owner, title="Owner's trip")
        self.destination = DestinationFactory()

    def test_intruder_cannot_view_trip(self):
        self.client.force_login(self.intruder)
        response = self.client.get(f"/en/tourism/trips/{self.trip.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_intruder_cannot_add_destination_to_trip(self):
        self.client.force_login(self.intruder)
        response = self.client.post(
            f"/en/tourism/trips/{self.trip.pk}/add/{self.destination.slug}/"
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(TripDestination.objects.filter(trip=self.trip).exists())

    def test_intruder_cannot_remove_destination_from_trip(self):
        stop = TripDestination.objects.create(trip=self.trip, destination=self.destination)
        self.client.force_login(self.intruder)

        response = self.client.post(f"/en/tourism/trips/{self.trip.pk}/remove/{stop.pk}/")

        self.assertEqual(response.status_code, 404)
        self.assertTrue(TripDestination.objects.filter(pk=stop.pk).exists())

    def test_intruder_cannot_delete_trip(self):
        self.client.force_login(self.intruder)
        response = self.client.post(f"/en/tourism/trips/{self.trip.pk}/delete/")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Trip.objects.filter(pk=self.trip.pk).exists())

    def test_owner_can_add_and_remove_a_stop(self):
        self.client.force_login(self.owner)

        response = self.client.post(f"/en/tourism/trips/{self.trip.pk}/add/{self.destination.slug}/")
        self.assertEqual(response.status_code, 200)
        stop = TripDestination.objects.get(trip=self.trip, destination=self.destination)

        response = self.client.post(f"/en/tourism/trips/{self.trip.pk}/remove/{stop.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(TripDestination.objects.filter(pk=stop.pk).exists())

    def test_added_destination_disappears_from_picker(self):
        self.client.force_login(self.owner)

        response = self.client.post(f"/en/tourism/trips/{self.trip.pk}/add/{self.destination.slug}/")

        self.assertNotContains(response, f"/add/{self.destination.slug}/")

    def test_removed_destination_reappears_in_picker(self):
        stop = TripDestination.objects.create(trip=self.trip, destination=self.destination)
        self.client.force_login(self.owner)

        response = self.client.post(f"/en/tourism/trips/{self.trip.pk}/remove/{stop.pk}/")

        self.assertContains(response, f"/add/{self.destination.slug}/")


class ItineraryVisibilityTests(TestCase):
    def test_itinerary_link_hidden_from_nav_and_footer_when_none_published(self):
        response = self.client.get("/en/")
        self.assertNotContains(response, "/tourism/itineraries/")

    def test_itinerary_link_shown_once_one_is_published(self):
        Itinerary.objects.create(
            title="A trip",
            slug="a-trip",
            days=3,
            status=Itinerary.Status.PUBLISHED,
            source_url="https://example.com",
            checked_on="2026-01-01",
        )
        response = self.client.get("/en/")
        self.assertContains(response, "/tourism/itineraries/")

    def test_empty_itinerary_list_is_noindexed(self):
        response = self.client.get("/en/tourism/itineraries/")
        self.assertContains(response, '<meta name="robots" content="noindex, follow">')

    def test_itinerary_list_is_indexed_once_one_is_published(self):
        Itinerary.objects.create(
            title="A trip",
            slug="a-trip",
            days=3,
            status=Itinerary.Status.PUBLISHED,
            source_url="https://example.com",
            checked_on="2026-01-01",
        )
        response = self.client.get("/en/tourism/itineraries/")
        self.assertNotContains(response, '<meta name="robots" content="noindex, nofollow">')


class GuideVisibilityTests(TestCase):
    def test_empty_guide_list_is_noindexed(self):
        response = self.client.get("/en/tourism/guides/")
        self.assertContains(response, '<meta name="robots" content="noindex, follow">')

    def test_guide_list_is_indexed_once_one_is_published(self):
        Guide.objects.create(
            title="A guide",
            slug="a-guide",
            author=UserFactory(),
            status=Guide.Status.PUBLISHED,
            source_url="https://example.com",
            checked_on="2026-01-01",
        )
        response = self.client.get("/en/tourism/guides/")
        self.assertNotContains(response, '<meta name="robots" content="noindex">')


class MonthDestinationsPartialViewTests(TestCase):
    def test_filters_by_requested_month(self):
        DestinationFactory(title="April pick", best_months=[4])
        DestinationFactory(title="Other month", best_months=[9])

        response = self.client.get("/en/tourism/by-month/?month=4")

        self.assertContains(response, "April pick")
        self.assertNotContains(response, "Other month")

    def test_invalid_month_falls_back_to_current_month(self):
        response = self.client.get("/en/tourism/by-month/?month=nonsense")
        self.assertEqual(response.status_code, 200)


class PermitCalculatorViewTests(TestCase):
    def setUp(self):
        self.permit = TrekPermit.objects.create(route="Everest Base Camp", slug="everest-base-camp")

    def test_empty_state_with_no_params(self):
        response = self.client.get("/en/tools/trek-permit-calculator/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose a trek region to get started.")

    def test_computes_total_for_verified_fee(self):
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

        response = self.client.get(
            "/en/tools/trek-permit-calculator/",
            {"region": "everest-base-camp", "nat": "Foreign nationals", "people": "2", "days": "1"},
        )

        self.assertContains(response, "USD 60.00")

    def test_unverified_fee_is_excluded_with_note(self):
        TrekPermitFee.objects.create(
            trek_permit=self.permit,
            name="Park entry",
            amount=30,
            currency="USD",
            unit=TrekPermitFee.Unit.PER_PERSON,
            applies_to="Foreign nationals",
            status=TrekPermitFee.Status.DRAFT,
        )

        response = self.client.get(
            "/en/tools/trek-permit-calculator/",
            {"region": "everest-base-camp", "nat": "Foreign nationals", "people": "2", "days": "1"},
        )

        self.assertContains(response, "Fee not verified yet")
        self.assertContains(response, "No verified fees to total yet for this combination.")

    def test_invalid_people_shows_clear_error(self):
        TrekPermitFee.objects.create(
            trek_permit=self.permit, name="Park entry", amount=30, unit=TrekPermitFee.Unit.PER_PERSON,
            applies_to="Foreign nationals", status=TrekPermitFee.Status.PUBLISHED,
            source_url="https://example.com", checked_on="2026-01-01",
        )

        response = self.client.get(
            "/en/tools/trek-permit-calculator/",
            {"region": "everest-base-camp", "nat": "Foreign nationals", "people": "0", "days": "1"},
        )

        self.assertContains(response, "Number of travellers must be between 1 and 50.")

    def test_clean_url_is_indexed_but_query_params_are_not(self):
        clean = self.client.get("/en/tools/trek-permit-calculator/")
        self.assertNotContains(clean, '<meta name="robots" content="noindex, nofollow">')

        with_params = self.client.get("/en/tools/trek-permit-calculator/", {"region": "everest-base-camp"})
        self.assertContains(with_params, '<meta name="robots" content="noindex, follow">')

    def test_htmx_request_returns_only_the_results_fragment(self):
        response = self.client.get(
            "/en/tools/trek-permit-calculator/",
            {"region": "everest-base-camp", "nat": "Foreign nationals", "people": "2", "days": "1"},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="permit-calculator-results"')
        self.assertNotContains(response, "<form")

    def test_plain_request_returns_the_full_page(self):
        response = self.client.get(
            "/en/tools/trek-permit-calculator/",
            {"region": "everest-base-camp", "nat": "Foreign nationals", "people": "2", "days": "1"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="permit-calculator-results"')
        self.assertContains(response, "<form")

    def test_calculator_link_shown_on_linked_destination_page(self):
        destination = DestinationFactory(slug="everest-khumbu-region", title="Everest / Khumbu Region")
        self.permit.related_destinations.add(destination)

        response = self.client.get(f"/en/tourism/destinations/{destination.slug}/")

        self.assertContains(response, "/tools/trek-permit-calculator/?region=everest-base-camp")
