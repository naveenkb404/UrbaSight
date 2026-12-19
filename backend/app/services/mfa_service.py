"""RFC 6238 TOTP Multi-Factor Authentication, replay protection, and single-use recovery codes."""

from datetime import datetime, timedelta, timezone
import time
from typing import List, Optional, Tuple

from fastapi import HTTPException, Request, status
import pyotp
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.mfa_crypto import (
    MFAConfigurationError,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_qr_svg_data_uri,
)
from app.core.security import generate_recovery_codes, verify_recovery_code
from app.models.officer_auth import MFARecoveryCode, OfficerApplicationStatus, UserMFA
from app.models.user import User, UserRole
from app.services import audit_service, session_service

TOTP_INTERVAL_SECONDS = 30
TOTP_VALID_WINDOW = 1
MAX_CONSECUTIVE_MFA_FAILURES = 5
MFA_LOCKOUT_MINUTES = 15


def get_user_mfa(db: Session, user_id: int) -> Optional[UserMFA]:
    return db.scalar(select(UserMFA).where(UserMFA.user_id == user_id))


def _ensure_mfa_enrollment_eligible(user: User) -> None:
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )
    if user.role == UserRole.OFFICIAL.value:
        if (
            user.officer_status is not None
            and user.officer_status != OfficerApplicationStatus.APPROVED.value
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only approved government officers may enroll in MFA.",
            )
    elif user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MFA enrollment is currently restricted to approved officials and administrators.",
        )


def _verify_totp_with_replay_guard(
    secret: str,
    code: str,
    *,
    last_used_step: Optional[int],
) -> Optional[int]:
    """Verify a 6-digit RFC 6238 TOTP code across [-1, 0, +1] steps and reject replays."""
    cleaned = code.strip().replace(" ", "")
    if not (cleaned.isdigit() and len(cleaned) == 6):
        return None

    totp = pyotp.TOTP(secret, interval=TOTP_INTERVAL_SECONDS)
    now_ts = int(time.time())
    current_step = now_ts // TOTP_INTERVAL_SECONDS

    for offset in range(-TOTP_VALID_WINDOW, TOTP_VALID_WINDOW + 1):
        step = current_step + offset
        expected = totp.at(step * TOTP_INTERVAL_SECONDS)
        if pyotp.utils.strings_equal(expected, cleaned):
            if last_used_step is not None and step <= last_used_step:
                return -1  # Replay detected
            return step
    return None


def _check_lockout(mfa: UserMFA) -> None:
    now = datetime.now(timezone.utc)
    if mfa.locked_until is not None and mfa.locked_until > now:
        remaining = int((mfa.locked_until - now).total_seconds())
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"MFA verification temporarily locked due to repeated failures. Retry in {max(1, remaining)}s.",
        )


def _record_failure(db: Session, mfa: UserMFA, user: User, event_type: str, reason: str, request: Optional[Request]) -> None:
    mfa.failed_attempts = int(mfa.failed_attempts or 0) + 1
    if mfa.failed_attempts >= MAX_CONSECUTIVE_MFA_FAILURES:
        mfa.locked_until = datetime.now(timezone.utc) + timedelta(minutes=MFA_LOCKOUT_MINUTES)
    audit_service.record_security_event(
        db,
        event_type=event_type,
        outcome="FAILURE",
        actor_user_id=user.id,
        target_user_id=user.id,
        reason=reason,
        metadata={"failed_attempts": mfa.failed_attempts},
        request=request,
    )
    db.commit()


