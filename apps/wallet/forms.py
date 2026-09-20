from django import forms
from django.utils.translation import gettext_lazy as _

from apps.core.forms import TailwindFormMixin

from . import services
from .models import WalletItem
from .validators import ALLOWED_EXTENSIONS


class WalletItemForm(TailwindFormMixin, forms.ModelForm):
    reference_number = forms.CharField(
        required=False,
        max_length=120,
        label=_("Reference number"),
        help_text=_("Kept encrypted. Shown masked until you tap Show."),
        widget=forms.TextInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
    )
    qr_payload = forms.CharField(
        required=False,
        max_length=1500,
        label=_("QR code content"),
        help_text=_("Paste the text or link your QR code contains and we'll draw it for you."),
        widget=forms.Textarea(attrs={"rows": 3, "autocomplete": "off", "spellcheck": "false"}),
    )
    notes = forms.CharField(
        required=False,
        max_length=2000,
        label=_("Notes"),
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    remove_file = forms.BooleanField(required=False)

    class Meta:
        model = WalletItem
        fields = (
            "category",
            "title",
            "issuer",
            "holder_name",
            "reference_number",
            "qr_payload",
            "notes",
            "file",
            "issued_date",
            "expiry_date",
            "is_pinned",
        )
        widgets = {
            "category": forms.RadioSelect,
            "file": forms.FileInput(attrs={"accept": ",".join(ALLOWED_EXTENSIONS)}),
            "issued_date": forms.DateInput(attrs={"type": "date"}),
            "expiry_date": forms.DateInput(attrs={"type": "date"}),
        }
        labels = {
            "issuer": _("Issued by"),
            "holder_name": _("Name on item"),
            "is_pinned": _("Show in Quick Access"),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.previous_file_name = self.instance.file.name if self.instance.pk and self.instance.file else ""
        self.fields["file"].widget.attrs["class"] = "sr-only"
        self.fields["file"].widget.attrs["data-wallet-file-input"] = ""
        self.fields["remove_file"].widget.attrs["class"] = "sr-only"

    def clean(self):
        cleaned = super().clean()
        category = cleaned.get("category")
        reference = cleaned.get("reference_number")
        qr_payload = cleaned.get("qr_payload")
        keeps_file = bool(cleaned.get("file")) and not cleaned.get("remove_file")

        if not self.instance.pk and services.user_has_reached_item_limit(self.user):
            raise forms.ValidationError(
                _("Your wallet is full. Delete an item before adding another."), code="wallet_full"
            )

        if category == WalletItem.Category.QR_CODE and not (qr_payload or keeps_file):
            self.add_error("qr_payload", _("Add the QR code's content, or upload a picture of it."))
        if category == WalletItem.Category.REFERENCE_NUMBER and not reference:
            self.add_error("reference_number", _("Enter the reference number you want to keep."))
        if qr_payload and not services.qr_is_encodable(qr_payload):
            self.add_error("qr_payload", _("This is too long to fit in a QR code. Try something shorter."))

        issued, expiry = cleaned.get("issued_date"), cleaned.get("expiry_date")
        if issued and expiry and expiry < issued:
            self.add_error("expiry_date", _("The expiry date can't be before the issue date."))
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.user = self.user
        new_file_uploaded = bool(self.files.get(self.add_prefix("file")))

        if self.cleaned_data.get("remove_file") and not new_file_uploaded:
            instance.file = None

        if commit:
            instance.save()
            if self.previous_file_name and self.previous_file_name != instance.file.name:
                instance.file.storage.delete(self.previous_file_name)
        return instance
