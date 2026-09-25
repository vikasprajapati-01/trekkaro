import uuid
import datetime
from sqlalchemy import ForeignKey, String, Integer, Date
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class ItineraryStop(Base):
    __tablename__ = "itinerary_stops"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    planned_trek_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("planned_treks.id"))
    order: Mapped[int] = mapped_column("stop_order", Integer)  # "order" is a reserved SQL word
    location: Mapped[str] = mapped_column(String)
    notes: Mapped[str | None] = mapped_column(String, nullable=True)
    planned_date: Mapped[datetime.date | None] = mapped_column(Date, nullable=True)