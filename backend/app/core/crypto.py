"""Optional Fernet field-level encryption for sensitive stored payloads.

- Set `DATA_ENCRYPTION_KEY` (a URL-safe base64 32-byte Fernet key) to encrypt
  sensitive case fields (`masked_sample_preview`, `letter_json`, `bill_items`)
  at rest in SQLite / PostgreSQL.
- In `ENV=production`, startup raises if `DATA_ENCRYPTION_KEY` is missing.
- When unset in local dev/test, payloads are stored in plaintext with a warning
  so zero-config tests remain fast and runnable.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

ENC_PREFIX = "enc::v1::"


def _get_fernet():
    key = os.getenv("DATA_ENCRYPTION_KEY", "").strip()
    if not key:
        if os.getenv("ENV", "development").lower() == "production":
            raise RuntimeError("DATA_ENCRYPTION_KEY must be set in production.")
        return None
    from cryptography.fernet import Fernet  # type: ignore

    return Fernet(key.encode("utf-8"))


def encryption_enabled() -> bool:
    return bool(os.getenv("DATA_ENCRYPTION_KEY", "").strip())


def encrypt_str(value: str | None) -> str | None:
    if value is None or value.startswith(ENC_PREFIX):
        return value
    fernet = _get_fernet()
    if fernet is None:
        return value
    token = fernet.encrypt(value.encode("utf-8")).decode("ascii")
    return f"{ENC_PREFIX}{token}"


def decrypt_str(value: str | None) -> str | None:
    if value is None or not value.startswith(ENC_PREFIX):
        return value
    fernet = _get_fernet()
    if fernet is None:
        raise RuntimeError(
            "Encountered encrypted database payload, but DATA_ENCRYPTION_KEY is not configured."
        )
    raw_token = value[len(ENC_PREFIX) :].encode("ascii")
    return fernet.decrypt(raw_token).decode("utf-8")
