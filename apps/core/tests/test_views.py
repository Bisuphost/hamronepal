from django.test import TestCase
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.processes import services
from apps.processes.tests.factories import ProcessCategoryFactory, ProcessFactory, ProcessSourceFactory
from apps.tasks.models import Task
from apps.tourism.models import EmergencyNumber, Festival, Itinerary, TrekPermit, VisaFee
from apps.tourism.tests.factories import DestinationFactory


class HomeViewTests(TestCase):
    def test_home_renders(self):
        response = self.client.get("/en/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Plan your Nepal trip without the guesswork")

    def test_draft_only_sections_are_hidden(self):
        TrekPermit.objects.create(
            route="Everest Base Camp", slug="ebc", permit_names="TIMS", status="draft"
        )
        Festival.objects.create(name="Indra Jatra", start_date=timezone.localdate(), status="draft")
        Itinerary.objects.create(title="Classic 7-day loop", slug="classic-7-day-loop", days=7, status="draft")

        response = self.client.get("/en/")

        self.assertNotContains(response, "Everest Base Camp")
        self.assertNotContains(response, "Indra Jatra")
        self.assertNotContains(response, "Classic 7-day loop")

    def test_published_visa_fees_and_emergency_numbers_render(self):
        VisaFee.objects.create(
            duration_days=15,
            fee_usd="30.00",
            status="published",
            source_url="https://ntb.gov.np/plan-your-trip/before-you-come/tourist-visa",
            checked_on=timezone.localdate(),
        )
        EmergencyNumber.objects.create(
            name="Tourist police",
            number="1144",
            status="published",
            source_url="https://www.gov.uk/foreign-travel-advice/nepal/getting-help",
            checked_on=timezone.localdate(),
        )

        response = self.client.get("/en/")

        self.assertContains(response, "1144")
        self.assertContains(response, "$30")

    def test_where_to_go_section_hidden_with_no_published_destinations(self):
        response = self.client.get("/en/")
        self.assertNotContains(response, 'id="where-to-go"')

    def test_where_to_go_section_shows_published_destinations(self):
        DestinationFactory(title="Pokhara Valley")

        response = self.client.get("/en/")

        self.assertContains(response, 'id="where-to-go"')
        self.assertContains(response, "Pokhara Valley")

    def test_situation_tile_with_results_leads_to_real_content(self):
        user = UserFactory()
        business = ProcessCategoryFactory(name="Business", slug="business")
        process = ProcessFactory(title="Register a company", category=business)
        ProcessSourceFactory(process=process)
        services.publish_new_version(process, user)

        tile_url = services.get_homepage_situations()[0]["url"]

        list_response = self.client.get(tile_url)
        self.assertContains(list_response, "Register a company")


class LegalPageViewTests(TestCase):
    def test_privacy_policy_renders(self):
        response = self.client.get("/en/privacy/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Privacy Policy")
        self.assertContains(response, "contact@hamronepal.com")

    def test_terms_renders(self):
        response = self.client.get("/en/terms/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Terms and Conditions")

    def test_cookie_policy_lists_the_real_cookies(self):
        response = self.client.get("/en/cookies/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "sessionid")
        self.assertContains(response, "csrftoken")
        self.assertContains(response, "django_language")

    def test_refund_policy_renders(self):
        response = self.client.get("/en/refunds/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Refund Policy")

    def test_footer_links_to_all_legal_pages(self):
        response = self.client.get("/en/")
        self.assertContains(response, 'href="/en/privacy/"')
        self.assertContains(response, 'href="/en/terms/"')
        self.assertContains(response, 'href="/en/cookies/"')
        self.assertContains(response, 'href="/en/refunds/"')


class DashboardViewTests(TestCase):
    def setUp(self):
        self.user = UserFactory()

    def test_dashboard_requires_login(self):
        response = self.client.get("/en/dashboard/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_empty_dashboard_shows_empty_states(self):
        self.client.force_login(self.user)
        response = self.client.get("/en/dashboard/")
        self.assertContains(response, "not tracking any processes")
        self.assertContains(response, "Nothing needs your attention right now.")

    def test_dashboard_shows_active_process_and_task(self):
        process = ProcessFactory(title="Trackable Process")
        ProcessSourceFactory(process=process)
        services.publish_new_version(process, self.user)
        services.start_tracking(self.user, process, None)
        Task.objects.create(user=self.user, title="A pending task")

        self.client.force_login(self.user)
        response = self.client.get("/en/dashboard/")

        self.assertContains(response, "Trackable Process")
        self.assertContains(response, "A pending task")
