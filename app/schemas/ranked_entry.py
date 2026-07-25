from pydantic import BaseModel, ConfigDict


class RankedEntryOut(BaseModel):
    queue_type: str
    tier: str
    rank: str
    league_points: int
    wins: int
    losses: int

    model_config = ConfigDict(from_attributes=True)
