"""Google validates identity. Only the initiating browser can redeem the handoff."""
import logging
import secrets
import uuid
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field, ValidationError
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import get_redis
from app.core.config import settings
from app.core.oauth import oauth
from app.core.security import hash_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import TokenOut
from app.services.token import issue_tokens

router = APIRouter(prefix="/google")
logger = logging.getLogger(__name__)
CODE_LIFETIME = 60


class Profile(BaseModel):
    sub: str = Field(min_length=1)
    email: EmailStr
    name: str | None = None


class Exchange(BaseModel):
    code: str = Field(pattern=r"^[a-f0-9]{64}$")
    verifier: str = Field(pattern=r"^[a-f0-9]{64}$")


def redirect(path: str) -> RedirectResponse:
    return RedirectResponse(
        settings.frontend_url.rstrip("/") + path, status_code=303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


@router.get("/login")
async def google_login(request: Request, challenge: str = Query(pattern=r"^[a-f0-9]{64}$")):
    if not settings.google_redirect_uri:
        return redirect("/login?error=google_auth_failed")
    state = secrets.token_urlsafe(32)
    request.session["google_flow"] = {"state": state, "challenge": challenge}
    try:
        return await oauth.google.authorize_redirect(request, settings.google_redirect_uri, state=state)
    except Exception:
        logger.warning("Google authorization unavailable")
        return redirect("/login?error=google_auth_failed")


@router.get("/callback")
async def google_callback(request: Request, db: AsyncSession = Depends(get_db)):
    failure = redirect("/login?error=google_auth_failed")
    flow = request.session.pop("google_flow", None)
    redis = get_redis()
    if not flow or request.query_params.get("state") != flow["state"] or redis is None:
        return failure
    try:
        # Authlib validates its saved state, the ID token and the OIDC nonce.
        token = await oauth.google.authorize_access_token(request)
    except Exception:
        logger.warning("Google authorization failed")
        return failure
    claims = token.get("userinfo")
    if not claims or claims.get("email_verified") is not True:
        return failure
    try:
        profile = Profile.model_validate(dict(claims))
    except ValidationError:
        return failure

    user = await db.scalar(select(User).where(User.google_id == profile.sub))
    if user is None:
        # Email alone is insufficient proof of ownership of a password account.
        if await db.scalar(select(User.id).where(User.email == profile.email)):
            return redirect("/login?error=use_existing_login")
        user = User(email=profile.email, name=profile.name or profile.email,
                    google_id=profile.sub, email_verified=True)
        db.add(user)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            return failure
    if not user.email_verified:
        return failure

    code = secrets.token_hex(32)
    key = f"oauth:{hash_token(code)}:{flow['challenge']}"
    try:
        if not await redis.set(key, str(user.id), ex=CODE_LIFETIME, nx=True):
            return failure
    except RedisError:
        return failure
    return redirect("/api/auth/set-session?" + urlencode({"code": code}))


@router.post("/exchange", response_model=TokenOut)
async def exchange(body: Exchange, db: AsyncSession = Depends(get_db)):
    redis = get_redis()
    if redis is None:
        raise HTTPException(503, "Sign-in unavailable")
    key = f"oauth:{hash_token(body.code)}:{hash_token(body.verifier)}"
    try:
        user_id = await redis.getdel(key)
    except RedisError:
        raise HTTPException(503, "Sign-in unavailable")
    user = await db.get(User, uuid.UUID(user_id)) if user_id else None
    if not user or not user.google_id or not user.email_verified:
        raise HTTPException(401, "Invalid or expired sign-in code")
    return await issue_tokens(user, db)
