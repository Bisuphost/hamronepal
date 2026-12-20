import re

from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.templatetags.static import static
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from django.views.static import serve
from django_ratelimit.decorators import ratelimit

from apps.core.views import (
    bare_tourism_redirect_view,
    currency_converter_view,
    date_converter_bs_days_view,
    date_converter_view,
    gold_silver_price_view,
    robots_txt_view,
    style_guide_view,
    tools_hub_view,
)
from apps.processes.sitemaps import ProcessSitemap, StaticViewSitemap
from apps.tourism.sitemaps import DestinationSitemap
from apps.tourism.views import permit_calculator_view

sitemaps = {
    "processes": ProcessSitemap,
    "tourism": DestinationSitemap,
    "static": StaticViewSitemap,
}


@ratelimit(key="ip", rate="10/m", method="POST", block=True)
def admin_login_view(request, *args, **kwargs):
    return admin.site.login(request, *args, **kwargs)


urlpatterns = [
    path("admin/login/", admin_login_view, name="admin_login_ratelimited"),
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("robots.txt", robots_txt_view, name="robots_txt"),
    path(
        "favicon.ico",
        RedirectView.as_view(url=static("img/favicon/favicon.ico"), permanent=True),
    ),
    path("tourism/", bare_tourism_redirect_view, name="bare_tourism_redirect"),
]

if settings.DEBUG:
    import debug_toolbar

    urlpatterns += [
        path("__debug__/", include(debug_toolbar.urls)),
        path("__dev__/style-guide/", style_guide_view, name="style_guide"),
    ]

urlpatterns += [
    re_path(
        r"^%s(?P<path>.*)$" % re.escape(settings.MEDIA_URL.lstrip("/")),
        serve,
        {"document_root": settings.MEDIA_ROOT},
    ),
]

urlpatterns += i18n_patterns(
    path("", include("apps.core.urls")),
    path("", include("apps.processes.urls")),
    path("tourism/", include("apps.tourism.urls")),
    path("license/", include("apps.licenses.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("tasks/", include("apps.tasks.urls")),
    path("wallet/", include("apps.wallet.urls")),
    path("dashboard/", include("apps.dashboard.urls")),
    path("tools/trek-permit-calculator/", permit_calculator_view, name="permit_calculator"),
    path("tools/nepali-date-converter/", date_converter_view, name="date_converter"),
    path("tools/nepali-date-converter/bs-days/", date_converter_bs_days_view, name="date_converter_bs_days"),
    path("tools/currency-converter/", currency_converter_view, name="currency_converter"),
    path(
        "tools/currency-converter/usd-to-npr/",
        currency_converter_view,
        {"cur": "usd"},
        name="currency_converter_usd",
    ),
    path(
        "tools/currency-converter/eur-to-npr/",
        currency_converter_view,
        {"cur": "eur"},
        name="currency_converter_eur",
    ),
    path(
        "tools/currency-converter/gbp-to-npr/",
        currency_converter_view,
        {"cur": "gbp"},
        name="currency_converter_gbp",
    ),
    path(
        "tools/currency-converter/inr-to-npr/",
        currency_converter_view,
        {"cur": "inr"},
        name="currency_converter_inr",
    ),
    path(
        "tools/currency-converter/aud-to-npr/",
        currency_converter_view,
        {"cur": "aud"},
        name="currency_converter_aud",
    ),
    path("tools/gold-silver-price-nepal/", gold_silver_price_view, name="gold_silver_price"),
    path("tools/", tools_hub_view, name="tools_hub"),
)
