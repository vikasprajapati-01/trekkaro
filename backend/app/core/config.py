from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    smtp_user: str
    smtp_app_password: str
    google_client_id: str
    google_client_secret: str
    google_api_key: str
    frontend_url: str
    razorpay_key_id: str
    razorpay_key_secret: str
    redis_url: str = "redis://redis:6379"
    resend_api_key: str = ""
    email_from: str = "Trek Platform <noreply@vikas-prajapati.dev>"

settings = Settings()