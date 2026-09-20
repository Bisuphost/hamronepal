from cryptography.fernet import Fernet
from django.test import SimpleTestCase, override_settings

from apps.core.checks import check_field_encryption_keys
from apps.core.crypto import DecryptionError, decrypt_text, encrypt_text


class EncryptionTests(SimpleTestCase):
    def test_round_trip_with_derived_key(self):
        token = encrypt_text("27-01-74-01234")
        self.assertNotIn("27-01", token)
        self.assertEqual(decrypt_text(token), "27-01-74-01234")

    def test_encryption_is_not_deterministic(self):
        self.assertNotEqual(encrypt_text("same"), encrypt_text("same"))

    def test_round_trip_with_configured_key(self):
        key = Fernet.generate_key().decode()
        with override_settings(FIELD_ENCRYPTION_KEYS=[key]):
            self.assertEqual(decrypt_text(encrypt_text("secret")), "secret")

    def test_data_encrypted_with_an_older_key_still_decrypts_after_rotation(self):
        old_key = Fernet.generate_key().decode()
        new_key = Fernet.generate_key().decode()
        with override_settings(FIELD_ENCRYPTION_KEYS=[old_key]):
            token = encrypt_text("kept safe")
        with override_settings(FIELD_ENCRYPTION_KEYS=[new_key, old_key]):
            self.assertEqual(decrypt_text(token), "kept safe")

    def test_wrong_key_raises_a_clear_error(self):
        with override_settings(FIELD_ENCRYPTION_KEYS=[Fernet.generate_key().decode()]):
            token = encrypt_text("secret")
        with override_settings(FIELD_ENCRYPTION_KEYS=[Fernet.generate_key().decode()]):
            with self.assertRaises(DecryptionError):
                decrypt_text(token)


class EncryptionKeyCheckTests(SimpleTestCase):
    @override_settings(DEBUG=False, FIELD_ENCRYPTION_KEYS=[])
    def test_warns_in_production_without_a_dedicated_key(self):
        warnings = check_field_encryption_keys(None)
        self.assertEqual([w.id for w in warnings], ["hamronepal.W001"])

    @override_settings(DEBUG=False, FIELD_ENCRYPTION_KEYS=["some-key"])
    def test_quiet_when_a_key_is_configured(self):
        self.assertEqual(check_field_encryption_keys(None), [])

    @override_settings(DEBUG=True, FIELD_ENCRYPTION_KEYS=[])
    def test_quiet_in_debug(self):
        self.assertEqual(check_field_encryption_keys(None), [])
