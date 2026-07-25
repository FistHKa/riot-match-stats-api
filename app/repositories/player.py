from sqlalchemy import delete, select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Player, RankedEntry


class PlayerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_puuid(self, puuid: str) -> Player | None:
        result = await self.session.execute(
            select(Player).where(Player.puuid == puuid)
        )
        return result.scalar_one_or_none()

    async def get_by_riot_id(
        self,
        game_name: str,
        tag_line: str,
    ) -> Player | None:
        result = await self.session.execute(
            select(Player).where(
                func.lower(Player.game_name) == game_name.strip().lower(),
                func.lower(Player.tag_line) == tag_line.strip().lower(),
            )
        )

        return result.scalar_one_or_none()

    async def get_profile_by_puuid(self, puuid: str) -> Player | None:
        result = await self.session.execute(
            select(Player)
            .options(selectinload(Player.ranked_entries))
            .where(Player.puuid == puuid)
        )
        return result.scalar_one_or_none()

    async def create_or_update_player(
            self,
            *,
            puuid: str,
            game_name: str,
            tag_line: str,
            summoner_level: int,
            profile_icon_id: int,
    ) -> Player:
        player = await self.get_by_puuid(puuid)

        if player is None:
            player = Player(
                puuid=puuid,
                game_name=game_name,
                tag_line=tag_line,
                summoner_level=summoner_level,
                profile_icon_id=profile_icon_id,
            )
            self.session.add(player)
        else:
            player.game_name = game_name
            player.tag_line = tag_line
            player.summoner_level = summoner_level
            player.profile_icon_id = profile_icon_id

        await self.session.flush()
        return player

    async def replace_ranked_entries(
        self,
        *,
        player_id: int,
        entries: list[dict],
    ) -> None:
        await self.session.execute(
            delete(RankedEntry).where(RankedEntry.player_id == player_id)
        )

        for entry in entries:
            ranked_entry = RankedEntry(
                player_id=player_id,
                queue_type=entry["queue_type"],
                tier=entry["tier"],
                rank=entry["rank"],
                league_points=entry["league_points"],
                wins=entry["wins"],
                losses=entry["losses"],
            )
            self.session.add(ranked_entry)

        await self.session.flush()
