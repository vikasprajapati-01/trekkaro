from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field


def validate_password(value: str) -> str:
    if not value.strip() or len(value.encode("utf-8")) > 72:
        raise ValueError("Use a non-blank password of at most 72 UTF-8 bytes")
    return value


NewPassword = Annotated[str, Field(min_length=8), AfterValidator(validate_password)]

class RegisterIn(BaseModel):
    email: EmailStr
    password: NewPassword
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")

class VerifyOtpIn(BaseModel):
    email: EmailStr
    otp: str = Field(pattern=r"^[0-9]{6}$")

class LoginIn(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(max_length=72), AfterValidator(validate_password)]

class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=4096)

class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResendOtpIn(BaseModel):
    email: EmailStr

class ResetPasswordIn(BaseModel):
    token: str = Field(max_length=2048)
    new_password: NewPassword
