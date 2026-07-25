from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, Integer, String, Text, func, text, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SyncJobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class SyncJob(Base):
    __tablename__ = "sync_jobs"

    __table_args__ = (
        Index(
            "uq_sync_jobs_active_player_queue",
            "game_name",
            "tag_line",
            "queue_id",
            unique=True,
            postgresql_where=text(
                "status IN ('pending', 'running')"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    game_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    tag_line: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    queue_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=420,
    )

    match_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=20,
    )

    status: Mapped[SyncJobStatus] = mapped_column(
        Enum(
            SyncJobStatus,
            name="sync_job_status",
            values_callable=lambda enum_class: [
                item.value for item in enum_class
            ],
        ),
        nullable=False,
        default=SyncJobStatus.PENDING,
        index=True,
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    new_matches_saved: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
