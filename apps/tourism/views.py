from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from apps.core.seo import build_breadcrumb_json_ld, build_webpage_json_ld, to_json_ld_script
from apps.core.translation_audit import noindex_for_untranslated
from apps.processes.models import Process

from . import permit_cost, services
from .forms import TripForm
from .models import Destination, DestinationCategory, Guide, Itinerary, Trip, TrekPermitFee, TripDestination
from .seo import build_guide_article_json_ld, build_permit_calculator_json_ld, build_tourist_destination_json_ld


def tourism_home_view(request):
    # The tourism homepage content now lives at the site root (core:home);
    # this used to be a separate page with mostly the same sections.
    return redirect("core:home", permanent=True)


def destination_list_view(request):
    query = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "").strip()
    season = request.GET.get("season", "").strip()
    interest_slug = request.GET.get("interest", "").strip()
    province_code = request.GET.get("province", "").strip()
    month = request.GET.get("month", "").strip()
    results = services.annotate_tints(
        services.search_destinations(query, category_slug, season, interest_slug, province_code, month)
    )
    return render(
        request,
        "tourism/destination_list.html",
        {
            "query": query,
            "category_slug": category_slug,
            "season": season,
            "interest_slug": interest_slug,
            "province_code": province_code,
            "month": month,
            "categories": DestinationCategory.objects.all(),
            "results": results,
            "saved_destination_ids": services.get_saved_destination_ids(request.user),
            "page_title": _("Nepal travel destinations"),
            "meta_description": _(
                "Real, verified travel destinations across Nepal, from heritage cities and "
                "national parks to Himalayan treks, each with a checked source and date."
            ),
            "noindex": bool(query or category_slug or season or interest_slug or province_code or month),
        },
    )


def destination_detail_view(request, slug):
    destination = get_object_or_404(
        Destination.objects.select_related("category").prefetch_related(
            "highlights", "related_processes", "trek_permits"
        ),
        slug=slug,
        status=Destination.Status.PUBLISHED,
    )
    highlights = list(destination.highlights.order_by("kind", "order"))
    related_processes = list(destination.related_processes.filter(status=Process.Status.PUBLISHED))
    trek_permits = list(destination.trek_permits.all())

    is_saved = False
    user_trips = []
    if request.user.is_authenticated:
        is_saved = destination.id in services.get_saved_destination_ids(request.user)
        services.record_destination_view(request.user, destination)
        user_trips = list(services.get_user_trips(request.user))

    image_url = request.build_absolute_uri(destination.image.url) if destination.image else None
    destination_json_ld = to_json_ld_script(build_tourist_destination_json_ld(destination, image_url=image_url))
    breadcrumb_json_ld = to_json_ld_script(
        build_breadcrumb_json_ld(
            [
                (_("Home"), request.build_absolute_uri(reverse("core:home"))),
                (_("Destinations"), request.build_absolute_uri(reverse("tourism:destination_list"))),
                (destination.title, request.build_absolute_uri(request.path)),
            ]
        )
    )

    return render(
        request,
        "tourism/destination_detail.html",
        {
            "destination": destination,
            "highlights": highlights,
            "related_processes": related_processes,
            "trek_permits": trek_permits,
            "related_destinations": services.get_related_destinations(destination),
            "is_saved": is_saved,
            "user_trips": user_trips,
            "current_month": timezone.localdate().month,
            "saved_destination_ids": services.get_saved_destination_ids(request.user),
            "destination_json_ld": destination_json_ld,
            "breadcrumb_json_ld": breadcrumb_json_ld,
            "tint": services.get_category_tint(destination.category.slug),
            "page_title": destination.meta_title or destination.title,
            "meta_description": destination.meta_description or destination.summary,
            "og_image": image_url,
            "noindex": noindex_for_untranslated(destination),
        },
    )


@login_required
@require_POST
def toggle_saved_view(request, slug):
    destination = get_object_or_404(Destination, slug=slug, status=Destination.Status.PUBLISHED)
    is_saved = services.toggle_saved_place(request.user, destination)
    return render(
        request,
        "components/tourism/save_button.html",
        {"destination": destination, "is_saved": is_saved},
    )


@login_required
def saved_places_view(request):
    saved = list(
        request.user.saved_places.select_related("destination", "destination__category").order_by("-created_at")
    )
    for item in saved:
        item.destination.tint = services.get_category_tint(item.destination.category.slug)
    return render(request, "tourism/saved_places.html", {"saved_places": saved})


def trip_list_view(request):
    trips = services.get_user_trips(request.user) if request.user.is_authenticated else []
    return render(
        request,
        "tourism/trip_list.html",
        {"trips": trips, "trip_form": TripForm(), "noindex": True, "nofollow": True},
    )


