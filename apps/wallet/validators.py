import os

from django.core.exceptions import ValidationError
from django.template.defaultfilters import filesizeformat
from django.utils.translation import gettext_lazy as _
from PIL import Image, UnidentifiedImageError

MAX_WALLET_FILE_SIZE = 10 * 1024 * 1024

IMAGE_FORMATS_BY_EXTENSION = {
    ".png": {"PNG"},
    ".jpg": {"JPEG"},
    ".jpeg": {"JPEG"},
    ".webp": {"WEBP"},
}

CONTENT_TYPES_BY_EXTENSION = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
}

ALLOWED_EXTENSIONS = tuple(CONTENT_TYPES_BY_EXTENSION)


def validate_wallet_file(file):
    if getattr(file, "_committed", False):
        return

    extension = os.path.splitext(file.name)[1].lower()
    if extension not in CONTENT_TYPES_BY_EXTENSION:
        raise ValidationError(_("Upload a PNG, JPG, WebP, or PDF file."))

    if file.size > MAX_WALLET_FILE_SIZE:
        raise ValidationError(
            _("This file is too large (%(size)s). The maximum allowed size is %(max_size)s.")
            % {"size": filesizeformat(file.size), "max_size": filesizeformat(MAX_WALLET_FILE_SIZE)}
        )

    file.seek(0)
    if extension == ".pdf":
        if file.read(5) != b"%PDF-":
            raise ValidationError(_("This file is not a valid PDF."))
        file.seek(0)
        return

    try:
        image = Image.open(file)
        detected_format = image.format
        image.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise ValidationError(_("This file is not a valid image.")) from None
    finally:
        file.seek(0)

    if detected_format not in IMAGE_FORMATS_BY_EXTENSION[extension]:
        raise ValidationError(_("This file's contents don't match its extension."))
