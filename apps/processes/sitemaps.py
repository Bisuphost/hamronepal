from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.core.fenegosida_client import get_latest_rate_date

from .models import Process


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
    priority = 0.6
    i18n = True
    alternates = True
    x_default = True

    def items(self):
        return [
            "core:home",
            "processes:process_list",
            "tourism:destination_list",
            "licenses:check",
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

    def lastmod(self, name):
        if name == "gold_silver_price":
            return get_latest_rate_date()
        return None

    def location(self, name):
        return reverse(name)
