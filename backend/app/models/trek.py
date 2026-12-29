import uuid
from datetime import datetime
from sqlalchemy import DateTime
from sqlalchemy import String, Integer, UniqueConstraint
from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class Trek(Base):
    __tablename__ = "treks"
    __table_args__ = (UniqueConstraint("source_planned_trek_id", name="uq_trek_source"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_planned_trek_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("planned_treks.id"), nullable=True)
    embedding_status: Mapped[str] = mapped_column(String, server_default="pending")
    embedding_claim: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(String)
    difficulty: Mapped[str] = mapped_column(String)
    altitude: Mapped[int | None] = mapped_column(Integer)
    duration_days: Mapped[int] = mapped_column(Integer)
    season: Mapped[str | None] = mapped_column(String)
    region: Mapped[str] = mapped_column(String)
    tags: Mapped[str | None] = mapped_column(String, nullable=True)
