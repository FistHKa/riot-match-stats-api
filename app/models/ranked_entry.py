from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.player import Player


class RankedEntry(Base):
    __tablename__ = "ranked_entries"

    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "queue_type",
            name="uq_ranked_entries_player_queue"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    player_id: Mapped[int] = mapped_column(
        ForeignKey(
            "players.id",
            ondelete="CASCADE"
        ),
        nullable=False,
    )

    queue_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    tier: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    rank: Mapped[str] = mapped_column(
        String(10),
        nullable=False
    )

    league_points: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    wins: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    losses: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    player: Mapped["Player"] = relationship(
        back_populates="ranked_entries",
    )
