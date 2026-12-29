import uuid
import datetime
from sqlalchemy import ForeignKey, String, Integer, Date
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Index
from app.db.base import Base

class ItineraryStop(Base):
    __tablename__ = "itinerary_stops"
    __table_args__ = (
        Index("ix_itinerary_stops_planned_trek_id_stop_order", "planned_trek_id", "stop_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    planned_trek_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("planned_treks.id"))
    order: Mapped[int] = mapped_column("stop_order", Integer)  # "order" is a reserved SQL word
    location: Mapped[str] = mapped_column(String)
    notes: Mapped[str | None] = mapped_column(String, nullable=True)
    planned_date: Mapped[datetime.date | None] = mapped_column(Date, nullable=True)
