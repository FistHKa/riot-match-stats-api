from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PlayerMatchOut(BaseModel):
    match_id: str
    queue_id: int
    game_creation: datetime
    game_duration: int
    patch: str

    champion_name: str
    kills: int
    deaths: int
    assists: int
    win: bool
    team_position: str

    model_config = ConfigDict(from_attributes=True)
