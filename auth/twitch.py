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
        "scope": "user:read:email user:read:chat user:write:chat channel:read:subscriptions bits:read "
                  "channel:read:ads channel:read:charity channel:read:goals channel:read:hype_train "
                  "channel:read:polls channel:read:predictions channel:read:redemptions "
                  "moderator:read:followers moderator:read:chatters moderator:read:chat_settings "
                  "moderator:read:moderators moderator:read:vips moderator:read:banned_users "
                  "moderator:read:unban_requests moderator:read:suspicious_users "
                  "moderator:read:shield_mode moderator:read:warnings moderator:read:shoutouts",
        "token_endpoint_auth_method": "client_secret_post",
    },
)