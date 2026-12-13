import os

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import PublishableSourcedModel, TimeStampedModel
from apps.core.validators import validate_image_file_size


def category_image_upload_path(instance, filename):
    extension = os.path.splitext(filename)[1].lower()
    return f"categories/{instance.slug}{extension}"


def destination_image_upload_path(instance, filename):
    extension = os.path.splitext(filename)[1].lower()
    return f"destinations/{instance.slug}{extension}"


class DestinationCategory(TimeStampedModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    icon = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(
        upload_to=category_image_upload_path, blank=True, validators=[validate_image_file_size]
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "destination categories"

    def __str__(self):
        return self.name


class Season(models.TextChoices):
    AUTUMN = "autumn", _("Autumn (Sep-Nov)")
    WINTER = "winter", _("Winter (Dec-Feb)")
    SPRING = "spring", _("Spring (Mar-May)")
    MONSOON = "monsoon", _("Monsoon (Jun-Aug)")


SEASON_MONTHS = {
    Season.AUTUMN: (9, 10, 11),
    Season.WINTER: (12, 1, 2),
    Season.SPRING: (3, 4, 5),
    Season.MONSOON: (6, 7, 8),
}


class InterestTag(TimeStampedModel):
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Destination(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PUBLISHED = "published", _("Published")

    title = models.CharField(max_length=220)
    slug = models.SlugField(max_length=240, unique=True)
    category = models.ForeignKey(DestinationCategory, on_delete=models.PROTECT, related_name="destinations")
    province = models.ForeignKey(
        "locations.Province", on_delete=models.PROTECT, related_name="destinations", null=True, blank=True
    )
    interest_tags = models.ManyToManyField(InterestTag, blank=True, related_name="destinations")
    region = models.CharField(max_length=120)
    summary = models.TextField(blank=True)
    description = models.TextField(blank=True)
    highlights_intro = models.CharField(max_length=255, blank=True)
    best_season = models.CharField(max_length=20, choices=Season.choices, blank=True)
    best_months = ArrayField(
        models.PositiveSmallIntegerField(),
        blank=True,
        default=list,
        help_text="Months (1-12) this destination is best visited, independent of the broader season.",
    )
    budget_note = models.CharField(max_length=255, blank=True)
    image = models.ImageField(
        upload_to=destination_image_upload_path, blank=True, validators=[validate_image_file_size]
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    source_url = models.URLField(blank=True)
    source_note = models.CharField(max_length=255, blank=True)
    last_verified_at = models.DateField(null=True, blank=True)
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.CharField(max_length=255, blank=True)
    related_processes = models.ManyToManyField(
        "processes.Process", blank=True, related_name="tourism_destinations"
    )

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if self.status == self.Status.PUBLISHED and (not self.source_url or not self.last_verified_at):
            raise ValidationError(
                _("A published destination needs a source URL and the date it was last verified.")
            )


class DestinationHighlight(TimeStampedModel):
    class Kind(models.TextChoices):
        ACTIVITY = "activity", _("Thing to do")
        FOOD = "food", _("Food & experience")
        STAY = "stay", _("Where to stay")
        TRANSPORT = "transport", _("Getting around")

    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="highlights")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.ACTIVITY)
    title = models.CharField(max_length=220)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["destination", "kind", "order"]

    def __str__(self):
        return self.title


class SavedPlace(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_places")
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="saved_by")

    class Meta:
        unique_together = ("user", "destination")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} saved {self.destination}"


class RecentlyViewedDestination(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recently_viewed_destinations")
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="recently_viewed_by")

    class Meta:
        unique_together = ("user", "destination")
        ordering = ["-updated_at"]
        verbose_name_plural = "recently viewed destinations"

    def __str__(self):
        return f"{self.user} viewed {self.destination}"


class Trip(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="trips")
    title = models.CharField(max_length=220)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class TripDestination(TimeStampedModel):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="stops")
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="trip_stops")
    order = models.PositiveIntegerField(default=0)
    day_number = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["trip", "order"]

    def __str__(self):
        return f"{self.destination} in {self.trip}"


class Itinerary(PublishableSourcedModel, TimeStampedModel):
    class Pace(models.TextChoices):
        RELAXED = "relaxed", _("Relaxed")
        MODERATE = "moderate", _("Moderate")
        FAST = "fast", _("Fast-paced")

    title = models.CharField(max_length=220)
    slug = models.SlugField(max_length=240, unique=True)
    days = models.PositiveIntegerField()
    pace = models.CharField(max_length=20, choices=Pace.choices, default=Pace.MODERATE)
    summary = models.TextField(blank=True)
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["title"]
        verbose_name_plural = "itineraries"

    def __str__(self):
        return self.title


class ItineraryStop(TimeStampedModel):
    itinerary = models.ForeignKey(Itinerary, on_delete=models.CASCADE, related_name="stops")
    destination = models.ForeignKey(Destination, on_delete=models.PROTECT, related_name="itinerary_stops")
    day_start = models.PositiveIntegerField()
    day_end = models.PositiveIntegerField()
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["itinerary", "order"]

    def __str__(self):
        return f"{self.destination} (day {self.day_start}-{self.day_end}) in {self.itinerary}"


class TrekPermit(PublishableSourcedModel, TimeStampedModel):
    route = models.CharField(max_length=220)
    slug = models.SlugField(max_length=240, unique=True)
    permit_names = models.CharField(max_length=255, blank=True)
    fee_note = models.CharField(max_length=255, blank=True)
    guide_rule = models.TextField(blank=True)

    class Meta:
        ordering = ["route"]

    def __str__(self):
        return self.route


class VisaFee(PublishableSourcedModel, TimeStampedModel):
    duration_days = models.PositiveIntegerField()
    fee_usd = models.DecimalField(max_digits=8, decimal_places=2)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["duration_days"]

    def __str__(self):
        return f"{self.duration_days}-day visa (${self.fee_usd})"


class EmergencyNumber(PublishableSourcedModel, TimeStampedModel):
    name = models.CharField(max_length=120)
    number = models.CharField(max_length=20)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return f"{self.name}: {self.number}"


class Festival(PublishableSourcedModel, TimeStampedModel):
    name = models.CharField(max_length=220)
    start_date = models.DateField()
    place = models.CharField(max_length=220, blank=True)

    class Meta:
        ordering = ["start_date"]

    def __str__(self):
        return self.name


class Guide(PublishableSourcedModel, TimeStampedModel):
    title = models.CharField(max_length=220)
    slug = models.SlugField(max_length=240, unique=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tourism_guides")
    body = models.TextField(blank=True)
    related_guides = models.ManyToManyField("self", blank=True)
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title
