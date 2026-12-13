import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from whitenoise.storage import CompressedManifestStaticFilesStorage


class PrivateMediaStorage(FileSystemStorage):
    @property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)


def private_media_storage():
    return PrivateMediaStorage()


class ForgivingManifestStaticFilesStorage(CompressedManifestStaticFilesStorage):
    """Hashed filenames + a one-year immutable cache header (via WhiteNoise's
    manifest storage), without collectstatic hard-failing if a template ever
    references a static file that doesn't exist on disk."""

    manifest_strict = False
