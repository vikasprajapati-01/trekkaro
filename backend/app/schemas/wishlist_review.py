import uuid
import datetime
from pydantic import BaseModel, ConfigDict, Field


class WishlistTrekOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    trek_id: uuid.UUID
    name: str
    difficulty: str
    region: str
    season: str | None


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: str | None = Field(None, max_length=4000)


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    trek_id: uuid.UUID
    rating: int
    text: str | None = None
    created_at: datetime.datetime
