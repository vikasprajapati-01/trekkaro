import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.core.security import create_access_token, create_refresh_token, hash_token
from app.schemas.auth import TokenOut


async def issue_tokens(user: User, db: AsyncSession) -> TokenOut:
    access = create_access_token(str(user.id), user.role, user.session_version)
    refresh = create_refresh_token(str(user.id), user.session_version)

    db.add(RefreshToken(
        user_id=user.id,
        token_hash=hash_token(refresh),
        expires_at=datetime.datetime.utcnow() + datetime.timedelta(days=30),
        revoked=False,
    ))
    await db.commit()

    return TokenOut(access_token=access, refresh_token=refresh)
