"""Append-only security audit logging service (never logs secrets or raw tokens)."""

from typing import Any, Dict, Optional

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.officer_auth import SecurityAuditLog

_BLOCKED_KEY_SUBSTRINGS = (
    "password",
    "secret",
    "token",
    "jwt",
    "recovery_code",
    "totp_code",
    "cookie",
    "authorization",
    "document_bytes",
)


def _sanitize_metadata(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not raw:
        return {}
    cleaned: Dict[str, Any] = {}
    for key, value in raw.items():
        lowered = str(key).lower()
        if any(blocked in lowered for blocked in _BLOCKED_KEY_SUBSTRINGS):
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            cleaned[str(key)[:64]] = value
        elif isinstance(value, list):
            cleaned[str(key)[:64]] = [str(v)[:120] for v in value[:20]]
        else:
            cleaned[str(key)[:64]] = str(value)[:200]
    return cleaned


def extract_request_context(request: Optional[Request]) -> tuple[Optional[str], Optional[str], Optional[str]]:
    if request is None:
        return None, None, None
    ip_address = request.client.host if request.client else None
    user_agent = (request.headers.get("user-agent") or "")[:250] or None
    request_id = (
        getattr(request.state, "request_id", None)
        or request.headers.get("x-request-id")
        or None
    )
    return ip_address, user_agent, request_id


def record_security_event(
    db: Session,
    *,
    event_type: str,
    outcome: str = "SUCCESS",
    actor_user_id: Optional[int] = None,
    target_user_id: Optional[int] = None,
    target_application_id: Optional[int] = None,
    reason: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    request: Optional[Request] = None,
    commit: bool = False,
) -> Optional[SecurityAuditLog]:
    """Insert an append-only row into security_audit_logs."""
    if not isinstance(db, Session):
        return None
    ip_address, _, request_id = extract_request_context(request)
    entry = SecurityAuditLog(
        event_type=event_type[:80],
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        target_application_id=target_application_id,
        outcome=outcome if outcome in ("SUCCESS", "FAILURE", "DENIED") else "FAILURE",
        reason=(reason[:500] if reason else None),
        metadata_json=_sanitize_metadata(metadata),
        request_id=(request_id[:64] if request_id else None),
        ip_address=(ip_address[:64] if ip_address else None),
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    else:
        db.flush()
    return entry
