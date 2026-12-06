"""Refresh and age out cached YouTube API Data.

Channel metadata is refreshed through YouTube Data API v3 at a 20-day cadence,
leaving a safety margin before the 30-day refresh-or-delete limit. Cached chat
identity records are refreshed by subsequent live-chat observations and are
removed when they have not been observed for 30 days.
"""
import logging
import os
from datetime import datetime, timedelta

from chat.models import ChatConnection, ChatIdentity, ChatResumeCursor, YouTubeDataLifecycle
from chat.security import decrypt_token, encrypt_token
from database.models import User
from database.session import SessionLocal

logger = logging.getLogger(__name__)

YOUTUBE_DATA_MAX_AGE = timedelta(days=30)
YOUTUBE_REFRESH_INTERVAL = timedelta(days=20)


def _refresh_channel_metadata(db, connection, lifecycle, now):
    """Refresh the connected channel's stored metadata using the authorized API."""
    from google.auth.transport.requests import Request as GoogleRequest
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    access_token = decrypt_token(connection.access_token)
    refresh_token = decrypt_token(connection.refresh_token)
    if not access_token:
        raise RuntimeError("YouTube access token is unavailable")

    credentials = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        expiry=connection.expires_at,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.getenv("GOOGLE_CLIENT_ID"),
        client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
        scopes=["https://www.googleapis.com/auth/youtube.force-ssl"],
    )
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(GoogleRequest())

    youtube = build(
        "youtube", "v3", credentials=credentials, cache_discovery=False
    )
    response = youtube.channels().list(part="snippet", mine=True).execute()
    items = response.get("items", [])

    user = db.query(User).filter(User.id == connection.user_id).first()
    if user is None:
        return False

    if items:
        channel = items[0]
        snippet = channel.get("snippet", {})
        user.youtube_channel_id = channel.get("id")
        user.youtube_channel_name = snippet.get("title")
        user.youtube_channel_handle = snippet.get("customUrl")
        user.youtube_thumbnail = (
            snippet.get("thumbnails", {}).get("high", {}).get("url")
        )
        connection.platform_user_id = channel.get("id") or connection.platform_user_id
        connection.platform_display_name = snippet.get("title") or connection.platform_display_name
    else:
        # A successful API response with no owned channel means these cached
        # channel details are no longer current.
        user.youtube_channel_id = None
        user.youtube_channel_name = None
        user.youtube_channel_handle = None
        user.youtube_thumbnail = None

    if credentials.token:
        connection.access_token = encrypt_token(credentials.token)
    if credentials.refresh_token:
        connection.refresh_token = encrypt_token(credentials.refresh_token)
    connection.expires_at = credentials.expiry
    lifecycle.last_refreshed_at = now
    db.commit()
    return True


def run_youtube_data_lifecycle(now=None):
    """Run one refresh/prune pass; safe to invoke at startup and once daily."""
    now = now or datetime.utcnow()
    cutoff = now - YOUTUBE_DATA_MAX_AGE
    refresh_before = now - YOUTUBE_REFRESH_INTERVAL
    db = SessionLocal()
    summary = {"refreshed": 0, "refresh_failed": 0, "identities_deleted": 0, "cursors_deleted": 0}

    try:
        # ChatIdentity rows are refreshed whenever that platform identity is
        # observed again in live chat. Remove YouTube records not seen in 30d.
        summary["identities_deleted"] = (
            db.query(ChatIdentity)
            .filter(
                ChatIdentity.platform == "youtube",
                ChatIdentity.updated_at < cutoff,
            )
            .delete(synchronize_session=False)
        )
        summary["cursors_deleted"] = (
            db.query(ChatResumeCursor)
            .filter(ChatResumeCursor.updated_at < cutoff)
            .delete(synchronize_session=False)
        )
        db.commit()

        connections = db.query(ChatConnection).filter_by(platform="youtube").all()
        connections_by_user = {row.user_id: row for row in connections}
        lifecycle_rows = {
            row.user_id: row for row in db.query(YouTubeDataLifecycle).all()
        }

        # Legacy channel metadata without a lifecycle record has no provable
        # refresh date. Clear it rather than silently retaining it indefinitely.
        tracked_user_ids = set(lifecycle_rows)
        untracked_users = (
            db.query(User)
            .filter(User.youtube_channel_id.isnot(None))
            .all()
        )
        for user in untracked_users:
            if user.id not in tracked_user_ids and user.id not in connections_by_user:
                user.youtube_channel_id = None
                user.youtube_channel_name = None
                user.youtube_channel_handle = None
                user.youtube_thumbnail = None

        # A Google login can retrieve channel metadata without enabling the
        # separate chat connection. That metadata cannot be refreshed later
        # because login tokens are not persisted, so delete it at 30 days.
        for user_id, lifecycle in lifecycle_rows.items():
            if user_id in connections_by_user:
                continue
            if (
                lifecycle.last_refreshed_at is None
                or lifecycle.last_refreshed_at <= cutoff
            ):
                user = db.query(User).filter(User.id == user_id).first()
                if user is not None:
                    user.youtube_channel_id = None
                    user.youtube_channel_name = None
                    user.youtube_channel_handle = None
                    user.youtube_thumbnail = None
                db.delete(lifecycle)

        db.commit()

        # Chat-connected accounts can refresh their owned-channel metadata
        # every 20 days using the saved, encrypted OAuth credentials.
        for connection in connections:
            lifecycle = db.query(YouTubeDataLifecycle).filter_by(
                user_id=connection.user_id
            ).first()
            if lifecycle is None:
                lifecycle = YouTubeDataLifecycle(
                    user_id=connection.user_id, last_refreshed_at=None
                )
                db.add(lifecycle)
                db.flush()

            due = (
                lifecycle.last_refreshed_at is None
                or lifecycle.last_refreshed_at <= refresh_before
            )
            if not due:
                continue

            try:
                if _refresh_channel_metadata(db, connection, lifecycle, now):
                    summary["refreshed"] += 1
            except Exception:
                db.rollback()
                summary["refresh_failed"] += 1
                logger.exception(
                    "YouTube API data refresh failed for connected user %s",
                    connection.user_id,
                )
                # A missing refresh timestamp means this pre-existing cache
                # has no provable successful refresh date. Clear only cached
                # YouTube-derived channel metadata; keep OAuth connection
                # credentials intact for the separate revocation workflow.
                lifecycle = db.query(YouTubeDataLifecycle).filter_by(
                    user_id=connection.user_id
                ).first()
                if lifecycle is None:
                    lifecycle = YouTubeDataLifecycle(
                        user_id=connection.user_id, last_refreshed_at=None
                    )
                    db.add(lifecycle)
                if lifecycle.last_refreshed_at is None or lifecycle.last_refreshed_at <= cutoff:
                    user = db.query(User).filter(User.id == connection.user_id).first()
                    if user is not None:
                        user.youtube_channel_id = None
                        user.youtube_channel_name = None
                        user.youtube_channel_handle = None
                        user.youtube_thumbnail = None
                    db.query(ChatIdentity).filter_by(
                        user_id=connection.user_id, platform="youtube"
                    ).delete(synchronize_session=False)
                    db.query(ChatResumeCursor).filter_by(
                        user_id=connection.user_id
                    ).delete(synchronize_session=False)
                    db.commit()

        return summary
    finally:
        db.close()
