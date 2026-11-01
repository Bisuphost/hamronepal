from django import forms
from django.utils.translation import gettext_lazy as _

from apps.core.forms import TailwindFormMixin

from . import services


class LicenseCheckForm(TailwindFormMixin, forms.Form):
    number = forms.CharField(
        label=_("License number"),
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "placeholder": "01-01-12345678",
                "autocomplete": "off",
                "inputmode": "numeric",
                "maxlength": "14",
                "id": "license-number-input",
            }
        ),
    )

    def clean_number(self):
        normalized = services.format_license_number(self.cleaned_data["number"])
        if not services.validate_license_number(normalized):
            raise forms.ValidationError(_("Enter a license number in the format XX-XX-XXXXXXXX."))
        return normalized


class LicenseWatchForm(TailwindFormMixin, forms.Form):
    number = forms.CharField(widget=forms.HiddenInput(attrs={"id": "license-watch-number"}))

    def clean_number(self):
        normalized = services.format_license_number(self.cleaned_data["number"])
        if not services.validate_license_number(normalized):
            raise forms.ValidationError(_("Enter a license number in the format XX-XX-XXXXXXXX."))
        return normalized
