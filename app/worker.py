import asyncio
import logging

from app.clients.riot import RiotApiError, RiotClient
from app.db.session import AsyncSessionLocal
from app.repositories.sync_job import SyncJobRepository
from app.services.player_sync import PlayerSyncService


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 2


async def process_next_job(riot_client: RiotClient) -> bool:
    async with AsyncSessionLocal() as session:
        repo = SyncJobRepository(session)

        job = await repo.get_next_pending()

        if job is None:
            return False

        logger.info(
            "Starting sync job id=%s player=%s#%s queue_id=%s",
            job.id,
            job.game_name,
            job.tag_line,
            job.queue_id,
        )

        await repo.mark_running(job)

        try:
            service = PlayerSyncService(
                session=session,
                riot_client=riot_client,
            )

            result = await service.refresh_player(
                game_name=job.game_name,
                tag_line=job.tag_line,
                queue_id=job.queue_id,
                match_count=job.match_count,
            )

            await repo.mark_completed(
                job,
                new_matches_saved=result.new_matches_saved,
            )

            logger.info(
                "Completed sync job id=%s new_matches_saved=%s",
                job.id,
                result.new_matches_saved,
            )

        except RiotApiError as exc:
            await session.rollback()

            logger.warning(
                "Riot API error in sync job id=%s: %s",
                job.id,
                exc,
            )

            await repo.mark_failed(
                job,
                error=str(exc),
            )

        except Exception as exc:
            await session.rollback()

            logger.exception(
                "Unexpected error in sync job id=%s",
                job.id,
            )

            await repo.mark_failed(
                job,
                error=f"Unexpected error: {exc}",
            )

        return True


async def run_worker() -> None:
    logger.info("Worker started")

    riot_client = RiotClient()

    try:
        while True:
            job_processed = await process_next_job(riot_client)

            if not job_processed:
                await asyncio.sleep(POLL_INTERVAL_SECONDS)
    finally:
        await riot_client.close()
        logger.info("Worker stopped")


if __name__ == "__main__":
    asyncio.run(run_worker())
