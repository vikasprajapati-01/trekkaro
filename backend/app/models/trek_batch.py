import uuid
import datetime
from sqlalchemy import ForeignKey, String, Integer, Numeric, Date
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class TrekBatch(Base):
    __tablename__ = "trek_batches"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trek_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("treks.id"))
    start_date: Mapped[datetime.date] = mapped_column(Date)
    end_date: Mapped[datetime.date] = mapped_column(Date)
    price: Mapped[float] = mapped_column(Numeric(10, 2))
    seats_total: Mapped[int] = mapped_column(Integer)
    seats_available: Mapped[int] = mapped_column(Integer)
    guide_name: Mapped[str | None] = mapped_column(String, nullable=True)