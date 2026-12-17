"""Google refresh tokens are stored encrypted (SRS: GoogleCalendarConnection holds encrypted tokens)."""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _fernet():
    key = getattr(settings, "GOOGLE_TOKEN_ENCRYPTION_KEY", "")
    if not key:                               # development only: derive a key from SECRET_KEY
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest()).decode()
    return Fernet(key)


def encrypt(plain):
    return _fernet().encrypt(plain.encode()).decode()


def decrypt(token):
    """Returns None when the value cannot be decrypted (wrong key): the caller treats it as disconnected."""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return None