def start_enrollment(
    db: Session,
    *,
    user: User,
    request: Optional[Request] = None,
) -> dict:
    """Generate and persist an encrypted TOTP secret for enrollment (idempotent under concurrency)."""
    _ensure_mfa_enrollment_eligible(user)
    # Row-level lock on user serializes concurrent enrollment calls (e.g., StrictMode / double click)
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())

    existing = get_user_mfa(db, user.id)
    if existing is not None and existing.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MFA is already enrolled and active for this account.",
        )

    now = datetime.now(timezone.utc)
    plain_secret: Optional[str] = None
    if existing is not None and existing.updated_at is not None:
        age_sec = (now - existing.updated_at).total_seconds()
        if age_sec < 60:
            try:
                plain_secret = decrypt_totp_secret(existing.encrypted_secret)
            except MFAConfigurationError:
                plain_secret = None

    if plain_secret is None:
        plain_secret = pyotp.random_base32()
        try:
            encrypted = encrypt_totp_secret(plain_secret)
        except MFAConfigurationError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            )

        if existing is None:
            existing = UserMFA(
                user_id=user.id,
                encrypted_secret=encrypted,
                is_enabled=False,
                failed_attempts=0,
            )
            db.add(existing)
        else:
            existing.encrypted_secret = encrypted
            existing.is_enabled = False
            existing.enrolled_at = None
            existing.last_used_totp_step = None
            existing.failed_attempts = 0
            existing.locked_until = None

        audit_service.record_security_event(
            db,
            event_type="MFA_ENROLLMENT_STARTED",
            outcome="SUCCESS",
            actor_user_id=user.id,
            target_user_id=user.id,
            request=request,
        )
        db.commit()
    else:
        db.commit()

    totp = pyotp.TOTP(plain_secret, interval=TOTP_INTERVAL_SECONDS)
    otpauth_uri = totp.provisioning_uri(name=user.email, issuer_name="UrbaSight")
    qr_svg_uri = generate_qr_svg_data_uri(otpauth_uri)

    return {
        "issuer": "UrbaSight",
        "account_name": user.email,
        "manual_setup_key": plain_secret,
        "otpauth_uri": otpauth_uri,
        "qr_code_data_uri": qr_svg_uri,
        "message": "Scan the QR code with your authenticator app and submit a 6-digit verification code to complete enrollment.",
    }


def _replace_recovery_codes(db: Session, user_id: int) -> List[str]:
    db.execute(delete(MFARecoveryCode).where(MFARecoveryCode.user_id == user_id))
    pairs = generate_recovery_codes(count=8)
    plain_codes: List[str] = []
    for display_code, code_hash in pairs:
        plain_codes.append(display_code)
        db.add(MFARecoveryCode(user_id=user_id, code_hash=code_hash))
    return plain_codes


def confirm_enrollment(
    db: Session,
    *,
    user: User,
    totp_code: str,
    request: Optional[Request] = None,
) -> Tuple[str, List[str]]:
    """Verify initial TOTP code, activate MFA, generate one-time recovery codes, and issue full session."""
    _ensure_mfa_enrollment_eligible(user)
    mfa = get_user_mfa(db, user.id)
    if mfa is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA enrollment has not been started for this account.",
        )
    if mfa.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MFA is already enabled for this account.",
        )
    _check_lockout(mfa)

    try:
        plain_secret = decrypt_totp_secret(mfa.encrypted_secret)
    except MFAConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    matched_step = _verify_totp_with_replay_guard(
        plain_secret, totp_code, last_used_step=mfa.last_used_totp_step
    )
    if matched_step is None or matched_step == -1:
        _record_failure(
            db, mfa, user, "MFA_ENROLLMENT_CONFIRM_FAILED", "Invalid TOTP code during enrollment.", request
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid verification code. Please enter the current 6-digit code from your authenticator app.",
        )

    now = datetime.now(timezone.utc)
    mfa.is_enabled = True
    mfa.enrolled_at = now
    mfa.last_used_totp_step = matched_step
    mfa.failed_attempts = 0
    mfa.locked_until = None

    recovery_codes = _replace_recovery_codes(db, user.id)
    _, access_token = session_service.create_session_and_token(
        db, user=user, mfa_verified=True, request=request
    )
    audit_service.record_security_event(
        db,
        event_type="MFA_ENROLLMENT_COMPLETED",
        outcome="SUCCESS",
        actor_user_id=user.id,
        target_user_id=user.id,
        metadata={"recovery_codes_generated": len(recovery_codes)},
        request=request,
    )
    db.commit()
    return access_token, recovery_codes


