import secrets
import uuid
import datetime
import hashlib
from passlib.context import CryptContext
import jwt
from app.core.config import settings
from itsdangerous import BadSignature, Signer, URLSafeTimedSerializer

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
serializer = URLSafeTimedSerializer(settings.secret_key)
otp_signer = Signer(settings.secret_key, salt="email-otp", digest_method=hashlib.sha256)

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def otp_digest(email: str, otp: str) -> str:
    return otp_signer.get_signature(f"{email}:{otp}").decode("ascii")

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def create_access_token(user_id: str, role: str, version: int) -> str:
    expire = datetime.datetime.utcnow() + datetime.timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": user_id, "role": role, "exp": expire, "type": "access",
               "jti": uuid.uuid4().hex, "version": version}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)

def create_refresh_token(user_id: str, version: int) -> str:
    expire = datetime.datetime.utcnow() + datetime.timedelta(days=30)
    payload = {"sub": user_id, "exp": expire, "type": "refresh",
               "jti": uuid.uuid4().hex, "version": version}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)

def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm],
                      options={"require": ["exp", "sub"]})

def create_reset_token(user_id: uuid.UUID, version: int) -> str:
    return serializer.dumps([str(user_id), version], salt="password-reset-v2")

def verify_reset_token(token: str, max_age_seconds: int = 3600) -> tuple[uuid.UUID, int]:
    data = serializer.loads(token, salt="password-reset-v2", max_age=max_age_seconds)
    if not isinstance(data, list) or len(data) != 2:
        raise BadSignature("Invalid reset link")
    return uuid.UUID(data[0]), data[1]
