from django.apps import AppConfig
from django.core import checks


class CoreConfig(AppConfig):
    name = 'apps.core'

    def ready(self):
        from .checks import check_field_encryption_keys

        checks.register(check_field_encryption_keys, checks.Tags.security, deploy=True)
