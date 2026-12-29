import uuid
import datetime
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class BookingCreate(BaseModel):
    checkout_key: uuid.UUID | None = None
    expected_total_paise: int | None = Field(default=None, ge=0, strict=True)
    expected_start_date: datetime.date | None = None
    expected_end_date: datetime.date | None = None
    batch_id: uuid.UUID
    participant_count: int = Field(ge=1, le=1000)
    participant_names: list[Annotated[str, Field(max_length=150)]] = Field(default_factory=list)


class FreeBookingOut(BaseModel):
    booking_id: uuid.UUID
    free: Literal[True] = True


class OrderOut(BaseModel):
    booking_id: uuid.UUID
    razorpay_order_id: str
    razorpay_key_id: str
    amount: float
    amount_paise: int
    currency: str = "INR"


class PaymentVerifyIn(BaseModel):
    razorpay_order_id: str = Field(pattern=r"^order_[A-Za-z0-9]+$")
    razorpay_payment_id: str = Field(pattern=r"^pay_[A-Za-z0-9]+$")
    razorpay_signature: str = Field(min_length=1, max_length=256, pattern=r"^[a-zA-Z0-9]+$")


EXPIRABLE_PAYMENTS = ("unpaid", "payment_failed")


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    batch_id: uuid.UUID
    participant_count: int
    status: str
    total_amount: float
    amount_paid: float
    payment_status: str
    refund_amount: float
    created_at: datetime.datetime
    checkout_expires_at: datetime.datetime | None = None

    @model_validator(mode="after")
    def display_expired_checkout(self):
        if (self.status == "pending" and self.payment_status in EXPIRABLE_PAYMENTS
                and self.checkout_expires_at and self.checkout_expires_at <= datetime.datetime.utcnow()):
            self.status = "expired"
        return self


class BookingDetailOut(BookingOut):
    trek_id: uuid.UUID
    trek_name: str
    start_date: datetime.date
    end_date: datetime.date
    guide_name: str | None = None
    participants: list[str | None] = []
    can_cancel: bool = False
    cancel_refund_amount: float | None = None
    cancel_refund_percent: int | None = None


class AdminBookingOut(BaseModel):
    id: uuid.UUID
    user_name: str
    user_email: str
    trek_name: str
    start_date: datetime.date
    end_date: datetime.date
    participant_count: int
    status: str
    payment_status: str
    amount_paid: float
    refund_amount: float
    created_at: datetime.datetime
