from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Text, Integer, String, DateTime, func, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.player_match import PlayerMatch
    from app.models.ranked_entry import RankedEntry


class Player(Base):
    __tablename__ = "players"

    __table_args__ = (
        Index("ix_players_game_name_tag_line", "game_name", "tag_line"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    puuid: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        index=True,
        nullable=False,
    )

    game_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    tag_line: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    summoner_level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    profile_icon_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    ranked_entries: Mapped[list["RankedEntry"]] = relationship(
        back_populates="player",
        cascade="all, delete-orphan",
    )

    player_matches: Mapped[list["PlayerMatch"]] = relationship(
        back_populates="player",
        cascade="all, delete-orphan",
    )
