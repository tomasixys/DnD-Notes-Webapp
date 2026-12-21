from typing import TYPE_CHECKING

from sqlmodel import Field, SQLModel, Relationship

from .revision import MutableAggregate

if TYPE_CHECKING:
    from .episode import Episode


class RollHistory(MutableAggregate, SQLModel, table=True):
    """Keep a player's revision even after they clear their last roll."""

    __tablename__ = "roll_history"

    session_id: int = Field(
        primary_key=True, foreign_key="sessionnote.id", ondelete="CASCADE"
    )
    user_id: int = Field(
        primary_key=True, foreign_key="app_user.id", ondelete="CASCADE"
    )


class RollEntry(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)

    episode: "Episode" = Relationship(back_populates="rolls")
    session_id: int = Field(
        foreign_key="sessionnote.id",
        ondelete="CASCADE",
    )
    user_id: int | None = Field(
        default=None,
        foreign_key="app_user.id",
        ondelete="SET NULL",
        index=True,
    )

    roll: int
