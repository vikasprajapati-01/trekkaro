import uuid
from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector
from app.db.base import Base

class TrekEmbedding(Base):
    __tablename__ = "trek_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trek_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("treks.id"), unique=True, index=True)
    content: Mapped[str] = mapped_column(Text)        # the text that was embedded
    embedding: Mapped[list[float]] = mapped_column(Vector(768))  # Must match the configured output dimensionality.
