import os
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.fields import EncryptedTextField
from apps.core.models import TimeStampedModel
from apps.core.storage import private_media_storage

from .validators import validate_wallet_file

EXPIRING_SOON_DAYS = 30


def wallet_file_upload_path(instance, filename):
    extension = os.path.splitext(filename)[1].lower()
    return f"wallet/{instance.user_id}/{uuid.uuid4().hex}{extension}"


class WalletItem(TimeStampedModel):
    class Category(models.TextChoices):
        ID_DOCUMENT = "id_document", _("ID & documents")
        MEMBERSHIP = "membership", _("Membership")
        LICENSE = "license", _("License")
        TICKET = "ticket", _("Ticket")
        CERTIFICATE = "certificate", _("Certificate")
        INSURANCE = "insurance", _("Insurance")
        QR_CODE = "qr_code", _("QR code")
        REFERENCE_NUMBER = "reference_number", _("Reference number")
        RECEIPT = "receipt", _("Receipt")
        GENERATED_DOCUMENT = "generated_document", _("Generated document")
        OTHER = "other", _("Other")

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet_items")
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    title = models.CharField(max_length=200)
    issuer = models.CharField(max_length=200, blank=True)
    holder_name = models.CharField(max_length=200, blank=True)
    reference_number = EncryptedTextField(blank=True)
    qr_payload = EncryptedTextField(blank=True)
    notes = EncryptedTextField(blank=True)
    file = models.FileField(
        upload_to=wallet_file_upload_path,
        storage=private_media_storage,
        blank=True,
        validators=[validate_wallet_file],
    )
    issued_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    is_pinned = models.BooleanField(default=False)
    process = models.ForeignKey(
        "processes.Process", null=True, blank=True, on_delete=models.SET_NULL, related_name="wallet_items"
    )

    class Meta:
        ordering = ["-is_pinned", "title"]

    def __str__(self):
        return self.title

    @property
    def file_extension(self):
        return os.path.splitext(self.file.name)[1].lower() if self.file else ""

    @property
    def has_image_file(self):
        return self.file_extension in (".png", ".jpg", ".jpeg", ".webp")

    @property
    def has_pdf_file(self):
        return self.file_extension == ".pdf"

    @property
    def days_until_expiry(self):
        if not self.expiry_date:
            return None
        return (self.expiry_date - timezone.localdate()).days

    @property
    def is_expired(self):
        days = self.days_until_expiry
        return days is not None and days < 0

    @property
    def is_expiring_soon(self):
        days = self.days_until_expiry
        return days is not None and 0 <= days <= EXPIRING_SOON_DAYS
