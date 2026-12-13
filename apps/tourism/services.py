from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

from .models import (
    Destination,
    DestinationCategory,
    EmergencyNumber,
    Festival,
    Guide,
    InterestTag,
    Itinerary,
    RecentlyViewedDestination,
    SavedPlace,
    Season,
    SEASON_MONTHS,
    TrekPermit,
    Trip,
    TripDestination,
    VisaFee,
)

CATEGORY_TINTS = {
    "heritage-culture": "bg-gradient-to-br from-accent-500 to-accent-700",
    "nature-wildlife": "bg-gradient-to-br from-success/90 to-brand-900",
    "adventure-trekking": "bg-gradient-to-br from-brand-500 to-brand-800",
    "lakes-valleys": "bg-gradient-to-br from-brand-400 to-success",
    "spiritual-pilgrimage": "bg-gradient-to-br from-accent-400 to-brand-700",
}
DEFAULT_TINT = "bg-gradient-to-br from-brand-600 to-brand-800"


def get_category_tint(category_slug):
    return CATEGORY_TINTS.get(category_slug, DEFAULT_TINT)


def annotate_tints(destinations):
    destinations = list(destinations)
    for destination in destinations:
        destination.tint = get_category_tint(destination.category.slug)
    return destinations


def published_destinations_for_display():
    return (
        Destination.objects.filter(status=Destination.Status.PUBLISHED)
        .select_related("category")
        .annotate(highlight_count=Count("highlights", distinct=True))
    )


def get_categories_with_counts():
    categories = []
    for category in DestinationCategory.objects.all():
        count = Destination.objects.filter(status=Destination.Status.PUBLISHED, category=category).count()
        if not count:
            continue
        categories.append(
            {
                "category": category,
                "count": count,
                "url": f"{reverse('tourism:destination_list')}?category={category.slug}",
                "tint": get_category_tint(category.slug),
            }
        )
    return categories


def get_featured_destinations(limit=5):
    return annotate_tints(published_destinations_for_display().order_by("-last_verified_at", "title")[:limit])


def current_season():
    month = timezone.localdate().month
    for season, months in SEASON_MONTHS.items():
        if month in months:
            return season
    return None


def get_destinations_in_season():
    season = current_season()
    if not season:
        return []
    return annotate_tints(published_destinations_for_display().filter(best_season=season).order_by("title"))


def search_destinations(query="", category_slug="", season="", interest_slug="", province_code=""):
    results = published_destinations_for_display()
    if category_slug:
        results = results.filter(category__slug=category_slug)
    if season:
        results = results.filter(best_season=season)
    if interest_slug:
        results = results.filter(interest_tags__slug=interest_slug)
    if province_code:
        results = results.filter(province__code=province_code)
    if query:
        results = results.filter(title__icontains=query) | results.filter(region__icontains=query)
    return results.order_by("title")


def get_saved_destination_ids(user):
    if not user.is_authenticated:
        return set()
    return set(SavedPlace.objects.filter(user=user).values_list("destination_id", flat=True))


def toggle_saved_place(user, destination):
    saved = SavedPlace.objects.filter(user=user, destination=destination).first()
    if saved:
        saved.delete()
        return False
    SavedPlace.objects.create(user=user, destination=destination)
    return True


def record_destination_view(user, destination):
    viewed, created = RecentlyViewedDestination.objects.get_or_create(user=user, destination=destination)
    if not created:
        viewed.save(update_fields=["updated_at"])
    return viewed


def get_user_trips(user):
    return Trip.objects.filter(user=user).prefetch_related("stops__destination")


def create_trip(user, title, start_date=None, end_date=None, notes=""):
    return Trip.objects.create(user=user, title=title, start_date=start_date, end_date=end_date, notes=notes)


def get_trip_destination_ids(trip):
    return set(trip.stops.values_list("destination_id", flat=True))


def add_destination_to_trip(trip, destination, day_number=None):
    if trip.stops.filter(destination=destination).exists():
        return None
    next_order = trip.stops.count()
    return TripDestination.objects.create(
        trip=trip, destination=destination, order=next_order, day_number=day_number
    )


def remove_trip_destination(trip_destination):
    trip_destination.delete()


SEASON_ORDER = (Season.SPRING, Season.MONSOON, Season.AUTUMN, Season.WINTER)


def get_destinations_for_this_month(limit=6):
    month = timezone.localdate().month
    by_month = published_destinations_for_display().filter(best_months__contains=[month])
    if by_month.exists():
        return annotate_tints(by_month.order_by("title")[:limit])
    # Fall back to the broader season when nobody has set exact best_months yet.
    return annotate_tints(published_destinations_for_display().filter(best_season=current_season()).order_by("title")[:limit])


def get_provinces_with_published_destinations():
    return (
        Destination.objects.filter(status=Destination.Status.PUBLISHED)
        .exclude(province__isnull=True)
        .values("province__code", "province__name")
        .annotate(count=Count("id", distinct=True))
        .order_by("province__name")
    )


def get_interest_tags_with_published_places(min_count=3):
    tags = InterestTag.objects.annotate(
        published_count=Count("destinations", filter=Q(destinations__status=Destination.Status.PUBLISHED), distinct=True)
    ).filter(published_count__gte=min_count)
    return [
        {
            "tag": tag,
            "count": tag.published_count,
            "url": f"{reverse('tourism:destination_list')}?interest={tag.slug}",
        }
        for tag in tags
    ]


def get_season_cards():
    cards = []
    for season in SEASON_ORDER:
        cards.append(
            {
                "season": season,
                "label": Season(season).label,
                "url": f"{reverse('tourism:destination_list')}?season={season}",
                "is_current": season == current_season(),
            }
        )
    return cards


def get_published_itineraries():
    return (
        Itinerary.objects.filter(status=Itinerary.Status.PUBLISHED)
        .prefetch_related("stops__destination")
        .order_by("days")
    )


def get_published_trek_permits():
    return TrekPermit.objects.filter(status=TrekPermit.Status.PUBLISHED).order_by("route")


def get_published_visa_fees():
    return VisaFee.objects.filter(status=VisaFee.Status.PUBLISHED).order_by("duration_days")


def get_upcoming_festivals(limit=3):
    today = timezone.localdate()
    return Festival.objects.filter(status=Festival.Status.PUBLISHED, start_date__gte=today).order_by("start_date")[
        :limit
    ]


def get_published_emergency_numbers():
    return EmergencyNumber.objects.filter(status=EmergencyNumber.Status.PUBLISHED).order_by("order", "name")


def get_published_guides():
    return Guide.objects.filter(status=Guide.Status.PUBLISHED).select_related("author").order_by("-updated_at")


def copy_itinerary_to_trip(user, itinerary):
    trip = Trip.objects.create(user=user, title=itinerary.title)
    for stop in itinerary.stops.order_by("order"):
        TripDestination.objects.create(
            trip=trip, destination=stop.destination, order=stop.order, day_number=stop.day_start
        )
    return trip
