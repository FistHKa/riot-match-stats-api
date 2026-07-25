from sqlalchemy import desc, case, func, select, Numeric, cast
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Match, PlayerMatch, Player


class MatchRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_existing_match_ids(
            self,
            match_ids: list[str],
    ) -> set[str]:
        if not match_ids:
            return set()

        result = await self.session.execute(
            select(Match.match_id).where(Match.match_id.in_(match_ids))
        )

        return set(result.scalars().all())

    async def create_match(
            self,
            *,
            match_id: int,
            queue_id: int,
            game_creation,
            game_duration: int,
            patch: str,
            raw_json: dict,
    ) -> Match:
        match = Match(
            match_id=match_id,
            queue_id=queue_id,
            game_creation=game_creation,
            game_duration=game_duration,
            patch=patch,
            raw_json=raw_json,
        )

        self.session.add(match)
        await self.session.flush()

        return match

    async def create_player_match(
        self,
        *,
        player_id: int,
        match_id: int,
        champion_name: str,
        kills: int,
        deaths: int,
        assists: int,
        win: bool,
        team_position: str,
    ) -> PlayerMatch:
        player_match = PlayerMatch(
            player_id=player_id,
            match_id=match_id,
            champion_name=champion_name,
            kills=kills,
            deaths=deaths,
            assists=assists,
            win=win,
            team_position=team_position,
        )

        self.session.add(player_match)
        await self.session.flush()

        return player_match

    async def get_recent_matches(
            self,
            *,
            puuid: str,
            limit: int = 20,
            offset: int = 0,
    ) -> list:
        result = await self.session.execute(
            select(
                Match.match_id,
                Match.queue_id,
                Match.game_creation,
                Match.game_duration,
                Match.patch,
                PlayerMatch.champion_name,
                PlayerMatch.kills,
                PlayerMatch.deaths,
                PlayerMatch.assists,
                PlayerMatch.win,
                PlayerMatch.team_position,
            )
            .join(PlayerMatch, PlayerMatch.match_id == Match.id)
            .join(Player, Player.id == PlayerMatch.player_id)
            .where(Player.puuid == puuid)
            .order_by(desc(Match.game_creation))
            .limit(limit)
            .offset(offset)
        )

        return result.mappings().all()

    async def get_champion_stats(
            self,
            *,
            puuid: str,
    ) -> list:
        wins_count = func.sum(
            case(
                (PlayerMatch.win.is_(True), 1),
                else_=0,
            )
        )

        games_count = func.count(PlayerMatch.id)

        result = await self.session.execute(
            select(
                PlayerMatch.champion_name.label("champion_name"),
                games_count.label("games"),
                wins_count.label("wins"),
                (games_count - wins_count).label("losses"),
                func.round(
                    cast(
                        (wins_count * 100.0) / games_count,
                        Numeric,
                    ),
                    2,
                ).label("win_rate"),
                func.round(
                    cast(
                        func.avg(PlayerMatch.kills),
                        Numeric,
                    ),
                    2,
                ).label("avg_kills"),
                func.round(
                    cast(
                        func.avg(PlayerMatch.deaths),
                        Numeric,
                    ),
                    2,
                ).label("avg_deaths"),
                func.round(
                    cast(
                        func.avg(PlayerMatch.assists),
                        Numeric,
                    ),
                    2,
                ).label("avg_assists"),
                func.round(
                    cast(
                        (
                            func.sum(PlayerMatch.kills)
                            + func.sum(PlayerMatch.assists)
                        )
                        /
                        func.greatest(
                            func.sum(PlayerMatch.deaths),
                            1,
                        ),
                        Numeric,
                    ),
                    2,
                ).label("kda"),
            )
            .join(Player, Player.id == PlayerMatch.player_id)
            .where(Player.puuid == puuid)
            .group_by(PlayerMatch.champion_name)
            .order_by(desc(games_count))
        )

        return result.mappings().all()
