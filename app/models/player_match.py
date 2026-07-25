from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.player import Player
    from app.models.match import Match


class PlayerMatch(Base):
    __tablename__ = "player_matches"

    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "match_id",
            name="uq_player_matches_player_match",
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

    match_id: Mapped[int] = mapped_column(
        ForeignKey(
            "matches.id",
            ondelete="CASCADE"
        ),
        nullable=False,
    )

    champion_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    kills: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    deaths: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    assists: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    win: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    team_position: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
    )

    player: Mapped["Player"] = relationship(
        back_populates="player_matches",
    )

    match: Mapped["Match"] = relationship(
        back_populates="player_matches",
    )
