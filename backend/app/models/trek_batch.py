import uuid
import datetime
from sqlalchemy import ForeignKey, String, Integer, Numeric, Date, Boolean, false
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import CheckConstraint, Index
from app.db.base import Base

class TrekBatch(Base):
    __tablename__ = "trek_batches"
    __table_args__ = (
        CheckConstraint("seats_total > 0 AND seats_available BETWEEN 0 AND seats_total", name="ck_capacity"),
        CheckConstraint("end_date >= start_date", name="ck_batch_dates"),
        CheckConstraint("price >= 0 AND (NOT approved_free OR price = 0)", name="ck_price"),
        Index("ix_trek_batches_trek_id_start_date", "trek_id", "start_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trek_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("treks.id"))
    start_date: Mapped[datetime.date] = mapped_column(Date)
    end_date: Mapped[datetime.date] = mapped_column(Date)
    price: Mapped[float] = mapped_column(Numeric(10, 2))
    approved_free: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    seats_total: Mapped[int] = mapped_column(Integer)
    seats_available: Mapped[int] = mapped_column(Integer)
    guide_name: Mapped[str | None] = mapped_column(String, nullable=True)
