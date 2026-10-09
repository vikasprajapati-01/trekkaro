import asyncio
import smtplib
from email.message import EmailMessage
from app.core.config import settings


def _send(to_email: str, subject: str, html: str):
    msg = EmailMessage()
    msg["From"] = f"Trek Platform <{settings.smtp_user}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content("Please view this email in an HTML-capable client.")
    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(settings.smtp_user, settings.smtp_app_password)
        server.send_message(msg)


async def send_otp_email(to_email: str, otp: str):
    html = f"<p>Your verification code is <strong>{otp}</strong>. It expires in 10 minutes.</p>"
    await asyncio.to_thread(_send, to_email, "Verify your email", html)


async def send_reset_email(to_email: str, reset_link: str):
    html = f"<p>Click to reset your password: <a href='{reset_link}'>{reset_link}</a>. This link expires in 1 hour.</p>"
    await asyncio.to_thread(_send, to_email, "Reset your password", html)

# -------------------------------- Resend Platform Email Service --------------------------------

# import resend
# from app.core.config import settings

# resend.api_key = settings.resend_api_key

# def send_otp_email(to_email: str, otp: str):
#     resend.Emails.send({
#         "from": "Trek Platform <onboarding@resend.dev>",
#         "to": to_email,
#         "subject": "Verify your email",
#         "html": f"<p>Your verification code is <strong>{otp}</strong>. It expires in 10 minutes.</p>",
#     })

# def send_reset_email(to_email: str, reset_link: str):
#     resend.Emails.send({
#         "from": "Trek Platform <onboarding@resend.dev>",
#         "to": to_email,
#         "subject": "Reset your password",
#         "html": f"<p>Click to reset your password: <a href='{reset_link}'>{reset_link}</a>. This link expires in 1 hour.</p>",
#     })