def verify_totp_challenge(
    db: Session,
    *,
    user: User,
    totp_code: str,
    request: Optional[Request] = None,
) -> str:
    """Verify a 6-digit TOTP code for an enrolled user with replay protection and issue full session."""
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated.")
    mfa = get_user_mfa(db, user.id)
    if mfa is None or not mfa.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is not enabled for this account.",
        )
    _check_lockout(mfa)

    try:
        plain_secret = decrypt_totp_secret(mfa.encrypted_secret)
    except MFAConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    matched_step = _verify_totp_with_replay_guard(
        plain_secret, totp_code, last_used_step=mfa.last_used_totp_step
    )
    if matched_step == -1:
        _record_failure(
            db, mfa, user, "MFA_VERIFICATION_FAILED", "TOTP code replay rejected.", request
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This verification code has already been used. Wait for the next 30-second code.",
        )
    if matched_step is None:
        _record_failure(
            db, mfa, user, "MFA_VERIFICATION_FAILED", "Invalid TOTP verification code.", request
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication code.",
        )

    mfa.last_used_totp_step = matched_step
    mfa.failed_attempts = 0
    mfa.locked_until = None
    user.last_login = datetime.now(timezone.utc)

    _, access_token = session_service.create_session_and_token(
        db, user=user, mfa_verified=True, request=request
    )
    audit_service.record_security_event(
        db,
        event_type="MFA_VERIFICATION_SUCCESS",
        outcome="SUCCESS",
        actor_user_id=user.id,
        target_user_id=user.id,
        request=request,
    )
    db.commit()
    return access_token


def verify_recovery_code_challenge(
    db: Session,
    *,
    user: User,
    recovery_code: str,
    request: Optional[Request] = None,
) -> Tuple[str, int]:
    """Consume a single-use hashed recovery code and issue a full MFA-verified session."""
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated.")
    mfa = get_user_mfa(db, user.id)
    if mfa is None or not mfa.is_enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="MFA is not enabled.")
    _check_lockout(mfa)

    unused_codes = list(
        db.scalars(
            select(MFARecoveryCode).where(
                MFARecoveryCode.user_id == user.id,
                MFARecoveryCode.used_at.is_(None),
            )
        ).all()
    )
    matched_row: Optional[MFARecoveryCode] = None
    for row in unused_codes:
        if verify_recovery_code(recovery_code, row.code_hash):
            matched_row = row
            break

    if matched_row is None:
        _record_failure(
            db, mfa, user, "MFA_RECOVERY_FAILED", "Invalid or already-used recovery code.", request
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or already-used recovery code.",
        )

    now = datetime.now(timezone.utc)
    matched_row.used_at = now
    mfa.failed_attempts = 0
    mfa.locked_until = None
    user.last_login = now

    remaining = max(0, len(unused_codes) - 1)
    _, access_token = session_service.create_session_and_token(
        db, user=user, mfa_verified=True, request=request
    )
    audit_service.record_security_event(
        db,
        event_type="MFA_RECOVERY_CODE_USED",
        outcome="SUCCESS",
        actor_user_id=user.id,
        target_user_id=user.id,
        metadata={"remaining_recovery_codes": remaining},
        request=request,
    )
    db.commit()
    return access_token, remaining


