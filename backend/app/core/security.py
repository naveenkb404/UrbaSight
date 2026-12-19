from datetime import datetime, timedelta, timezone
import secrets
from typing import Any, Dict, List, Literal, Optional, Tuple

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import settings

_password_hasher = PasswordHasher()
_RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2 hash."""
    try:
        return _password_hasher.verify(hashed_password, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _normalize_recovery_code(raw_code: str) -> str:
    return raw_code.strip().upper().replace("-", "").replace(" ", "")


def generate_recovery_codes(count: int = 8) -> List[Tuple[str, str]]:
    """Generate cryptographically secure single-use recovery codes as (display_code, argon2_hash)."""
    pairs: List[Tuple[str, str]] = []
    for _ in range(count):
        raw = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(10))
        display = f"{raw[:5]}-{raw[5:]}"
        code_hash = _password_hasher.hash(raw)
        pairs.append((display, code_hash))
    return pairs


def verify_recovery_code(plain_code: str, code_hash: str) -> bool:
    normalized = _normalize_recovery_code(plain_code)
    if len(normalized) < 8:
        return False
    return verify_password(normalized, code_hash)


def _get_jwt_secret() -> str:
    if not settings.JWT_SECRET_KEY or not settings.JWT_SECRET_KEY.strip():
        raise RuntimeError(
            "JWT_SECRET_KEY is not configured. Set JWT_SECRET_KEY in backend/.env or environment."
        )
    return settings.JWT_SECRET_KEY


def create_access_token(
    subject: str | int,
    role: str,
    expires_delta: Optional[timedelta] = None,
    *,
    jti: Optional[str] = None,
    mfa_verified: bool = False,
) -> str:
    """Create a signed JWT access token with expiration, role, optional session jti, and MFA claim."""
    secret_key = _get_jwt_secret()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    payload: Dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "type": "access",
        "mfa": bool(mfa_verified),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if jti:
        payload["jti"] = jti
    return jwt.encode(payload, secret_key, algorithm=settings.JWT_ALGORITHM)


def create_mfa_token(
    subject: str | int,
    role: str,
    *,
    purpose: Literal["mfa_setup", "mfa_challenge"],
    expires_minutes: Optional[int] = None,
) -> str:
    """Create a short-lived restricted token valid ONLY for MFA enrollment or verification."""
    secret_key = _get_jwt_secret()
    now = datetime.now(timezone.utc)
    ttl = (
        expires_minutes
        if expires_minutes is not None
        else (
            settings.MFA_SETUP_EXPIRE_MINUTES
            if purpose == "mfa_setup"
            else settings.MFA_CHALLENGE_EXPIRE_MINUTES
        )
    )
    expire = now + timedelta(minutes=ttl)
    payload: Dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "type": purpose,
        "jti": secrets.token_hex(16),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, secret_key, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Validate and decode a full-access JWT token (rejects mfa_setup / mfa_challenge tokens)."""
    secret_key = _get_jwt_secret()
    payload = jwt.decode(
        token,
        secret_key,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["sub", "exp", "iat", "role", "type"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type.")
    return payload


def decode_mfa_token(
    token: str,
    *,
    allowed_types: Tuple[str, ...] = ("mfa_setup", "mfa_challenge"),
) -> Dict[str, Any]:
    """Validate and decode a short-lived MFA setup or challenge token."""
    secret_key = _get_jwt_secret()
    payload = jwt.decode(
        token,
        secret_key,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["sub", "exp", "iat", "role", "type"]},
    )
    if payload.get("type") not in allowed_types:
        raise jwt.InvalidTokenError("Invalid MFA token type.")
    return payload
