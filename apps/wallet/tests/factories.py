import factory

from apps.accounts.tests.factories import UserFactory
from apps.wallet.models import WalletItem


class WalletItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = WalletItem

    user = factory.SubFactory(UserFactory)
    category = WalletItem.Category.OTHER
    title = factory.Sequence(lambda n: f"Wallet item {n}")
