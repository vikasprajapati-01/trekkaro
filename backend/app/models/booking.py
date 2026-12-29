import uuid
import datetime
from decimal import Decimal
from sqlalchemy import ForeignKey, String, Integer, Numeric, DateTime, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import CheckConstraint, Index
from app.db.base import Base


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("participant_count > 0", name="ck_participants"),
        CheckConstraint("total_amount >= 0 AND amount_paid >= 0 AND refund_amount BETWEEN 0 AND amount_paid", name="ck_booking_money"),
        CheckConstraint("status IN ('pending','booked','cancelled')", name="ck_booking_state"),
        CheckConstraint("payment_status IN ('order_creating','order_unknown','unpaid','paid','free','payment_failed','capture_time_unknown','reconciliation_required','refund_requested','refund_submitting','refund_processing','refund_unknown','refund_failed','refunded','partially_refunded')", name="ck_payment_state"),
        Index("ix_bookings_user_id_created_at", "user_id", "created_at"),
        UniqueConstraint("user_id", "checkout_key", name="uq_user_checkout"),
        UniqueConstraint("razorpay_payment_id", name="uq_booking_payment"),
        UniqueConstraint("razorpay_refund_id", name="uq_booking_refund"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trek_batches.id"))
    participant_count: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String)
    checkout_key: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    checkout_digest: Mapped[str | None] = mapped_column(String(64))
    checkout_expires_at: Mapped[datetime.datetime | None] = mapped_column(DateTime)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    payment_status: Mapped[str] = mapped_column(String, default="unpaid")
    razorpay_order_id: Mapped[str | None] = mapped_column(String, unique=True, index=True, nullable=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String, nullable=True)
    refund_receipt: Mapped[str | None] = mapped_column(String(32))
    razorpay_refund_id: Mapped[str | None] = mapped_column(String)
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, server_default=text("0"))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=datetime.datetime.utcnow)
    cancelled_at: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)


class PaymentEvent(Base):
    __tablename__ = "payment_events"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    kind: Mapped[str] = mapped_column(String(64))
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"))
    received_at: Mapped[datetime.datetime] = mapped_column(DateTime, server_default=func.now())
