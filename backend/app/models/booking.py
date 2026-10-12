import uuid
import datetime
from sqlalchemy import ForeignKey, String, Integer, Numeric, DateTime, text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trek_batches.id"))
    participant_count: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String)  # pending / booked / cancelled
    total_amount: Mapped[float] = mapped_column(Numeric(10, 2))
    amount_paid: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    payment_status: Mapped[str] = mapped_column(String, default="unpaid")  # unpaid / paid / refunded / refund_failed
    razorpay_order_id: Mapped[str | None] = mapped_column(String, unique=True, index=True, nullable=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String, nullable=True)
    refund_amount: Mapped[float] = mapped_column(Numeric(10, 2), default=0, server_default=text("0"))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=datetime.datetime.utcnow)
    cancelled_at: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)