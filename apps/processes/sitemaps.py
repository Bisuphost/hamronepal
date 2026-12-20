from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.core.fenegosida_client import get_latest_rate_date
from apps.tourism import services as tourism_services
from apps.tourism.models import Destination, Guide, Itinerary, TrekPermitFee

from .models import Process

# Pages worth indexing but not a primary content type (legal boilerplate etc.)
# get a lower priority than the rest of StaticViewSitemap's entries.
LOW_PRIORITY_NAMES = {
    "core:privacy_policy",
    "core:terms",
    "core:cookie_policy",
    "core:refund_policy",
}


class ProcessSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8
    i18n = True
    alternates = True
    x_default = True

    def items(self):
        return Process.objects.filter(status=Process.Status.PUBLISHED).order_by("slug")

    def lastmod(self, process):
        return process.updated_at

    def location(self, process):
        return reverse("processes:process_detail", kwargs={"slug": process.slug})


class StaticViewSitemap(Sitemap):
    changefreq = "weekly"
    default_priority = 0.6
    i18n = True
    alternates = True
    x_default = True

    def items(self):
        names = [
            "core:home",
            "core:about",
            "core:contact",
            "core:references",
            "core:privacy_policy",
            "core:terms",
            "core:cookie_policy",
            "core:refund_policy",
            "processes:process_list",
            "tourism:destination_list",
            "tourism:trek_permit_list",
            "permit_calculator",
            "date_converter",
            "currency_converter",
            "currency_converter_usd",
            "currency_converter_eur",
            "currency_converter_gbp",
            "currency_converter_inr",
            "currency_converter_aud",
            "gold_silver_price",
            "tools_hub",
        ]
        # These list pages are noindex'd by their own view while they have no
        # real content; keep them out of the sitemap until that flips.
        if Itinerary.objects.filter(status=Itinerary.Status.PUBLISHED).exists():
            names.append("tourism:itinerary_list")
        if Guide.objects.filter(status=Guide.Status.PUBLISHED).exists():
            names.append("tourism:guide_list")
        return names

    def priority(self, name):
        return 0.3 if name in LOW_PRIORITY_NAMES else self.default_priority

    def lastmod(self, name):
        if name == "gold_silver_price":
            return get_latest_rate_date()
        if name == "tourism:trek_permit_list":
            return TrekPermitFee.objects.filter(
                status=TrekPermitFee.Status.PUBLISHED
            ).order_by("-checked_on").values_list("checked_on", flat=True).first()
        if name == "tourism:destination_list":
            return Destination.objects.filter(
                status=Destination.Status.PUBLISHED
            ).order_by("-updated_at").values_list("updated_at", flat=True).first()
        if name == "processes:process_list":
            return Process.objects.filter(
                status=Process.Status.PUBLISHED
            ).order_by("-updated_at").values_list("updated_at", flat=True).first()
        if name == "core:references":
            return tourism_services.get_latest_verification_date()
        return None

    def location(self, name):
        return reverse(name)
