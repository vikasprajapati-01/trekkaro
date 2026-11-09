import uuid
from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class PlannedTrekLike(Base):
    __tablename__ = "planned_trek_likes"
    __table_args__ = (UniqueConstraint("user_id", "planned_trek_id", name="uq_like_user_planned_trek"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    planned_trek_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("planned_treks.id"))