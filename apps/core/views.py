from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_GET

from apps.core.seo import build_website_json_ld, to_json_ld_script
from apps.dashboard import services as dashboard_services
from apps.dashboard.forms import UserDocumentForm
from apps.tasks.forms import TaskForm
from apps.tourism import services as tourism_services


def home_view(request):
    website_json_ld = build_website_json_ld(
        request.build_absolute_uri(reverse("core:home")),
        request.build_absolute_uri(reverse("tourism:destination_list")),
    )
    return render(
        request,
        "core/home.html",
        {
            "website_json_ld": to_json_ld_script(website_json_ld),
            "featured_destinations": tourism_services.get_featured_destinations(limit=8),
            "this_month_destinations": tourism_services.get_destinations_for_this_month(),
            "interest_tags": tourism_services.get_interest_tags_with_published_places(),
            "season_cards": tourism_services.get_season_cards(),
            "itineraries": tourism_services.get_published_itineraries(),
            "trek_permits": tourism_services.get_published_trek_permits(),
            "visa_fees": tourism_services.get_published_visa_fees(),
            "festivals": tourism_services.get_upcoming_festivals(),
            "emergency_numbers": tourism_services.get_published_emergency_numbers(),
            "saved_destination_ids": tourism_services.get_saved_destination_ids(request.user),
            "page_title": _("Nepal Travel Guide: Places, Permits and Itineraries | HamroNepal"),
            "meta_description": _(
                "Plan a trip to Nepal with real destinations, visa fees, trek permits, festival "
                "dates and ready-made itineraries - every fact cited to its source and checked date."
            ),
        },
    )


def bare_tourism_redirect_view(request):
    return redirect(f"/{get_language()}/", permanent=True)


@require_GET
def robots_txt_view(request):
    sitemap_url = request.build_absolute_uri(reverse("sitemap"))
    lines = [
        "User-agent: *",
        "Disallow: /admin/",
        "",
        f"Sitemap: {sitemap_url}",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


def privacy_policy_view(request):
    return render(
        request,
        "core/legal/privacy_policy.html",
        {"meta_description": _("How HamroNepal collects, uses, and protects your information.")},
    )


def terms_view(request):
    return render(
        request,
        "core/legal/terms.html",
        {"meta_description": _("The terms that govern your use of HamroNepal.")},
    )


def cookie_policy_view(request):
    return render(
        request,
        "core/legal/cookie_policy.html",
        {"meta_description": _("Which cookies HamroNepal uses, and why.")},
    )


def refund_policy_view(request):
    return render(
        request,
        "core/legal/refund_policy.html",
        {"meta_description": _("HamroNepal's refund policy.")},
    )


@login_required
def dashboard_view(request):
    dashboard_services.sync_notifications(request.user)
    context = dashboard_services.get_dashboard_context(request.user)
    context.update(
        {
            "task_form": TaskForm(),
            "document_form": UserDocumentForm(prefix="document"),
            "saved_process_ids": dashboard_services.get_saved_process_ids(request.user),
        }
    )
    context.update(dashboard_services.get_sidebar_context(request.user))
    return render(request, "core/dashboard.html", context)
