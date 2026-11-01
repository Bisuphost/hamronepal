from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class LicenseWatch(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="license_watches")
    license_number = models.CharField(max_length=14)
    notified_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "license_number"],
                condition=models.Q(is_active=True),
                name="unique_active_license_watch",
            )
        ]
        indexes = [
            models.Index(fields=["license_number", "is_active"]),
        ]

    def __str__(self):
        return f"{self.user} watching {self.license_number}"
