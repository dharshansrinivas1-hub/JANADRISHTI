"""Outbound SMTP email dispatch for verified password recovery links.

Only transmits emails when explicit SMTP configuration is provided. Never logs or stores plaintext reset tokens.
"""
from __future__ import annotations

from email.message import EmailMessage
import smtplib
from app.config import settings


def send_password_reset_email(recipient_email: str, raw_token: str, expires_minutes: int = 15) -> bool:
    """Dispatch a single-use password reset email via configured SMTP. Returns True on SMTP accept."""
    if not settings.is_email_delivery_configured():
        return False

    reset_url = f"{settings.FRONTEND_BASE_URL}/login?reset_token={raw_token}"
    msg = EmailMessage()
    msg["Subject"] = "Janadrishti Password Reset Request"
    msg["From"] = settings.SMTP_FROM
    msg["To"] = recipient_email
    msg.set_content(
        "A password reset was requested for your Janadrishti account.\n\n"
        f"Use this single-use reset link within {expires_minutes} minutes:\n"
        f"{reset_url}\n\n"
        "If you did not request this reset, you can safely ignore this message."
    )

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
        if settings.SMTP_USE_TLS:
            server.starttls()
        if settings.SMTP_USER and settings.SMTP_PASSWORD:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)
    return True
