import uuid
import datetime
from pydantic import BaseModel, ConfigDict, Field


class BookingCreate(BaseModel):
    batch_id: uuid.UUID
    participant_count: int = Field(ge=1)
    participant_names: list[str] = []  # optional; missing names are stored as empty


class OrderOut(BaseModel):
    booking_id: uuid.UUID
    razorpay_order_id: str
    razorpay_key_id: str
    amount: float
    amount_paise: int
    currency: str = "INR"


class PaymentVerifyIn(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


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