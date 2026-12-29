import uuid
import datetime
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field



ParticipantName = Annotated[str, Field(max_length=150)]


class StopCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_max_length=4000)
    order: int = Field(ge=1)
    location: str
    notes: str | None = None
    planned_date: datetime.date | None = None


class StopUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_max_length=4000)
    order: int | None = Field(default=None, ge=1)
    location: str | None = None
    notes: str | None = None
    planned_date: datetime.date | None = None


class StopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    planned_trek_id: uuid.UUID
    order: int
    location: str
    notes: str | None = None
    planned_date: datetime.date | None = None



class PlannedTrekCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_max_length=4000)
    name: str
    description: str
    region: str
    start_point: str
    end_point: str
    planned_start_date: datetime.date
    planned_end_date: datetime.date
    difficulty: str
    expected_cost: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    participant_count: int = Field(ge=1, le=1000)
    notes: str | None = None
    visibility: Literal["private", "public"] = "private"
    participant_names: list[ParticipantName | None] = Field(default_factory=list, max_length=1000)


class PlannedTrekUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_max_length=4000)
    participant_names: list[ParticipantName | None] | None = Field(None, max_length=1000)
    name: str | None = None
    description: str | None = None
    region: str | None = None
    start_point: str | None = None
    end_point: str | None = None
    planned_start_date: datetime.date | None = None
    planned_end_date: datetime.date | None = None
    difficulty: str | None = None
    expected_cost: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    participant_count: int | None = Field(default=None, ge=1, le=1000)
    notes: str | None = None
    visibility: Literal["private", "public"] = "private"


class PublicPlannedTrek(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    description: str
    region: str
    difficulty: str
    expected_cost: float
    likes_count: int
    visibility: Literal["public"]


class PlannedTrekOut(BaseModel):
    # Existing records are read without imposing new input limits.
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    description: str
    region: str
    start_point: str
    end_point: str
    planned_start_date: datetime.date
    planned_end_date: datetime.date
    difficulty: str
    expected_cost: float
    participant_count: int
    notes: str | None = None
    visibility: str
    status: str
    likes_count: int
    stops: list[StopOut] = []
    participant_names: list[str | None] = Field(default_factory=list)


class AdminPlannedTrekOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    region: str
    difficulty: str
    planned_start_date: datetime.date
    planned_end_date: datetime.date
    expected_cost: float
    participant_count: int
    stop_count: int
