from pydantic import BaseModel, ConfigDict

from app.schemas.ranked_entry import RankedEntryOut


class PlayerOut(BaseModel):
    puuid: str
    game_name: str
    tag_line: str
    summoner_level: int
    profile_icon_id: int

    model_config = ConfigDict(from_attributes=True)


class PlayerProfileOut(PlayerOut):
    ranked_entries: list[RankedEntryOut]
