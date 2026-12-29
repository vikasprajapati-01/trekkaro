import asyncio
import datetime
import logging
import secrets
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select, update
from jwt import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.limiter import (
    LoginRateLimit, RegisterRateLimit, VerifyRateLimit, ResendRateLimit, RecoveryRateLimit,
)

from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import RegisterIn, VerifyOtpIn, LoginIn, TokenOut, ForgotPasswordIn, ResetPasswordIn
from app.core.security import (
    hash_password, verify_password, generate_otp, hash_token,
    decode_token, create_reset_token, verify_reset_token
)
from app.services.email import send_otp_email, send_reset_email
from app.services.token import issue_tokens
from app.schemas.auth import RefreshIn, ResendOtpIn
from app.core.security import otp_digest
from sqlalchemy.exc import IntegrityError
from app.models.refresh_token import RefreshToken
from itsdangerous import BadSignature, SignatureExpired

logger = logging.getLogger(__name__)

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
OTP_LIFETIME = datetime.timedelta(minutes=10)
OTP_COOLDOWN = datetime.timedelta(seconds=60)
MAX_OTP_ATTEMPTS = 5


async def deliver_code(user: User, db: AsyncSession):
    otp = generate_otp()
    user.otp_code = otp_digest(user.email, otp)
    user.otp_sent_at = datetime.datetime.utcnow()
    user.otp_expires_at = user.otp_sent_at + OTP_LIFETIME
    user.otp_attempts = 0
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(400, "Email already registered")
    try:
        await send_otp_email(user.email, otp)
    except Exception:
        await db.rollback()
        logger.warning("Verification email delivery failed")
        raise HTTPException(503, "Could not send the verification email. Please try again later.")
    await db.commit()


@router.post("/register", status_code=201, dependencies=[Depends(RegisterRateLimit)])
async def register(data: RegisterIn, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Email already registered")

    user = User(
        email=data.email,
        password_hash=await asyncio.to_thread(hash_password, data.password),
        name=data.name,
        email_verified=False,
    )
    db.add(user)
    await deliver_code(user, db)
    return {"message": "Registered. Check your email for the verification code."}


@router.post("/resend-otp", dependencies=[Depends(ResendRateLimit)])
async def resend_otp(data: ResendOtpIn, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == data.email).with_for_update())
    if user and not user.email_verified:
        now = datetime.datetime.utcnow()
        if not user.otp_sent_at or now >= user.otp_sent_at + OTP_COOLDOWN:
            await deliver_code(user, db)
    return {"message": "If eligible, a new code will arrive shortly. Allow a minute between requests."}


@router.post("/verify-otp", dependencies=[Depends(VerifyRateLimit)])
async def verify_otp(data: VerifyOtpIn, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == data.email).with_for_update())
    if not user or user.email_verified or not user.otp_code:
        raise HTTPException(400, "Invalid code")
    if not user.otp_expires_at or user.otp_expires_at <= datetime.datetime.utcnow():
        raise HTTPException(400, "Code expired. Request a new one.")
    if user.otp_attempts >= MAX_OTP_ATTEMPTS:
        raise HTTPException(400, "Too many attempts. Request a new code.")
    if not secrets.compare_digest(user.otp_code, otp_digest(user.email, data.otp)):
        user.otp_attempts += 1
        await db.commit()
        raise HTTPException(400, "Invalid code")

    user.email_verified = True
    user.otp_code = None
    user.otp_expires_at = None
    user.otp_sent_at = None
    user.otp_attempts = 0
    await db.commit()
    return {"message": "Email verified"}


@router.post("/login", response_model=TokenOut, dependencies=[Depends(LoginRateLimit)])
async def login(data: LoginIn, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if not user or not user.password_hash or not await asyncio.to_thread(verify_password, data.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    if not user.email_verified:
        raise HTTPException(403, "Email not verified")

    return await issue_tokens(user, db)


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)) -> User:
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise ValueError
        user_id = uuid.UUID(payload["sub"])
    except (InvalidTokenError, ValueError, KeyError, TypeError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.session_version != payload.get("version", 0):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    return user

async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return current_user

@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return {"id": str(current_user.id), "email": current_user.email, "name": current_user.name, "role": current_user.role}


@router.post("/refresh", response_model=TokenOut)
async def refresh(data: RefreshIn, db: AsyncSession = Depends(get_db)):
    try:
        payload = decode_token(data.refresh_token)
        if payload.get("type") != "refresh":
            raise ValueError
        user_id = uuid.UUID(payload["sub"])
    except (InvalidTokenError, ValueError, KeyError, TypeError):
        raise HTTPException(401, "Invalid refresh token")

    # Lock in the same order as password reset so a reset also revokes
    # a replacement issued by a simultaneous refresh.
    user = await db.get(User, user_id, with_for_update=True)
    if not user or user.session_version != payload.get("version", 0):
        raise HTTPException(401, "Invalid refresh token")
    consumed = await db.scalar(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == hash_token(data.refresh_token),
            RefreshToken.user_id == user.id,
            RefreshToken.revoked.is_(False),
            RefreshToken.expires_at > datetime.datetime.utcnow(),
        )
        .values(revoked=True)
        .returning(RefreshToken.id)
    )
    if consumed is None:
        raise HTTPException(401, "Refresh token invalid or expired")
    return await issue_tokens(user, db)


@router.post("/logout", status_code=204)
async def logout(data: RefreshIn, db: AsyncSession = Depends(get_db)):
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(data.refresh_token))
        .values(revoked=True)
    )
    await db.commit()

@router.post("/forgot-password", dependencies=[Depends(RecoveryRateLimit)])
async def forgot_password(data: ForgotPasswordIn, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if user and user.password_hash:
        reset_token = create_reset_token(user.id, user.session_version)
        # A URL fragment stays in the browser and out of ingress request logs.
        link = f"{settings.frontend_url}/reset-password#token={reset_token}"
        try:
            await send_reset_email(data.email, link)
        except Exception:
            # Same response either way, so the endpoint doesn't reveal which emails exist
            logger.warning("Password reset email delivery failed")
    return {"message": "If that email is registered, a reset link has been sent."}

@router.post("/reset-password", dependencies=[Depends(RecoveryRateLimit)])
async def reset_password(data: ResetPasswordIn, db: AsyncSession = Depends(get_db)):
    try:
        user_id, version = verify_reset_token(data.token)
    except SignatureExpired:
        raise HTTPException(400, "Reset link expired")
    except BadSignature:
        raise HTTPException(400, "Invalid reset link")

    user = await db.get(User, user_id, with_for_update=True)
    if not user or user.session_version != version:
        raise HTTPException(400, "Invalid or already used reset link")

    user.password_hash = await asyncio.to_thread(hash_password, data.new_password)
    user.session_version += 1
    await db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id).values(revoked=True))
    await db.commit()
    return {"message": "Password reset successful"}
