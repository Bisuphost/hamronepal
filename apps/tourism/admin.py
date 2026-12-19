from django.contrib import admin
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import (
    Destination,
    DestinationCategory,
    DestinationHighlight,
    EmergencyNumber,
    FeatureBand,
    Festival,
    Guide,
    InterestTag,
    Itinerary,
    ItineraryStop,
    RecentlyViewedDestination,
    SavedPlace,
    SeasonNote,
    TrekPermit,
    TrekPermitFee,
    Trip,
    TripDestination,
    VisaFee,
)


def publish_selected(modeladmin, request, queryset):
    published = 0
    for instance in queryset:
        instance.status = instance.Status.PUBLISHED
        try:
            instance.full_clean()
        except ValidationError as error:
            modeladmin.message_user(request, f"{instance}: {'; '.join(error.messages)}", level="ERROR")
            continue
        instance.save()
        published += 1
    modeladmin.message_user(request, f"{published} record(s) published.")


publish_selected.short_description = "Publish selected (needs a source and checked date)"


class DestinationHighlightInline(admin.TabularInline):
    model = DestinationHighlight
    extra = 1
    ordering = ("kind", "order")


@admin.register(DestinationCategory)
class DestinationCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "order")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(InterestTag)
class InterestTagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "province", "region", "status", "best_season", "last_verified_at")
    list_filter = ("category", "province", "status", "best_season")
    search_fields = ("title", "region", "summary")
    prepopulated_fields = {"slug": ("title",)}
    filter_horizontal = ("related_processes", "interest_tags")
    inlines = [DestinationHighlightInline]
    actions = ["mark_verified_today", publish_selected]

    @admin.action(description="Mark verified today")
    def mark_verified_today(self, request, queryset):
        updated = queryset.update(last_verified_at=timezone.localdate())
        self.message_user(request, f"{updated} destination(s) marked verified today.")


@admin.register(SavedPlace)
class SavedPlaceAdmin(admin.ModelAdmin):
    list_display = ("user", "destination", "created_at")
    list_filter = ("destination",)
    search_fields = ("user__email", "destination__title")


@admin.register(RecentlyViewedDestination)
class RecentlyViewedDestinationAdmin(admin.ModelAdmin):
    list_display = ("user", "destination", "updated_at")
    list_filter = ("destination",)
    search_fields = ("user__email", "destination__title")


class TripDestinationInline(admin.TabularInline):
    model = TripDestination
    extra = 0
    ordering = ("order",)


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "start_date", "end_date", "created_at")
    search_fields = ("title", "user__email")
    inlines = [TripDestinationInline]


class ItineraryStopInline(admin.TabularInline):
    model = ItineraryStop
    extra = 1
    ordering = ("order",)


@admin.register(Itinerary)
class ItineraryAdmin(admin.ModelAdmin):
    list_display = ("title", "days", "pace", "status", "checked_on")
    list_filter = ("status", "pace")
    search_fields = ("title", "summary")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [ItineraryStopInline]
    actions = [publish_selected]


class TrekPermitFeeInline(admin.TabularInline):
    model = TrekPermitFee
    extra = 0
    fields = ("name", "applies_to", "amount", "currency", "unit", "order", "status", "source_url", "checked_on")


@admin.register(TrekPermit)
class TrekPermitAdmin(admin.ModelAdmin):
    list_display = ("route", "permit_names", "fee_note", "status", "checked_on")
    list_filter = ("status",)
    search_fields = ("route", "permit_names")
    prepopulated_fields = {"slug": ("route",)}
    filter_horizontal = ("related_destinations",)
    inlines = [TrekPermitFeeInline]
    actions = [publish_selected]


@admin.register(TrekPermitFee)
class TrekPermitFeeAdmin(admin.ModelAdmin):
    list_display = ("name", "trek_permit", "applies_to", "amount", "currency", "unit", "status", "checked_on")
    list_filter = ("status", "unit", "currency")
    search_fields = ("name", "applies_to", "trek_permit__route")
    actions = [publish_selected]


@admin.register(VisaFee)
class VisaFeeAdmin(admin.ModelAdmin):
    list_display = ("duration_days", "fee_usd", "status", "checked_on")
    list_filter = ("status",)
    actions = [publish_selected]


@admin.register(EmergencyNumber)
class EmergencyNumberAdmin(admin.ModelAdmin):
    list_display = ("name", "number", "order", "status", "checked_on")
    list_filter = ("status",)
    search_fields = ("name", "number")
    actions = [publish_selected]


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = ("name", "start_date", "place", "status", "checked_on")
    list_filter = ("status",)
    search_fields = ("name", "place")
    actions = [publish_selected]


@admin.register(Guide)
class GuideAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "status", "checked_on", "updated_at")
    list_filter = ("status",)
    search_fields = ("title", "body")
    prepopulated_fields = {"slug": ("title",)}
    filter_horizontal = ("related_guides",)
    actions = [publish_selected]


@admin.register(SeasonNote)
class SeasonNoteAdmin(admin.ModelAdmin):
    list_display = ("season", "note")


@admin.register(FeatureBand)
class FeatureBandAdmin(admin.ModelAdmin):
    list_display = ("headline", "is_active", "order", "updated_at")
    list_editable = ("is_active", "order")
