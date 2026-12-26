"""Authentication helpers: scrypt password hashing + HS256 JWT sessions.

Uses Python standard library (`hashlib.scrypt`, `hmac`, `base64`, `secrets`) so
authentication works cleanly everywhere without fragile C-extension deps.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from typing import Any

from fastapi import Depends, HTTPException, Request, status

logger = logging.getLogger(__name__)

SESSION_COOKIE_NAME = "anatyx_session"
TOKEN_TTL_SECONDS = int(os.getenv("JWT_TTL_SECONDS", str(60 * 60 * 24)))  # 24h

_ephemeral_dev_secret: str | None = None


def _get_jwt_secret() -> str:
    global _ephemeral_dev_secret
    secret = os.getenv("JWT_SECRET", "").strip()
    if secret:
        return secret
    if os.getenv("ENV", "development").lower() == "production":
        raise RuntimeError("JWT_SECRET environment variable must be set in production.")
    if _ephemeral_dev_secret is None:
        _ephemeral_dev_secret = secrets.token_urlsafe(32)
        logger.warning(
            "JWT_SECRET not set; using ephemeral per-process secret for local development."
        )
    return _ephemeral_dev_secret


def hash_password(password: str) -> str:
    """Hash a password with scrypt + random 16-byte salt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${base64.b64encode(salt).decode('ascii')}${base64.b64encode(derived).decode('ascii')}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification against a stored scrypt hash."""
    try:
        scheme, salt_b64, hash_b64 = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
    except (ValueError, TypeError):
        return False

    actual = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=len(expected),
    )
    return hmac.compare_digest(actual, expected)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_access_token(user: dict[str, Any], ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
    """Create a signed HS256 JWT token for an authenticated user."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "name": user.get("name", ""),
        "role": user.get("role", "patient"),
        "iat": now,
        "exp": now + ttl_seconds,
    }
    header_seg = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_seg = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_seg}.{payload_seg}".encode("ascii")
    sig = hmac.new(_get_jwt_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_seg}.{payload_seg}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate signature and expiry of an HS256 JWT token."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed token.")
    header_seg, payload_seg, sig_seg = parts
    signing_input = f"{header_seg}.{payload_seg}".encode("ascii")
    expected_sig = hmac.new(
        _get_jwt_secret().encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    try:
        actual_sig = _b64url_decode(sig_seg)
    except Exception as exc:
        raise ValueError("Invalid token encoding.") from exc
    if not hmac.compare_digest(actual_sig, expected_sig):
        raise ValueError("Invalid token signature.")

    try:
        payload = json.loads(_b64url_decode(payload_seg).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid token payload.") from exc

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or int(exp) <= int(time.time()):
        raise ValueError("Token expired.")
    return payload


def extract_token_from_request(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    return None


def get_current_user(request: Request) -> dict[str, Any]:
    """FastAPI dependency requiring a valid authenticated session."""
    token = extract_token_from_request(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired session: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return {
        "id": claims["sub"],
        "email": claims["email"],
        "name": claims.get("name", ""),
        "role": claims.get("role", "patient"),
    }


def get_optional_user(request: Request) -> dict[str, Any] | None:
    token = extract_token_from_request(request)
    if not token:
        return None
    try:
        claims = decode_access_token(token)
        return {
            "id": claims["sub"],
            "email": claims["email"],
            "name": claims.get("name", ""),
            "role": claims.get("role", "patient"),
        }
    except ValueError:
        return None
