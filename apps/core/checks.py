from django.conf import settings
from django.core.checks import Warning


def check_field_encryption_keys(app_configs, **kwargs):
    if settings.DEBUG or any(key.strip() for key in settings.FIELD_ENCRYPTION_KEYS):
        return []
    return [
        Warning(
            "FIELD_ENCRYPTION_KEYS is not set, so encrypted fields (such as wallet reference numbers) "
            "are protected with a key derived from SECRET_KEY.",
            hint=(
                "Set FIELD_ENCRYPTION_KEYS to one or more Fernet keys. Rotating SECRET_KEY without a "
                "dedicated key makes previously encrypted data unreadable."
            ),
            id="hamronepal.W001",
        )
    ]
