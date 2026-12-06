from datetime import datetime

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

import requests

from auth.google import oauth as google_oauth
from auth.twitch import oauth as twitch_oauth
from auth.nightbot import oauth as nightbot_oauth
from database.models import User, Community
from chat.models import ChatConnection, YouTubeDataLifecycle
from chat.security import encrypt_token
from legal_policy import session_has_current_acceptance, save_acceptance
from database.session import SessionLocal

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.get("/login/google")
async def login_google(request: Request):
    if not session_has_current_acceptance(request):
        return RedirectResponse("/legal/consent?next=/auth/login/google", status_code=303)
    force_consent = bool(request.session.pop("google_force_consent", False))
    redirect_options = {"access_type": "offline"}
    if force_consent:
        redirect_options["prompt"] = "consent"
        login_hint = request.session.pop("google_login_hint", None)
        if login_hint:
            redirect_options["login_hint"] = login_hint
        request.session["google_force_consent_attempted"] = True
    else:
        request.session.pop("google_force_consent_attempted", None)
    return await google_oauth.google.authorize_redirect(
        request,
        request.url_for("auth_callback"),
        **redirect_options,
    )


@router.get("/login/twitch")
async def login_twitch(request: Request):
    if not session_has_current_acceptance(request):
        return RedirectResponse("/legal/consent?next=/auth/login/twitch", status_code=303)
    return await twitch_oauth.twitch.authorize_redirect(
        request,
        request.url_for("twitch_callback"),
    )

@router.get("/login/nightbot")
async def login_nightbot(request: Request):
    if not session_has_current_acceptance(request):
        return RedirectResponse("/legal/consent?next=/auth/login/nightbot", status_code=303)
    redirect_uri = str(request.url_for("nightbot_callback"))

    return await nightbot_oauth.nightbot.authorize_redirect(
        request,
        redirect_uri,
    )    


def _save_chat_connection(db: Session, user_id: int, platform: str, token: dict,
                          platform_user_id: str, login: str | None,
                          display_name: str | None) -> bool:
    """Persist encrypted platform chat credentials for the account."""
    row = db.query(ChatConnection).filter_by(user_id=user_id, platform=platform).first()
    refresh_value = token.get("refresh_token")
    # A short-lived access token alone is not enough for a persistent chat
    # listener. Require a new refresh token or preserve the existing one.
    if not refresh_value and not (row and row.refresh_token):
        return False
    try:
        encrypted_access = encrypt_token(token.get("access_token"))
        encrypted_refresh = encrypt_token(refresh_value)
    except RuntimeError:
        return False
    if not encrypted_access:
        return False
    expires_at = (
        datetime.utcfromtimestamp(float(token["expires_at"]))
        if token.get("expires_at") else None
    )
    if row is None:
        row = ChatConnection(user_id=user_id, platform=platform)
        db.add(row)
    row.access_token = encrypted_access
    if encrypted_refresh:
        row.refresh_token = encrypted_refresh
    row.expires_at = expires_at
    row.platform_user_id = str(platform_user_id)
    row.platform_login = login
    row.platform_display_name = display_name
    db.commit()
    return True


@router.get("/twitch/callback", name="twitch_callback")
async def twitch_callback(request: Request):
    if not session_has_current_acceptance(request):
        return RedirectResponse("/legal/consent", status_code=303)
    token = await twitch_oauth.twitch.authorize_access_token(request)

    response = await twitch_oauth.twitch.get(
        "users",
        token=token,
        headers={
            "Client-ID": twitch_oauth.twitch.client_id,
        },
    )

    user = response.json()["data"][0]

    db: Session = SessionLocal()

    existing_user = (
        db.query(User)
        .filter(User.twitch_user_id == user["id"])
        .first()
    )

    if existing_user is None:
        existing_user = (
            db.query(User)
            .filter(User.email == user["email"])
            .first()
        )

    if existing_user is None:
        existing_user = User(
            email=user["email"],
            display_name=user["display_name"],
            avatar_url=user["profile_image_url"],
            twitch_user_id=user["id"],
            twitch_login=user["login"],
            twitch_display_name=user["display_name"],
            twitch_avatar=user["profile_image_url"],
        )
        db.add(existing_user)
    else:
        existing_user.email = user["email"]
        existing_user.display_name = user["display_name"]
        existing_user.avatar_url = user["profile_image_url"]

        existing_user.twitch_user_id = user["id"]
        existing_user.twitch_login = user["login"]
        existing_user.twitch_display_name = user["display_name"]
        existing_user.twitch_avatar = user["profile_image_url"]

    db.commit()
    db.refresh(existing_user)
    save_acceptance(db, existing_user.id, request)
    db.commit()

    community = (
        db.query(Community)
        .filter(Community.owner_user_id == existing_user.id)
        .first()
    )

    if community is None:
        community = Community(
            owner_user_id=existing_user.id,
            name=(
                existing_user.youtube_channel_name
                or existing_user.display_name
                or "My Community"
            ),
        )

        db.add(community)
        db.commit()
        db.refresh(community)

    request.session["user_id"] = existing_user.id
    request.session["community_id"] = community.id

    chat_intent = request.session.pop("chat_connect_platform", None)
    chat_saved = True
    if chat_intent == "twitch":
        chat_saved = _save_chat_connection(
            db, existing_user.id, "twitch", token, user["id"],
            user.get("login"), user.get("display_name")
        )
    db.close()

    if chat_intent == "twitch":
        return RedirectResponse(
            url="/chat?connected=twitch" if chat_saved else "/chat?error=chat_encryption",
            status_code=303,
        )
    return RedirectResponse(url="/dashboard")

