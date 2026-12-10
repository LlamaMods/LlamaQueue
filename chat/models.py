from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Mapped, mapped_column

from database.session import Base


class ChatConnection(Base):
    """Chat-only OAuth credentials; existing login credentials are untouched."""
    __tablename__ = "chat_connections"
    __table_args__ = (UniqueConstraint("user_id", "platform", name="uq_chat_user_platform"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    platform_user_id: Mapped[str] = mapped_column(String(255), nullable=False)
    platform_login: Mapped[str | None] = mapped_column(String(255), nullable=True)
    platform_display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ChatOverlayToken(Base):
    __tablename__ = "chat_overlay_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    # Encrypted bearer secret; token_hash provides indexed lookup without
    # storing the usable secret in plaintext.
    token: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ChatAppearance(Base):
    """Per-user unified chat and OBS appearance preferences."""
    __tablename__ = "chat_appearance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    settings_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ChatIdentity(Base):
    """Verified platform identity and current membership data observed from live chat."""
    __tablename__ = "chat_identities"
    __table_args__ = (
        UniqueConstraint("user_id", "platform", "platform_user_id", name="uq_chat_identity_platform_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    platform_user_id: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_member: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    subscription_key: Mapped[str | None] = mapped_column(String(40), nullable=True)
    tenure_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tier_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AppearancePreset(Base):
    """Three saved website appearance presets per creator."""
    __tablename__ = "appearance_presets"
    __table_args__ = (UniqueConstraint("user_id", "slot", name="uq_appearance_preset_user_slot"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    slot: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    settings_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ChatResumeCursor(Base):
    """Durable YouTube Live Chat stream cursor for interruption recovery."""
    __tablename__ = "chat_resume_cursors"
    __table_args__ = (
        UniqueConstraint("user_id", "live_chat_id", name="uq_chat_resume_user_live_chat"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    live_chat_id: Mapped[str] = mapped_column(String(255), nullable=False)
    page_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class YouTubeDataLifecycle(Base):
    """Tracks the last successful YouTube API refresh for channel metadata."""
    __tablename__ = "youtube_data_lifecycle"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    last_refreshed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)



class ChatMessageDailyCount(Base):
    """Daily aggregate message totals; stores counts, never message content."""
    __tablename__ = "chat_message_daily_counts"
    __table_args__ = (UniqueConstraint("user_id", "platform", "day", name="uq_chat_message_daily_platform"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(24), nullable=False)
    day: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

def increment_chat_message_daily_count(db, user_id: int, platform: str):
    """Atomically increment one per-account daily platform aggregate.

    Only counts are stored; message text and user identity are never persisted here.
    The application database is SQLite, so use its ON CONFLICT upsert to avoid
    lost increments when Twitch and YouTube workers write concurrently.
    """
    day = datetime.now(timezone.utc).date().isoformat()
    statement = sqlite_insert(ChatMessageDailyCount).values(
        user_id=user_id, platform=platform, day=day, count=1
    )
    statement = statement.on_conflict_do_update(
        index_elements=["user_id", "platform", "day"],
        set_={"count": ChatMessageDailyCount.count + 1},
    )
    db.execute(statement)
