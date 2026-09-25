import uuid
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class PlannedTrekParticipant(Base):
    __tablename__ = "planned_trek_participants"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    planned_trek_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("planned_treks.id"))
    name: Mapped[str | None] = mapped_column(String, nullable=True)