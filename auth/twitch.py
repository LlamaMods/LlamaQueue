import os

from authlib.integrations.starlette_client import OAuth

oauth = OAuth()

oauth.register(
    name="twitch",
    client_id=os.getenv("TWITCH_CLIENT_ID"),
    client_secret=os.getenv("TWITCH_CLIENT_SECRET"),
    access_token_url="https://id.twitch.tv/oauth2/token",
    authorize_url="https://id.twitch.tv/oauth2/authorize",
    api_base_url="https://api.twitch.tv/helix/",
    client_kwargs={
        "scope": "user:read:email user:read:chat user:write:chat channel:read:subscriptions bits:read channel:moderate moderation:read channel:read:ads channel:read:charity channel:read:goals channel:read:hype_train channel:read:polls channel:read:predictions channel:read:redemptions channel:read:guest_star moderator:read:guest_star moderator:read:followers moderator:read:chatters moderator:read:chat_settings moderator:read:moderators moderator:read:vips moderator:read:banned_users moderator:read:unban_requests moderator:read:suspicious_users moderator:read:shield_mode moderator:read:warnings moderator:read:shoutouts moderator:read:blocked_terms moderator:read:chat_messages moderator:manage:chat_messages moderator:manage:banned_users moderator:manage:unban_requests moderator:manage:blocked_terms moderator:manage:chat_settings moderator:manage:warnings moderator:manage:shield_mode moderator:manage:shoutouts moderator:manage:suspicious_users",
        "token_endpoint_auth_method": "client_secret_post",
    },
)