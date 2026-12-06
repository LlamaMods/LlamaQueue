import os

from authlib.integrations.starlette_client import OAuth

oauth = OAuth()

# Google sign-in authorizes the YouTube access required by LlamaQueue's
# Google-backed queue and live-chat workflow. Keep this as one OAuth client
# so the login and chat connection flows request the same required grant.
oauth.register(
    name="google",
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={
        "scope": (
            "openid email profile "
            "https://www.googleapis.com/auth/youtube.force-ssl"
        ),
    },
)
