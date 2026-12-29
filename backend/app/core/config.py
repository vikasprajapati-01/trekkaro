from typing import Literal
from urllib.parse import urlsplit

from pydantic import PositiveInt, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", hide_input_in_errors=True)

    app_env: Literal["development", "test", "production"] = "production"
    database_url: str
    secret_key: str
    algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: PositiveInt = 30
    # Accept legacy .env keys during the transition to Resend.
    smtp_user: str | None = None
    smtp_app_password: str | None = None
    google_client_id: str
    google_client_secret: str
    google_redirect_uri: str = ""
    google_api_key: str
    gemini_model: str = "gemini-2.5-flash"
    frontend_url: str
    razorpay_key_id: str
    razorpay_key_secret: str
    razorpay_webhook_secret: str = ""
    checkout_minutes: PositiveInt = 30
    redis_url: str
    proxy_shared_secret: str = ""
    login_per_minute: PositiveInt = 5
    register_per_minute: PositiveInt = 3
    verify_per_minute: PositiveInt = 10
    resend_per_minute: PositiveInt = 3
    recovery_per_minute: PositiveInt = 5
    chat_per_minute: PositiveInt = 10
    resend_api_key: str
    email_from: str

    @model_validator(mode="after")
    def validate_environment(self):
        frontend = urlsplit(self.frontend_url)
        if (frontend.scheme not in ("http", "https") or not frontend.hostname or frontend.username
                or frontend.path not in ("", "/") or frontend.query or frontend.fragment):
            raise ValueError("FRONTEND_URL must be a single origin")
        self.frontend_url = self.frontend_url.rstrip("/")
        if self.app_env != "production":
            return self

        for name in ("secret_key", "razorpay_key_id", "razorpay_key_secret", "razorpay_webhook_secret",
                     "google_client_id", "google_client_secret", "google_api_key", "gemini_model",
                     "email_from", "resend_api_key", "redis_url", "database_url"):
            value = getattr(self, name).strip()
            if not value or value.lower().startswith(("dummy", "replace-", "placeholder")) or "example.invalid" in value:
                raise ValueError(f"Set {name.upper()} for production")
        if len(self.secret_key.encode()) < 32 or (self.proxy_shared_secret and len(self.proxy_shared_secret) < 32):
            raise ValueError("Production signing and proxy keys must be at least 32 bytes")
        if self.proxy_shared_secret == self.secret_key:
            raise ValueError("Use distinct signing and proxy keys")
        callback = urlsplit(self.google_redirect_uri)
        if (frontend.scheme != "https" or callback.scheme != "https" or not callback.hostname
                or callback.path != "/api/v1/auth/google/callback" or callback.query or callback.fragment
                or callback.username or {frontend.hostname, callback.hostname} & {"localhost", "127.0.0.1", "::1"}):
            raise ValueError("Configure HTTPS frontend and Google callback origins for production")
        return self


settings = Settings()
