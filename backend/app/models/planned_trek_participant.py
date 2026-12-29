import uuid
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Index
from app.db.base import Base

class PlannedTrekParticipant(Base):
    __tablename__ = "planned_trek_participants"
    __table_args__ = (
        Index("ix_planned_trek_participants_planned_trek_id", "planned_trek_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    planned_trek_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("planned_treks.id"))
    name: Mapped[str | None] = mapped_column(String, nullable=True)
