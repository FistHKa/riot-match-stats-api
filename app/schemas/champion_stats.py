from pydantic import BaseModel


class ChampionStatsOut(BaseModel):
    champion_name: str
    games: int
    wins: int
    losses: int
    win_rate: float
    avg_kills: float
    avg_deaths: float
    avg_assists: float
    kda: float
