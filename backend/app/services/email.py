import asyncio
import resend
from app.core.config import settings

# Finish within the frontend authentication request deadline.
resend.default_http_client = resend.RequestsClient(timeout=8)


def _send(to_email: str, subject: str, html: str):
    resend.api_key = settings.resend_api_key
    resend.Emails.send({
        "from": settings.email_from,
        "to": [to_email],
        "subject": subject,
        "html": html,
    })


async def send_otp_email(to_email: str, otp: str):
    html = f"<p>Your verification code is <strong>{otp}</strong>. It expires in 10 minutes.</p>"
    await asyncio.to_thread(_send, to_email, "Verify your email", html)


async def send_reset_email(to_email: str, reset_link: str):
    html = f"<p>Click to reset your password: <a href='{reset_link}'>{reset_link}</a>. This link expires in 1 hour.</p>"
    await asyncio.to_thread(_send, to_email, "Reset your password", html)
