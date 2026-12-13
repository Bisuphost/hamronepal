from modeltranslation.translator import TranslationOptions, register

from .models import (
    Destination,
    DestinationCategory,
    DestinationHighlight,
    EmergencyNumber,
    Festival,
    Guide,
    InterestTag,
    Itinerary,
    TrekPermit,
)


@register(DestinationCategory)
class DestinationCategoryTranslationOptions(TranslationOptions):
    fields = ("name", "description")


@register(Destination)
class DestinationTranslationOptions(TranslationOptions):
    fields = (
        "title",
        "summary",
        "description",
        "highlights_intro",
        "budget_note",
        "meta_title",
        "meta_description",
    )


@register(DestinationHighlight)
class DestinationHighlightTranslationOptions(TranslationOptions):
    fields = ("title", "description")


@register(InterestTag)
class InterestTagTranslationOptions(TranslationOptions):
    fields = ("name",)


@register(Itinerary)
class ItineraryTranslationOptions(TranslationOptions):
    fields = ("title", "summary", "meta_title", "meta_description")


@register(TrekPermit)
class TrekPermitTranslationOptions(TranslationOptions):
    fields = ("route", "permit_names", "fee_note", "guide_rule")


@register(EmergencyNumber)
class EmergencyNumberTranslationOptions(TranslationOptions):
    fields = ("name",)


@register(Festival)
class FestivalTranslationOptions(TranslationOptions):
    fields = ("name", "place")


@register(Guide)
class GuideTranslationOptions(TranslationOptions):
    fields = ("title", "body", "meta_title", "meta_description")
