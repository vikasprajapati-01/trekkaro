import datetime
import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.responses import RedirectResponse
from fastapi import Request
from app.core.oauth import oauth
from app.core.config import settings
from app.core.limiter import LoginRateLimit, RegisterRateLimit

from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import RegisterIn, VerifyOtpIn, LoginIn, TokenOut, ForgotPasswordIn, ResetPasswordIn
from app.core.security import (
    hash_password, verify_password, generate_otp, hash_token,
    create_access_token, create_refresh_token, decode_token, create_reset_token, verify_reset_token
)
from app.services.email import send_otp_email, send_reset_email
from app.services.token import issue_tokens
from app.schemas.auth import RefreshIn
from app.models.refresh_token import RefreshToken
from itsdangerous import BadSignature, SignatureExpired

logger = logging.getLogger(__name__)

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


@router.post("/register", status_code=201, dependencies=[Depends(RegisterRateLimit)])
async def register(data: RegisterIn, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Email already registered")

    otp = generate_otp()
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        name=data.name,
        email_verified=False,
        otp_code=otp,
        otp_expires_at=datetime.datetime.utcnow() + datetime.timedelta(minutes=10),
    )
    db.add(user)
    await db.flush()
    try:
        await send_otp_email(data.email, otp)
    except Exception:
        # Nothing is committed yet, so the user row is rolled back and can retry
        logger.exception("Failed to send verification email")
        raise HTTPException(503, "Could not send the verification email. Please try again later.")
    await db.commit()
    return {"message": "Registered. Check your email for the verification code."}


@router.post("/verify-otp")
async def verify_otp(data: VerifyOtpIn, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if not user or user.otp_code != data.otp:
        raise HTTPException(400, "Invalid code")
    if user.otp_expires_at < datetime.datetime.utcnow():
        raise HTTPException(400, "Code expired")

    user.email_verified = True
    user.otp_code = None
    user.otp_expires_at = None
    await db.commit()
    return {"message": "Email verified"}


@router.post("/login", response_model=TokenOut, dependencies=[Depends(LoginRateLimit)])
async def login(data: LoginIn, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if not user or not user.password_hash or not verify_password(data.password, user.password_hash):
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
    except Exception:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user

async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return current_user

@router.get("/google/login")
async def google_login(request: Request):
    redirect_uri = request.url_for("google_callback")
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/google/callback", name="google_callback")
async def google_callback(request: Request, db: AsyncSession = Depends(get_db)):
    token = await oauth.google.authorize_access_token(request)
    profile = token["userinfo"]

    result = await db.execute(select(User).where(User.google_id == profile["sub"]))
    user = result.scalar_one_or_none()

    if not user:
        result = await db.execute(select(User).where(User.email == profile["email"]))
        user = result.scalar_one_or_none()
        if user:
            user.google_id = profile["sub"]
        else:
            user = User(
                email=profile["email"],
                name=profile.get("name", profile["email"]),
                google_id=profile["sub"],
                email_verified=True,
            )
            db.add(user)
        await db.commit()
        await db.refresh(user)

    tokens = await issue_tokens(user, db)
    return RedirectResponse(
        f"{settings.frontend_url}/auth/callback?access_token={tokens.access_token}&refresh_token={tokens.refresh_token}"
    )


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return {"id": str(current_user.id), "email": current_user.email, "name": current_user.name, "role": current_user.role}


@router.post("/refresh", response_model=TokenOut)
async def refresh(data: RefreshIn, db: AsyncSession = Depends(get_db)):
    try:
        payload = decode_token(data.refresh_token)
        if payload.get("type") != "refresh":
            raise ValueError
    except Exception:
        raise HTTPException(401, "Invalid refresh token")

    token_hash = hash_token(data.refresh_token)
    result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    stored = result.scalar_one_or_none()
    if not stored or stored.revoked or stored.expires_at < datetime.datetime.utcnow():
        raise HTTPException(401, "Refresh token invalid or expired")

    stored.revoked = True
    user = await db.get(User, stored.user_id)
    return await issue_tokens(user, db)

@router.post("/forgot-password")
async def forgot_password(data: ForgotPasswordIn, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if user:
        reset_token = create_reset_token(data.email)
        link = f"{settings.frontend_url}/reset-password?token={reset_token}"
        try:
            await send_reset_email(data.email, link)
        except Exception:
            # Same response either way, so the endpoint doesn't reveal which emails exist
            logger.exception("Failed to send password reset email")
    return {"message": "If that email is registered, a reset link has been sent."}

@router.post("/reset-password")
async def reset_password(data: ResetPasswordIn, db: AsyncSession = Depends(get_db)):
    try:
        email = verify_reset_token(data.token)
    except SignatureExpired:
        raise HTTPException(400, "Reset link expired")
    except BadSignature:
        raise HTTPException(400, "Invalid reset link")

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "User not found")

    user.password_hash = hash_password(data.new_password)
    await db.commit()
    return {"message": "Password reset successful"}