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
