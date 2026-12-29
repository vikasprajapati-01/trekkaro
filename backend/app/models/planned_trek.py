import uuid
import datetime
from sqlalchemy import ForeignKey, String, Integer, Numeric, Date
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import CheckConstraint
from app.db.base import Base

class PlannedTrek(Base):
    __tablename__ = "planned_treks"
    __table_args__ = (
        CheckConstraint("participant_count > 0 AND likes_count >= 0 AND expected_cost >= 0", name="ck_plan_values"),
        CheckConstraint("planned_end_date >= planned_start_date", name="ck_plan_dates"),
        CheckConstraint("visibility IN ('private','public')", name="ck_visibility"),
        CheckConstraint("status IN ('draft','submitted','approved','rejected')", name="ck_plan_state"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(String)
    region: Mapped[str] = mapped_column(String)
    start_point: Mapped[str] = mapped_column(String)
    end_point: Mapped[str] = mapped_column(String)
    planned_start_date: Mapped[datetime.date] = mapped_column(Date)
    planned_end_date: Mapped[datetime.date] = mapped_column(Date)
    difficulty: Mapped[str] = mapped_column(String)
    expected_cost: Mapped[float] = mapped_column(Numeric(10, 2))
    participant_count: Mapped[int] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(String, nullable=True)
    visibility: Mapped[str] = mapped_column(String)       # private / public
    status: Mapped[str] = mapped_column(String, default="draft")  # draft/planned/completed/submitted/approved/rejected
    likes_count: Mapped[int] = mapped_column(Integer, default=0)
