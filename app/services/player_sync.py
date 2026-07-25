from datetime import datetime, timezone
from typing import Any
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.riot import RiotClient, RiotNotFoundError
from app.repositories.match import MatchRepository
from app.repositories.player import PlayerRepository


@dataclass(frozen=True, slots=True)
class PlayerSyncResult:
    puuid: str
    game_name: str
    tag_line: str
    new_matches_saved: int


class PlayerSyncService:
    def __init__(
        self,
        session: AsyncSession,
        riot_client: RiotClient,
    ) -> None:
        self.session = session
        self.riot_client = riot_client
        self.player_repo = PlayerRepository(session)
        self.match_repo = MatchRepository(session)

    async def refresh_player(
        self,
        *,
        game_name: str,
        tag_line: str,
        queue_id: int = 420,
        match_count: int = 20,
    ) -> PlayerSyncResult:
        account = await self.riot_client.get_account_by_riot_id(
            game_name=game_name,
            tag_line=tag_line,
        )

        puuid = account["puuid"]

        summoner = await self.riot_client.get_summoner_by_puuid(puuid=puuid)

        ranked_entries = await self.riot_client.get_ranked_entries_by_puuid(puuid=puuid)

        player = await self.player_repo.create_or_update_player(
            puuid=puuid,
            game_name=account["gameName"],
            tag_line=account["tagLine"],
            summoner_level=summoner["summonerLevel"],
            profile_icon_id=summoner["profileIconId"],
        )

        await self.player_repo.replace_ranked_entries(
            player_id=player.id,
            entries=[
                {
                    "queue_type": entry["queueType"],
                    "tier": entry["tier"],
                    "rank": entry["rank"],
                    "league_points": entry["leaguePoints"],
                    "wins": entry["wins"],
                    "losses": entry["losses"],
                }
                for entry in ranked_entries
            ],
        )

        riot_match_ids = await self.riot_client.get_match_ids_by_puuid(
            puuid=puuid,
            count=match_count,
            queue=queue_id,
        )

        existing_match_ids = await self.match_repo.get_existing_match_ids(riot_match_ids)

        new_match_ids = [
            match_id for match_id in riot_match_ids if match_id not in existing_match_ids]

        new_matches_saved = 0

        for riot_match_id in new_match_ids:
            try:
                match_data = await self.riot_client.get_match_detail(
                    match_id=riot_match_id,
                )
            except RiotNotFoundError:
                continue

            info = match_data["info"]

            participant = self._find_participant(
                participants=info["participants"],
                puuid=puuid,
            )

            if participant is None:
                continue

            match = await self.match_repo.create_match(
                match_id=riot_match_id,
                queue_id=info["queueId"],
                game_creation=self._timestamp_ms_to_datetime(
                    info["gameCreation"]
                ),
                game_duration=info["gameDuration"],
                patch=self._normalize_patch(info["gameVersion"]),
                raw_json=match_data,
            )

            await self.match_repo.create_player_match(
                player_id=player.id,
                match_id=match.id,
                champion_name=participant["championName"],
                kills=participant["kills"],
                deaths=participant["deaths"],
                assists=participant["assists"],
                win=participant["win"],
                team_position=participant.get("teamPosition") or "UNKNOWN",
            )

            new_matches_saved += 1

        await self.session.commit()

        return PlayerSyncResult(
            puuid=player.puuid,
            game_name=player.game_name,
            tag_line=player.tag_line,
            new_matches_saved=new_matches_saved,
        )

    def _find_participant(
        self,
        *,
        participants: list[dict[str, Any]],
        puuid: str,
    ) -> dict[str, Any] | None:
        for participant in participants:
            if participant.get("puuid") == puuid:
                return participant

        return None

    def _timestamp_ms_to_datetime(self, timestamp_ms: int) -> datetime:
        return datetime.fromtimestamp(
            timestamp_ms / 1000,
            tz=timezone.utc,
        )

    def _normalize_patch(self, game_version: str) -> str:
        parts = game_version.split(".")
        return ".".join(parts[:2])