@login_required
@require_POST
def trip_create_view(request):
    form = TripForm(request.POST)
    if form.is_valid():
        trip = form.save(commit=False)
        trip.user = request.user
        trip.save()
        messages.success(request, _("Trip created."))
        return redirect("tourism:trip_detail", pk=trip.pk)
    messages.error(request, _("Could not create trip. Please check the form."))
    return redirect("tourism:trip_list")


@login_required
def trip_detail_view(request, pk):
    trip = get_object_or_404(Trip, pk=pk, user=request.user)
    stops = trip.stops.select_related("destination", "destination__category").order_by("order")
    trip_destination_ids = services.get_trip_destination_ids(trip)
    return render(
        request,
        "tourism/trip_detail.html",
        {
            "trip": trip,
            "stops": stops,
            "trip_destination_ids": trip_destination_ids,
            "available_destinations": services.published_destinations_for_display().exclude(
                id__in=trip_destination_ids
            ),
        },
    )


@login_required
@require_POST
def trip_delete_view(request, pk):
    trip = get_object_or_404(Trip, pk=pk, user=request.user)
    trip.delete()
    messages.success(request, _("Trip deleted."))
    return redirect("tourism:trip_list")


def _render_trip_itinerary_section(request, trip):
    stops = trip.stops.select_related("destination", "destination__category").order_by("order")
    trip_destination_ids = services.get_trip_destination_ids(trip)
    available_destinations = services.published_destinations_for_display().exclude(id__in=trip_destination_ids)
    return render(
        request,
        "components/tourism/trip_itinerary_section.html",
        {"trip": trip, "stops": stops, "available_destinations": available_destinations},
    )


@login_required
@require_POST
def trip_add_destination_view(request, pk, destination_slug):
    trip = get_object_or_404(Trip, pk=pk, user=request.user)
    destination = get_object_or_404(Destination, slug=destination_slug, status=Destination.Status.PUBLISHED)
    services.add_destination_to_trip(trip, destination)
    return _render_trip_itinerary_section(request, trip)


@login_required
@require_POST
def trip_remove_destination_view(request, trip_pk, pk):
    trip = get_object_or_404(Trip, pk=trip_pk, user=request.user)
    stop = get_object_or_404(TripDestination, pk=pk, trip=trip)
    services.remove_trip_destination(stop)
    return _render_trip_itinerary_section(request, trip)


def itinerary_list_view(request):
    itineraries = services.get_published_itineraries()
    duration = request.GET.get("duration", "").strip()
    if duration:
        itineraries = services.filter_itineraries_by_duration(itineraries, duration)
    return render(
        request,
        "tourism/itinerary_list.html",
        {
            "itineraries": itineraries,
            "page_title": _("Ready-made Nepal itineraries"),
            "meta_description": _(
                "Day-by-day Nepal itineraries you can copy straight into your own trip plan, "
                "with real routes, durations, and a checked source for every stop."
            ),
            "noindex": not services.get_published_itineraries().exists(),
        },
    )


def itinerary_detail_view(request, slug):
    itinerary = get_object_or_404(
        Itinerary.objects.prefetch_related("stops__destination"), slug=slug, status=Itinerary.Status.PUBLISHED
    )
    breadcrumb_json_ld = to_json_ld_script(
        build_breadcrumb_json_ld(
            [
                (_("Home"), request.build_absolute_uri(reverse("core:home"))),
                (_("Itineraries"), request.build_absolute_uri(reverse("tourism:itinerary_list"))),
                (itinerary.title, request.build_absolute_uri(request.path)),
            ]
        )
    )
    return render(
        request,
        "tourism/itinerary_detail.html",
        {
            "itinerary": itinerary,
            "stops": itinerary.stops.order_by("order"),
            "breadcrumb_json_ld": breadcrumb_json_ld,
            "page_title": itinerary.meta_title or itinerary.title,
            "meta_description": itinerary.meta_description or itinerary.summary,
            "noindex": noindex_for_untranslated(itinerary),
        },
    )


@login_required
@require_POST
def itinerary_use_view(request, slug):
    itinerary = get_object_or_404(Itinerary, slug=slug, status=Itinerary.Status.PUBLISHED)
    trip = services.copy_itinerary_to_trip(request.user, itinerary)
    messages.success(request, _("Added to your trips."))
    return redirect("tourism:trip_detail", pk=trip.pk)


def guide_list_view(request):
    guides = services.get_published_guides()
    return render(
        request,
        "tourism/guide_list.html",
        {
            "guides": guides,
            "page_title": _("Nepal travel guides"),
            "meta_description": _(
                "Practical, locally checked guides for planning a trip to Nepal, covering "
                "permits, costs, and what to expect on the ground."
            ),
            "noindex": not guides.exists(),
        },
    )


