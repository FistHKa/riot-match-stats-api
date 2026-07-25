from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import SyncJobStatus


class RefreshPlayerRequest(BaseModel):
    game_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        examples=["G2 SkewMond"],
    )
    tag_line: str = Field(
        ...,
        min_length=1,
        max_length=100,
        examples=["3327"],
    )
    queue_id: int = Field(
        default=420,
        ge=0,
        examples=[420],
    )
    match_count: int = Field(
        default=20,
        ge=1,
        le=100,
        examples=[20],
    )


class SyncJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    game_name: str
    tag_line: str
    queue_id: int
    match_count: int
    status: SyncJobStatus
    attempts: int
    new_matches_saved: int
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
