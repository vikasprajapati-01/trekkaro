import uuid
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Index
from app.db.base import Base

class Participant(Base):
    __tablename__ = "participants"
    __table_args__ = (
        Index("ix_participants_booking_id", "booking_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"))
    name: Mapped[str | None] = mapped_column(String, nullable=True)
