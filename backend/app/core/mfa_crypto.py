"""Encrypted storage helpers for RFC 6238 TOTP secrets and local SVG QR rendering."""

import base64
import io

from cryptography.fernet import Fernet, InvalidToken
import qrcode
from qrcode.image.svg import SvgPathImage

from app.core.config import settings


class MFAConfigurationError(RuntimeError):
    """Raised when MFA_ENCRYPTION_KEY is missing or malformed."""


def _get_fernet() -> Fernet:
    raw_key = (settings.MFA_ENCRYPTION_KEY or "").strip()
    if not raw_key:
        raise MFAConfigurationError(
            "MFA_ENCRYPTION_KEY is not configured. TOTP secrets cannot be persisted safely."
        )
    try:
        return Fernet(raw_key.encode("ascii"))
    except Exception as exc:
        raise MFAConfigurationError("MFA_ENCRYPTION_KEY is not a valid Fernet key.") from exc


def encrypt_totp_secret(plain_secret: str) -> str:
    """Encrypt a base32 TOTP secret using authenticated Fernet encryption."""
    fernet = _get_fernet()
    return fernet.encrypt(plain_secret.encode("utf-8")).decode("ascii")


def decrypt_totp_secret(encrypted_secret: str) -> str:
    """Decrypt a stored Fernet-encrypted TOTP secret."""
    fernet = _get_fernet()
    try:
        return fernet.decrypt(encrypted_secret.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise MFAConfigurationError("Unable to decrypt stored TOTP secret.") from exc


def generate_qr_svg_data_uri(provisioning_uri: str) -> str:
    """Render an inline SVG data URI locally so the TOTP URI is never sent to third parties."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(provisioning_uri)
    qr.make(fit=True)
    img = qr.make_image(image_factory=SvgPathImage)
    buffer = io.BytesIO()
    img.save(buffer)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"
