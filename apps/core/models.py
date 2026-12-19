from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PublishableSourcedModel(models.Model):
    """A factual record that can't go live without a source and a checked date.

    Fees, rules, dates and other facts age and get challenged, so a published
    record always needs a way to verify where it came from and when.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PUBLISHED = "published", _("Published")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    source_url = models.URLField(blank=True)
    checked_on = models.DateField(null=True, blank=True)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.status == self.Status.PUBLISHED and (not self.source_url or not self.checked_on):
            raise ValidationError(
                _("A published record needs a source URL and the date it was checked.")
            )


class ExchangeRate(models.Model):
    """One currency's official Nepal Rastra Bank buy/sell rate for one date.

    Fetched automatically (see apps.core.nrb_client); never edited by hand.
    History is kept cheaply, but only the latest rate_date is ever served.
    """

    iso3 = models.CharField(max_length=3, db_index=True)
    name = models.CharField(max_length=100)
    unit = models.PositiveIntegerField(default=1)
    buy = models.DecimalField(max_digits=12, decimal_places=4)
    sell = models.DecimalField(max_digits=12, decimal_places=4)
    rate_date = models.DateField(db_index=True)
    fetched_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["iso3", "rate_date"], name="unique_exchange_rate_per_day"),
        ]
        ordering = ["-rate_date", "iso3"]

    def __str__(self):
        return f"{self.iso3} {self.rate_date}"


class MetalRate(models.Model):
    """One metal/grade/unit's official FENEGOSIDA price for one date.

    Fetched automatically (see apps.core.fenegosida_client); never edited by
    hand. History is kept cheaply, but only the latest rate_date is served.
    """

    class Metal(models.TextChoices):
        GOLD = "gold", _("Gold")
        SILVER = "silver", _("Silver")

    class Unit(models.TextChoices):
        G10 = "g10", _("Per 10 grams")
        TOLA = "tola", _("Per tola")

    metal = models.CharField(max_length=10, choices=Metal.choices)
    grade = models.CharField(max_length=50)
    unit = models.CharField(max_length=10, choices=Unit.choices)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    prev_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    rate_date = models.DateField(db_index=True)
    fetched_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["metal", "grade", "unit", "rate_date"], name="unique_metal_rate_per_day"),
        ]
        ordering = ["-rate_date", "metal", "unit"]

    def __str__(self):
        return f"{self.metal} {self.grade} {self.unit} {self.rate_date}"
