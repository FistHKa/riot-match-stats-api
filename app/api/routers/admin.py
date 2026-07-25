from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.repositories.sync_job import SyncJobRepository, ActiveSyncJobAlreadyExistsError
from app.schemas.refresh import RefreshPlayerRequest, SyncJobResponse


router = APIRouter(
    prefix="/admin",
    tags=["admin"],
)


@router.post(
    "/players/refresh",
    response_model=SyncJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def refresh_player(
    payload: RefreshPlayerRequest,
    session: AsyncSession = Depends(get_db_session),
) -> SyncJobResponse:
    repo = SyncJobRepository(session)

    try:
        job = await repo.create(
            game_name=payload.game_name,
            tag_line=payload.tag_line,
            queue_id=payload.queue_id,
            match_count=payload.match_count,
        )
    except ActiveSyncJobAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return job


@router.get(
    "/sync-jobs/{job_id}",
    response_model=SyncJobResponse,
)
async def get_sync_job(
    job_id: int,
    session: AsyncSession = Depends(get_db_session),
) -> SyncJobResponse:
    repo = SyncJobRepository(session)

    job = await repo.get_by_id(job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sync job not found",
        )

    return job