def guide_detail_view(request, slug):
    guide = get_object_or_404(Guide.objects.select_related("author"), slug=slug, status=Guide.Status.PUBLISHED)
    article_json_ld = to_json_ld_script(build_guide_article_json_ld(guide))
    breadcrumb_json_ld = to_json_ld_script(
        build_breadcrumb_json_ld(
            [
                (_("Home"), request.build_absolute_uri(reverse("core:home"))),
                (_("Guides"), request.build_absolute_uri(reverse("tourism:guide_list"))),
                (guide.title, request.build_absolute_uri(request.path)),
            ]
        )
    )
    return render(
        request,
        "tourism/guide_detail.html",
        {
            "guide": guide,
            "article_json_ld": article_json_ld,
            "breadcrumb_json_ld": breadcrumb_json_ld,
            "page_title": guide.meta_title or guide.title,
            "meta_description": guide.meta_description,
            "noindex": noindex_for_untranslated(guide, fields=("title", "body")),
        },
    )


def month_destinations_partial_view(request):
    raw_month = request.GET.get("month", "").strip()
    month = int(raw_month) if raw_month.isdigit() and 1 <= int(raw_month) <= 12 else None
    return render(
        request,
        "components/home/_month_destinations.html",
        {"month_result": services.get_destinations_for_month(month)},
    )


def trek_permits_partial_view(request):
    query = request.GET.get("q", "").strip()
    permits = services.get_published_trek_permits()
    if query:
        permits = permits.filter(route__icontains=query)
    return render(request, "components/home/_trek_permit_rows.html", {"trek_permits": permits})


def _build_permit_calculator_context(request):
    region_slug = request.GET.get("region", "").strip()
    nationality = request.GET.get("nat", "").strip()
    people_raw = request.GET.get("people", "").strip()
    days_raw = request.GET.get("days", "").strip()

    regions = services.get_calculator_regions()
    nationalities = services.get_calculator_nationalities()
    selected_region = regions.filter(slug=region_slug).first() if region_slug else None

    error = None
    result = None
    can_calculate = bool(region_slug and nationality and people_raw and days_raw)

    if can_calculate:
        try:
            people = int(people_raw)
            days = int(days_raw)
            if selected_region is None:
                raise ValueError(_("Choose a trek region."))
            if nationality not in nationalities:
                raise ValueError(_("Choose a nationality category."))
            if not (1 <= people <= 50):
                raise ValueError(_("Number of travellers must be between 1 and 50."))
            if not (1 <= days <= 60):
                raise ValueError(_("Number of days must be between 1 and 60."))
        except ValueError as exc:
            error = str(exc) or _("Enter a valid number of travellers and days.")
        else:
            fee_lines = services.get_permit_fee_lines(selected_region, nationality)
            result = permit_cost.calculate_permit_cost(fee_lines, people, days)

    return {
        "regions": regions,
        "nationalities": nationalities,
        "selected_region": selected_region,
        "selected_nationality": nationality,
        "people": people_raw or "2",
        "days": days_raw or "1",
        "result": result,
        "error": error,
    }


def permit_calculator_view(request):
    context = _build_permit_calculator_context(request)
    if request.htmx:
        # The form's hx-get targets this same URL, so the address bar (hx-push-url)
        # ends up on the real, shareable page URL rather than a partial-only endpoint.
        return render(request, "components/tools/_permit_calculator_results.html", context)

    context.update(
        {
            "webapp_json_ld": to_json_ld_script(
                build_permit_calculator_json_ld(request.build_absolute_uri(request.path))
            ),
            "page_title": _("Trek Permit & Cost Calculator | HamroNepal"),
            "meta_description": _(
                "Estimate Nepal trek permit costs for your group, with every fee checked "
                "against its source and date, no guesswork or hidden charges."
            ),
            "noindex": bool(request.GET),
        }
    )
    return render(request, "tools/permit_calculator.html", context)


def trek_permit_list_view(request):
    page_title = _("Nepal trek permits at a glance")
    meta_description = _(
        "Trek permit routes and fees for Nepal, each checked against its official "
        "source, so you know the real cost before you go."
    )
    latest_checked_on = (
        TrekPermitFee.objects.filter(status=TrekPermitFee.Status.PUBLISHED)
        .order_by("-checked_on")
        .values_list("checked_on", flat=True)
        .first()
    )
    return render(
        request,
        "tourism/trek_permit_list.html",
        {
            "trek_permits": services.get_published_trek_permits(),
            "page_title": page_title,
            "meta_description": meta_description,
            "webpage_json_ld": to_json_ld_script(
                build_webpage_json_ld(
                    name=page_title,
                    description=meta_description,
                    url=request.build_absolute_uri(request.path),
                    date_modified=latest_checked_on,
                )
            ),
        },
    )
