import os
from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image

RESPONSIVE_WIDTHS = (480, 960, 1600)
RESPONSIVE_FORMATS = (
    ("avif", "AVIF", "image/avif"),
    ("webp", "WEBP", "image/webp"),
)


def _variant_name(name, width, ext):
    base, _ext = os.path.splitext(name)
    return f"{base}-{width}w.{ext}"


def ensure_responsive_variants(image_field_file):
    """Generate missing WebP/AVIF variants at RESPONSIVE_WIDTHS for an uploaded image.

    Widths wider than the original are skipped. The original file is never
    modified, moved or deleted. Safe to call repeatedly - already-generated
    variants are left alone, and a corrupt/unreadable image falls back to None
    rather than raising, so a bad upload can't break a page render.
    """
    if not image_field_file:
        return None

    try:
        storage = image_field_file.storage
        name = image_field_file.name

        with image_field_file.open("rb") as fh:
            header_image = Image.open(fh)
            original_width, original_height = header_image.size

        applicable_widths = [width for width in RESPONSIVE_WIDTHS if width <= original_width]
        missing = [
            (width, ext, pillow_format, mime)
            for width in applicable_widths
            for ext, pillow_format, mime in RESPONSIVE_FORMATS
            if not storage.exists(_variant_name(name, width, ext))
        ]

        if missing:
            with image_field_file.open("rb") as fh:
                image = Image.open(fh)
                image.load()
                if image.mode != "RGB":
                    image = image.convert("RGB")

                resized_by_width = {}
                for width, ext, pillow_format, mime in missing:
                    if width not in resized_by_width:
                        height = round(original_height * (width / original_width))
                        resized_by_width[width] = image.resize((width, height), Image.LANCZOS)

                    buffer = BytesIO()
                    try:
                        resized_by_width[width].save(buffer, format=pillow_format, quality=80)
                    except OSError:
                        continue
                    buffer.seek(0)
                    storage.save(_variant_name(name, width, ext), ContentFile(buffer.read()))

        variants = [
            (width, ext, mime, _variant_name(name, width, ext))
            for width in applicable_widths
            for ext, pillow_format, mime in RESPONSIVE_FORMATS
            if storage.exists(_variant_name(name, width, ext))
        ]
    except Exception:
        return None

    return {
        "original_width": original_width,
        "original_height": original_height,
        "variants": variants,
    }


def get_responsive_image_data(image_field_file):
    if not image_field_file:
        return None

    info = ensure_responsive_variants(image_field_file)
    if not info:
        return None

    storage = image_field_file.storage
    by_mime = {}
    for width, _ext, mime, variant_name in info["variants"]:
        by_mime.setdefault(mime, []).append(f"{storage.url(variant_name)} {width}w")

    sources = [{"type": mime, "srcset": ", ".join(entries)} for mime, entries in by_mime.items() if entries]
    sources.sort(key=lambda source: source["type"] != "image/avif")

    return {
        "src": image_field_file.url,
        "width": info["original_width"],
        "height": info["original_height"],
        "sources": sources,
    }
