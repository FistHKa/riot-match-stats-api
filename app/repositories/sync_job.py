from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SyncJob, SyncJobStatus


class ActiveSyncJobAlreadyExistsError(Exception):
    pass


class SyncJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        game_name: str,
        tag_line: str,
        queue_id: int = 420,
        match_count: int = 20,
    ) -> SyncJob:
        job = SyncJob(
            game_name=game_name,
            tag_line=tag_line,
            queue_id=queue_id,
            match_count=match_count,
            status=SyncJobStatus.PENDING,
        )

        self.session.add(job)

        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()

            raise ActiveSyncJobAlreadyExistsError(
                "An active sync job already exists for this player and queue"
            ) from exc

        await self.session.refresh(job)

        return job

    async def get_by_id(
        self,
        job_id: int,
    ) -> SyncJob | None:
        result = await self.session.execute(
            select(SyncJob).where(SyncJob.id == job_id)
        )

        return result.scalar_one_or_none()

    async def get_next_pending(self) -> SyncJob | None:
        result = await self.session.execute(
            select(SyncJob)
            .where(SyncJob.status == SyncJobStatus.PENDING)
            .order_by(SyncJob.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )

        return result.scalar_one_or_none()

    async def mark_running(self, job: SyncJob) -> None:
        job.status = SyncJobStatus.RUNNING
        job.attempts += 1
        job.started_at = datetime.now(timezone.utc)
        job.error = None

        await self.session.commit()

    async def mark_completed(
        self,
        job: SyncJob,
        *,
        new_matches_saved: int,
    ) -> None:
        job.status = SyncJobStatus.COMPLETED
        job.new_matches_saved = new_matches_saved
        job.finished_at = datetime.now(timezone.utc)
        job.error = None

        await self.session.commit()

    async def mark_failed(
        self,
        job: SyncJob,
        *,
        error: str,
    ) -> None:
        job.status = SyncJobStatus.FAILED
        job.finished_at = datetime.now(timezone.utc)
        job.error = error

        await self.session.commit()