@router.get("/nightbot/callback", name="nightbot_callback")
async def nightbot_callback(request: Request):
    if not session_has_current_acceptance(request):
        return RedirectResponse("/legal/consent", status_code=303)
    token = await nightbot_oauth.nightbot.authorize_access_token(request)

    response = await nightbot_oauth.nightbot.get(
        "https://api.nightbot.tv/1/channel",
        token=token,
    )

    channel = response.json()["channel"]

    db: Session = SessionLocal()

    signed_in_user_id = request.session.get("user_id")
    linked_owner = (
        db.query(User)
        .filter(User.nightbot_user_id == channel["_id"])
        .first()
    )

    if signed_in_user_id:
        existing_user = db.query(User).filter(User.id == int(signed_in_user_id)).first()
        if existing_user is None:
            db.close()
            request.session.clear()
            return RedirectResponse("/", status_code=303)
        if linked_owner is not None and linked_owner.id != existing_user.id:
            db.close()
            return RedirectResponse("/?nightbot_error=already_linked", status_code=303)
    else:
        existing_user = linked_owner
        if existing_user is None:
            existing_user = (
                db.query(User)
                .filter(User.youtube_channel_id == channel["providerId"])
                .first()
            )

    if existing_user is None:
        db.close()
        return RedirectResponse("/", status_code=303)

    existing_user.nightbot_user_id = channel["_id"]
    existing_user.nightbot_provider = channel["provider"]
    existing_user.nightbot_provider_id = channel["providerId"]
    existing_user.nightbot_bot_id = channel["botId"]
    existing_user.nightbot_channel_name = channel["name"]
    existing_user.nightbot_display_name = channel["displayName"]
    existing_user.nightbot_avatar = channel["avatar"]

    existing_user.nightbot_access_token = encrypt_token(token.get("access_token"))
    existing_user.nightbot_refresh_token = encrypt_token(token.get("refresh_token"))

    db.commit()
    save_acceptance(db, existing_user.id, request)
    db.commit()

    request.session["user_id"] = existing_user.id

    community = (
        db.query(Community)
        .filter(Community.owner_user_id == existing_user.id)
        .first()
    )

    if community:
        request.session["community_id"] = community.id

    db.close()

    return RedirectResponse(url="/dashboard")

