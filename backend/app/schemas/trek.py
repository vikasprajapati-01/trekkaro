import uuid
from pydantic import BaseModel, ConfigDict

class TrekOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    difficulty: str
    altitude: int
    duration_days: int
    season: str
    region: str
    tags: str | None = None