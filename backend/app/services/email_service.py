"""Configurable email delivery abstraction for security notifications and admin invitations.

Never logs raw invitation tokens or sensitive URLs.
Honest delivery reporting: only returns SENT when an actual SMTP server accepts the message.
"""

from email.message import EmailMessage
import smtplib
from typing import Optional, Tuple

from app.core.config import settings


def send_admin_invitation_email(
    *,
    recipient_email: str,
    recipient_full_name: str,
    acceptance_url: str,
    expires_hours: int,
    inviter_name: str,
) -> Tuple[str, str, Optional[str]]:
    """Attempt SMTP delivery; return (delivery_status, delivery_note, dev_only_url)."""
    smtp_host = (settings.SMTP_HOST or "").strip()
    smtp_from = (settings.SMTP_FROM_EMAIL or "").strip()

    if smtp_host and smtp_from:
        msg = EmailMessage()
        msg["Subject"] = "UrbaSight Administrator Invitation"
        msg["From"] = smtp_from
        msg["To"] = recipient_email
        msg.set_content(
            f"Hello {recipient_full_name},\n\n"
            f"{inviter_name} has invited you to join UrbaSight as an Administrator.\n\n"
            f"Accept your single-use invitation within {expires_hours} hours using the link below:\n"
            f"{acceptance_url}\n\n"
            "You will be required to set a strong password and enroll in TOTP multi-factor "
            "authentication before accessing the Administrator Workspace.\n"
        )
        try:
            with smtplib.SMTP(smtp_host, settings.SMTP_PORT, timeout=10) as client:
                if settings.SMTP_USE_TLS:
                    client.starttls()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    client.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                client.send_message(msg)
            return (
                "SENT",
                "Invitation email accepted by configured SMTP server.",
                None,
            )
        except Exception:
            return (
                "DELIVERY_FAILED",
                "SMTP delivery failed. Verify SMTP settings or revoke and reissue the invitation.",
                None,
            )

    if settings.is_production:
        return (
            "DELIVERY_UNAVAILABLE",
            "SMTP is not configured in production. Configure SMTP_HOST and SMTP_FROM_EMAIL to deliver invitations.",
            None,
        )

    return (
        "DEV_MANUAL_LINK",
        "SMTP is not configured in this development environment. Copy the one-time development link below now; it will not be displayed again.",
        acceptance_url,
    )
