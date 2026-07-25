from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.repositories.match import MatchRepository
from app.repositories.player import PlayerRepository
from app.schemas.champion_stats import ChampionStatsOut
from app.schemas.player import PlayerProfileOut, PlayerOut
from app.schemas.match import PlayerMatchOut

router = APIRouter(
    prefix="/players",
    tags=["players"]
)


@router.get(
    "/search",
    response_model=PlayerOut,
)
async def search_player(
    game_name: str = Query(...),
    tag_line: str = Query(...),
    session: AsyncSession = Depends(get_db_session),
):
    repo = PlayerRepository(session)

    player = await repo.get_by_riot_id(
        game_name=game_name,
        tag_line=tag_line,
    )

    if player is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Player not found",
        )

    return player


@router.get(
    "/{puuid}",
    response_model=PlayerProfileOut
)
async def get_player_profile(
    puuid: str,
    session: AsyncSession = Depends(get_db_session),
):
    repo = PlayerRepository(session)

    player = await repo.get_profile_by_puuid(puuid)

    if player is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Player not found",
        )

    return player


@router.get(
    "/{puuid}/matches",
    response_model=list[PlayerMatchOut]
)
async def get_player_recent_matches(
    puuid: str,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_db_session),
):
    player_repo = PlayerRepository(session)
    match_repo = MatchRepository(session)

    player = await player_repo.get_by_puuid(puuid)

    if player is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Player not found",
        )

    return await match_repo.get_recent_matches(
        puuid=puuid,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{puuid}/champions",
    response_model=list[ChampionStatsOut],
)
async def get_player_champion_stats(
    puuid: str,
    session: AsyncSession = Depends(get_db_session),
):
    player_repo = PlayerRepository(session)
    match_repo = MatchRepository(session)

    player = await player_repo.get_by_puuid(puuid)

    if player is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Player not found",
        )

    return await match_repo.get_champion_stats(
        puuid=puuid,
    )