def regenerate_recovery_codes(
    db: Session,
    *,
    user: User,
    totp_code: str,
    request: Optional[Request] = None,
) -> List[str]:
    """Regenerate recovery codes only after verifying a live TOTP code."""
    mfa = get_user_mfa(db, user.id)
    if mfa is None or not mfa.is_enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="MFA is not enabled.")
    _check_lockout(mfa)

    try:
        plain_secret = decrypt_totp_secret(mfa.encrypted_secret)
    except MFAConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    matched_step = _verify_totp_with_replay_guard(
        plain_secret, totp_code, last_used_step=mfa.last_used_totp_step
    )
    if matched_step is None or matched_step == -1:
        _record_failure(
            db, mfa, user, "MFA_RECOVERY_REGEN_FAILED", "Invalid TOTP during recovery regeneration.", request
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or replayed TOTP verification code.",
        )

    mfa.last_used_totp_step = matched_step
    mfa.failed_attempts = 0
    mfa.locked_until = None
    new_codes = _replace_recovery_codes(db, user.id)
    audit_service.record_security_event(
        db,
        event_type="MFA_RECOVERY_CODES_REGENERATED",
        outcome="SUCCESS",
        actor_user_id=user.id,
        target_user_id=user.id,
        metadata={"recovery_codes_generated": len(new_codes)},
        request=request,
    )
    db.commit()
    return new_codes


def admin_reset_user_mfa(
    db: Session,
    *,
    target_user: User,
    acting_admin: User,
    reason: str,
    request: Optional[Request] = None,
) -> dict:
    """Authorized administrator MFA reset: clears MFA secret & codes and revokes active sessions."""
    db.execute(delete(MFARecoveryCode).where(MFARecoveryCode.user_id == target_user.id))
    db.execute(delete(UserMFA).where(UserMFA.user_id == target_user.id))
    revoked_count = session_service.revoke_all_user_sessions(
        db, user=target_user, reason="admin_mfa_reset"
    )
    audit_service.record_security_event(
        db,
        event_type="MFA_RESET",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        target_user_id=target_user.id,
        reason=reason,
        metadata={"revoked_sessions": revoked_count},
        request=request,
    )
    db.commit()
    return {
        "user_id": target_user.id,
        "mfa_reset": True,
        "revoked_sessions": revoked_count,
        "message": "MFA has been reset and existing sessions were revoked. The user must re-enroll in MFA on next login.",
    }


def verify_step_up_challenge(
    db: Session,
    *,
    user: User,
    session_jti: Optional[str],
    totp_code: str,
    request: Optional[Request] = None,
) -> datetime:
    """Verify a fresh TOTP code for an authenticated user and stamp step_up_verified_at on UserSession."""
    if not session_jti:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An active server-tracked session is required for step-up authentication.",
        )

    session = session_service.get_session_by_jti(db, session_jti)
    if session is None or session.user_id != user.id or session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Active session could not be verified.",
        )

    mfa = get_user_mfa(db, user.id)
    if mfa is None or not mfa.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="TOTP MFA must be enrolled before performing step-up authentication.",
        )
    _check_lockout(mfa)

    try:
        plain_secret = decrypt_totp_secret(mfa.encrypted_secret)
    except MFAConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    matched_step = _verify_totp_with_replay_guard(
        plain_secret, totp_code, last_used_step=mfa.last_used_totp_step
    )
    if matched_step == -1:
        _record_failure(
            db, mfa, user, "ADMIN_STEP_UP_FAILED", "Replayed TOTP code during step-up.", request
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This verification code has already been used. Wait for the next 30-second code.",
        )
    if matched_step is None:
        _record_failure(
            db, mfa, user, "ADMIN_STEP_UP_FAILED", "Invalid TOTP code during step-up.", request
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authenticator verification code.",
        )

    now = datetime.now(timezone.utc)
    mfa.last_used_totp_step = matched_step
    mfa.failed_attempts = 0
    mfa.locked_until = None
    session.step_up_verified_at = now
    session.mfa_verified = True

    audit_service.record_security_event(
        db,
        event_type="ADMIN_STEP_UP_VERIFIED",
        outcome="SUCCESS",
        actor_user_id=user.id,
        target_user_id=user.id,
        request=request,
    )
    db.commit()
    return now
