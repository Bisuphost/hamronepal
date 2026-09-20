import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings


class DecryptionError(Exception):
    pass


def derive_key_from_secret(secret):
    digest = hashlib.sha256(f"hamronepal-field-encryption:{secret}".encode()).digest()
    return base64.urlsafe_b64encode(digest).decode()


def configured_keys():
    return tuple(key.strip() for key in settings.FIELD_ENCRYPTION_KEYS if key.strip())


@lru_cache(maxsize=8)
def _build_fernet(keys, secret):
    usable_keys = keys or (derive_key_from_secret(secret),)
    return MultiFernet([Fernet(key.encode()) for key in usable_keys])


def get_fernet():
    return _build_fernet(configured_keys(), settings.SECRET_KEY)


def encrypt_text(plain_text):
    return get_fernet().encrypt(plain_text.encode()).decode()


def decrypt_text(token):
    try:
        return get_fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise DecryptionError("Stored value could not be decrypted with the configured keys.") from exc
