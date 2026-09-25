import uuid
import datetime
from sqlalchemy import ForeignKey, String, Integer, Numeric, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trek_batches.id"))
    participant_count: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String)          # reserved / booked / cancelled / expired
    amount_paid: Mapped[float] = mapped_column(Numeric(10, 2))
    payment_status: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=datetime.datetime.utcnow)