"""Daily validation of stored YouTube refresh-token authorization.

A successful OAuth refresh confirms that the saved Google authorization is still
usable. Google returns invalid_grant for refresh tokens that have been revoked,
expired, or otherwise invalidated. Transient network/provider failures are not
treated as revocation and do not trigger data deletion.
"""
import logging
import os
from datetime import datetime

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from chat.models import ChatConnection, ChatIdentity, ChatResumeCursor, YouTubeDataLifecycle
from chat.security import decrypt_token, encrypt_token
from database.models import User
from database.session import SessionLocal

logger = logging.getLogger(__name__)
YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"


def _is_invalid_grant(error: Exception) -> bool:
    """Only Google's explicit invalid_grant response proves the refresh is unusable."""
    message = str(error).lower()
    return "invalid_grant" in message or "token has been expired or revoked" in message


def _access_token_is_invalid(access_token: str | None) -> bool:
    """Validate legacy access-token-only connections through the official YouTube API."""
    if not access_token:
        return True
    credentials = Credentials(
        token=access_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.getenv("GOOGLE_CLIENT_ID"),
        client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
        scopes=[YOUTUBE_SCOPE],
    )
    youtube = build(
        "youtube", "v3", credentials=credentials, cache_discovery=False
    )
    try:
        youtube.channels().list(part="id", mine=True).execute()
        return False
    except HttpError as exc:
        if getattr(exc.resp, "status", None) == 401:
            return True
        raise


def _delete_revoked_connection(db, connection):
    """Remove YouTube API-derived data and the invalid chat authorization."""
    user_id = connection.user_id
    db.query(ChatIdentity).filter_by(
        user_id=user_id, platform="youtube"
    ).delete(synchronize_session=False)
    db.query(ChatResumeCursor).filter_by(
        user_id=user_id
    ).delete(synchronize_session=False)
    db.query(YouTubeDataLifecycle).filter_by(user_id=user_id).delete(
        synchronize_session=False
    )
    user = db.query(User).filter_by(id=user_id).first()
    if user is not None:
        user.youtube_channel_id = None
        user.youtube_channel_name = None
        user.youtube_channel_handle = None
        user.youtube_thumbnail = None
    channel_id = str(connection.platform_user_id or "")
    db.delete(connection)
    db.commit()
    return {"user_id": user_id, "channel_id": channel_id}


def run_google_revocation_check():
    """Force-refresh each saved YouTube refresh token once per daily monitor pass.

    Successful refreshes rotate the encrypted access token and expiry. Only an
    explicit invalid_grant response removes the connection and associated
    YouTube API Data. Legacy access-token-only connections are checked through
    channels.list; transient failures are retained rather than misclassified.
    """
    db = SessionLocal()
    summary = {
        "checked": 0,
        "refreshed": 0,
        "revoked": [],
        "missing_refresh_token": 0,
        "transient_failures": 0,
    }
    try:
        connections = db.query(ChatConnection).filter_by(platform="youtube").all()
        for connection in connections:
            summary["checked"] += 1
            try:
                refresh_token = decrypt_token(connection.refresh_token)
                access_token = decrypt_token(connection.access_token)
                if not refresh_token:
                    # Legacy connections may have only a short-lived access token.
                    # Validate it directly; once it expires or is revoked, the
                    # connection cannot be renewed and its YouTube API Data is
                    # removed so the user can explicitly reconnect.
                    if _access_token_is_invalid(access_token):
                        current = db.query(ChatConnection).filter_by(
                            id=connection.id, platform="youtube"
                        ).first()
                        if current is not None:
                            revoked = _delete_revoked_connection(db, current)
                            summary["revoked"].append(revoked)
                    else:
                        summary["missing_refresh_token"] += 1
                        logger.warning(
                            "YouTube connection for user %s has no refresh token; "
                            "access token is valid but cannot be proactively renewed",
                            connection.user_id,
                        )
                    continue

                credentials = Credentials(
                    token=access_token,
                    refresh_token=refresh_token,
                    expiry=connection.expires_at,
                    token_uri="https://oauth2.googleapis.com/token",
                    client_id=os.getenv("GOOGLE_CLIENT_ID"),
                    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
                    scopes=[YOUTUBE_SCOPE],
                )
                # Force a refresh even when the access token has not expired.
                # This validates the long-lived grant without consuming YouTube
                # Data API quota.
                credentials.refresh(GoogleRequest())

                connection.access_token = encrypt_token(credentials.token)
                if credentials.refresh_token:
                    connection.refresh_token = encrypt_token(credentials.refresh_token)
                connection.expires_at = credentials.expiry
                connection.updated_at = datetime.utcnow()
                db.commit()
                summary["refreshed"] += 1

            except RefreshError as exc:
                db.rollback()
                if _is_invalid_grant(exc):
                    current = db.query(ChatConnection).filter_by(
                        id=connection.id, platform="youtube"
                    ).first()
                    if current is not None:
                        revoked = _delete_revoked_connection(db, current)
                        summary["revoked"].append(revoked)
                        logger.info(
                            "Removed revoked YouTube authorization for user %s",
                            revoked["user_id"],
                        )
                else:
                    summary["transient_failures"] += 1
                    logger.warning(
                        "Google refresh validation failed temporarily for user %s: %s",
                        connection.user_id, exc,
                    )
            except Exception:
                db.rollback()
                summary["transient_failures"] += 1
                logger.exception(
                    "YouTube authorization validation failed for user %s",
                    connection.user_id,
                )
        return summary
    finally:
        db.close()
