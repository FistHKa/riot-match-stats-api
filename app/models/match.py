from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, Integer, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.player_match import PlayerMatch


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(primary_key=True)

    match_id: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
    )

    queue_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    game_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    game_duration: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    patch: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    raw_json: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    player_matches: Mapped[list["PlayerMatch"]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
    )
