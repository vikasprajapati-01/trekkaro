from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    # resend_api_key: str
    smtp_user: str
    smtp_app_password: str
    google_client_id: str
    google_client_secret: str
    frontend_url: str
    razorpay_key_id: str
    razorpay_key_secret: str

    class Config:
        env_file = ".env"

settings = Settings()