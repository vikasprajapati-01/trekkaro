import resend
from app.core.config import settings

resend.api_key = settings.resend_api_key

def send_otp_email(to_email: str, otp: str):
    resend.Emails.send({
        "from": "Trek Platform <onboarding@resend.dev>",
        "to": to_email,
        "subject": "Verify your email",
        "html": f"<p>Your verification code is <strong>{otp}</strong>. It expires in 10 minutes.</p>",
    })

def send_reset_email(to_email: str, reset_link: str):
    resend.Emails.send({
        "from": "Trek Platform <onboarding@resend.dev>",
        "to": to_email,
        "subject": "Reset your password",
        "html": f"<p>Click to reset your password: <a href='{reset_link}'>{reset_link}</a>. This link expires in 1 hour.</p>",
    })