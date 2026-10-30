from cryptography.fernet import Fernet, InvalidToken
from app.core.config import settings

class CredentialEncryptionError(RuntimeError):
    pass

def _fernet():
    key = settings.integration_encryption_key
    if not key:
        raise CredentialEncryptionError("INTEGRATION_ENCRYPTION_KEY is not configured. Generate a Fernet key and add it to backend/.env.")
    try:
        return Fernet(key.encode("utf-8"))
    except Exception as exc:
        raise CredentialEncryptionError("INTEGRATION_ENCRYPTION_KEY is invalid. Generate a valid Fernet key.") from exc

def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")

def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise CredentialEncryptionError("Stored provider credential cannot be decrypted. Check the encryption key.") from exc
