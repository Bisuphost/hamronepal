from django.apps import AppConfig
from django.db.models.signals import post_delete


class WalletConfig(AppConfig):
    name = 'apps.wallet'

    def ready(self):
        from .signals import delete_wallet_file

        post_delete.connect(
            delete_wallet_file, sender=self.get_model("WalletItem"), dispatch_uid="wallet_delete_file"
        )