@router.get("/callback/google", name="auth_callback")
async def auth_callback(request: Request):
    if not session_has_current_acceptance(request):
        return RedirectResponse("/legal/consent", status_code=303)

    chat_intent = request.session.pop("chat_connect_platform", None)
    token = await google_oauth.google.authorize_access_token(request)
    user = token.get("userinfo")
    if not user:
        return RedirectResponse("/?login_error=google_profile", status_code=303)

    # A Google-backed LlamaQueue account requires YouTube authorization because
    # the queue workflow depends on reading the connected channel's live chat.
    # Do not create an authenticated session without a valid channel identity.
    access_token = token.get("access_token")
    if not access_token:
        error_url = "/chat?error=youtube_authorization" if chat_intent == "youtube" else "/?login_error=youtube_authorization"
        return RedirectResponse(error_url, status_code=303)

    try:
        response = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        response.raise_for_status()
        items = response.json().get("items", [])
        if not items:
            error_url = "/chat?error=youtube_channel_missing" if chat_intent == "youtube" else "/?login_error=youtube_channel_missing"
            return RedirectResponse(error_url, status_code=303)
        channel = items[0]
        snippet = channel.get("snippet", {})
        youtube_channel_id = channel.get("id")
        youtube_channel_name = snippet.get("title")
        youtube_channel_handle = snippet.get("customUrl")
        youtube_thumbnail = snippet.get("thumbnails", {}).get("high", {}).get("url")
        if not youtube_channel_id:
            error_url = "/chat?error=youtube_channel_missing" if chat_intent == "youtube" else "/?login_error=youtube_channel_missing"
            return RedirectResponse(error_url, status_code=303)
    except requests.RequestException:
        error_url = "/chat?error=youtube_lookup" if chat_intent == "youtube" else "/?login_error=youtube_lookup"
        return RedirectResponse(error_url, status_code=303)

    db: Session = SessionLocal()
    chat_saved = False
    try:
        existing_user = db.query(User).filter(User.google_user_id == user["sub"]).first()
        if existing_user is None:
            existing_user = db.query(User).filter(User.email == user["email"]).first()
        if existing_user is None:
            existing_user = User(
                email=user["email"], display_name=user.get("name") or user["email"],
                avatar_url=user.get("picture"), google_user_id=user["sub"],
            )
            db.add(existing_user)

        existing_user.email = user["email"]
        existing_user.display_name = user.get("name") or existing_user.display_name
        existing_user.avatar_url = user.get("picture") or existing_user.avatar_url
        existing_user.google_user_id = user["sub"]
        existing_user.youtube_channel_id = youtube_channel_id
        existing_user.youtube_channel_name = youtube_channel_name
        existing_user.youtube_channel_handle = youtube_channel_handle
        existing_user.youtube_thumbnail = youtube_thumbnail

        db.commit()
        db.refresh(existing_user)

        lifecycle = db.query(YouTubeDataLifecycle).filter_by(user_id=existing_user.id).first()
        if lifecycle is None:
            lifecycle = YouTubeDataLifecycle(user_id=existing_user.id)
            db.add(lifecycle)
        lifecycle.last_refreshed_at = datetime.utcnow()
        db.commit()

        save_acceptance(db, existing_user.id, request)
        db.commit()

        community = db.query(Community).filter(Community.owner_user_id == existing_user.id).first()
        if community is None:
            community = Community(
                owner_user_id=existing_user.id,
                name=youtube_channel_name or existing_user.display_name or "My Community",
            )
            db.add(community)
            db.commit()
            db.refresh(community)

        # Save the required YouTube grant for every Google-based login. A
        # persistent chat listener needs a refresh token, not just a short-lived
        # access token. Existing encrypted refresh tokens are retained when
        # Google omits them on subsequent authorizations.
        existing_connection = db.query(ChatConnection).filter_by(
            user_id=existing_user.id, platform="youtube"
        ).first()
        has_refresh_token = bool(
            token.get("refresh_token")
            or (existing_connection and existing_connection.refresh_token)
        )
        if not has_refresh_token:
            if chat_intent == "youtube":
                return RedirectResponse("/chat?error=youtube_refresh_token", status_code=303)
            if not request.session.get("google_force_consent_attempted"):
                request.session["google_force_consent"] = True
                request.session["google_login_hint"] = user.get("email")
                return RedirectResponse("/auth/login/google", status_code=303)
            request.session.pop("google_force_consent_attempted", None)
            request.session.pop("google_login_hint", None)
            return RedirectResponse("/?login_error=youtube_refresh_token", status_code=303)

        chat_saved = _save_chat_connection(
            db, existing_user.id, "youtube", token, youtube_channel_id,
            youtube_channel_handle, youtube_channel_name or "YouTube channel",
        )
        if chat_saved:
            request.session.pop("google_force_consent_attempted", None)
            request.session.pop("google_login_hint", None)
            request.session["user_id"] = existing_user.id
            request.session["community_id"] = community.id
        else:
            request.session.pop("user_id", None)
            request.session.pop("community_id", None)
            request.session.pop("google_force_consent_attempted", None)
            request.session.pop("google_login_hint", None)
    finally:
        db.close()

    if not chat_saved:
        error_url = "/chat?error=chat_encryption" if chat_intent == "youtube" else "/?login_error=youtube_token_storage"
        return RedirectResponse(error_url, status_code=303)
    if chat_intent == "youtube":
        return RedirectResponse(url="/chat?connected=youtube", status_code=303)
    return RedirectResponse(url="/dashboard")


@router.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/")