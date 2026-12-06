# Google / YouTube Review Readiness Changes

This patch keeps LlamaQueue as an authenticated queue and livestream-management application. The public homepage is informational; it does not expose a creator's dashboard, queue, connected accounts, or chat.

## Changes in this build

- `/` is now a public product homepage describing queue management, Omni chat, creator tools, Twitch/YouTube integrations, and account-based access.
- `/privacy`, `/terms`, and `/data-deletion` remain publicly accessible.
- The former dashboard is now `/dashboard`; private application routes require an authenticated account and current policy acceptance. Public interactive API documentation and OpenAPI schema endpoints are disabled.
- Google sign-in requests `openid email profile` and `https://www.googleapis.com/auth/youtube.force-ssl` together. YouTube authorization is required for Google-backed LlamaQueue access because the queue workflow depends on reading the connected channel's live chat.
- Every Google sign-in requests offline access, verifies the authorized YouTube channel, refreshes its channel metadata, and saves encrypted access/refresh credentials. If Google does not return a refresh token and no saved refresh token exists, the flow retries once with explicit consent before refusing to establish a session. A Google session is not established if channel lookup or a durable refresh-capable credential cannot be stored.
- Nightbot can be linked to the currently signed-in LlamaQueue account. Nightbot queue requests resolve the linked Nightbot provider identity for either YouTube or Twitch, so Nightbot linking no longer depends on YouTube API channel metadata being fetched during Google sign-in.
- YouTube messages and in-memory live-chat identifiers are age-pruned at 30 days; the memory cleanup task runs every five minutes. Incoming YouTube messages with missing or expired timestamps are not retained.
- The legacy `services/youtube_service.py` pickle-based credential implementation remains in the archive unchanged from the prior baseline; it is not imported by the active application paths identified in this review. The active YouTube chat path uses encrypted `ChatConnection` credentials. Retire the legacy module in a separately tested cleanup rather than treating it as an active credential path.
- OBS overlay bearer tokens are encrypted at rest and looked up using a SHA-256 digest. Existing plaintext overlay tokens are migrated lazily when used. Overlay URLs are marked no-store, use a no-referrer policy, and are redacted from Uvicorn's standard access log. Check any separately configured reverse-proxy or hosting request logs for their own URL-redaction settings.
- Production session cookies default to `Secure` and `SameSite=Lax`. `SESSION_HTTPS_ONLY=false` is documented only for local HTTP testing.
- Privacy Policy version advanced to `2026-12-05-v3`, so existing users must review and accept the revised authorization disclosure before using private features.

## Google Cloud Console items still requiring operator action

1. Set the OAuth application's **Application home page** to the deployed public LlamaQueue root URL.
2. Set the public **Privacy Policy** URL to `/privacy` and the **Terms of Service** URL to `/terms` where the console requests it.
3. Verify the domain and add it to the OAuth application's authorized domains.
4. Confirm the existing authorized redirect URIs still include the deployed `/auth/callback/google` URL. Google login and YouTube reauthorization share this callback URI.
5. In OAuth Data Access, declare the scopes the application requests: `openid`, `email`, `profile`, and `https://www.googleapis.com/auth/youtube.force-ssl`. The YouTube scope is part of Google sign-in because it is required for the Google-backed queue workflow.
6. Keep the production deployment on HTTPS and retain a stable `SESSION_SECRET` of at least 32 characters. The default `SESSION_HTTPS_ONLY=true` should remain enabled in production.
7. Prepare a reviewer account with sample queue/chat data and a short end-to-end screencast if requested by Google's verification process. Do not place real user credentials or OAuth tokens in this source archive.

## Suggested acceptance test

- Open `/` in a signed-out browser. Confirm it loads without login and links to Privacy Policy and Terms.
- Open `/dashboard`, `/queue`, `/chat`, `/settings`, and `/statistics` while signed out. Confirm they redirect to the public homepage; API endpoints return an authentication error.
- Sign in with Google. Confirm the consent screen requests the Google identity scopes and YouTube authorization together. Confirm the callback identifies the channel, saves encrypted access and refresh credentials, and only then establishes the LlamaQueue session. If no refresh token is returned for an account without a saved token, confirm the one-time consent retry succeeds.
- Open Unified Chat after Google sign-in. Confirm the saved YouTube connection starts and receives chat. Use Connect/Update permissions only when reauthorization is needed.
- Link Nightbot while signed in and confirm Nightbot queue commands still resolve to the correct LlamaQueue account.
- Confirm YouTube chat messages age out of the in-memory buffer and that disconnect/revocation/account deletion still clear the account's YouTube data.
- Open and rotate an OBS overlay URL. Confirm the old URL stops working, the new URL works, and access logs redact the bearer token.
- Confirm Privacy Policy version `2026-12-05-v3` and Terms version `2026-12-05-v2` are presented for acceptance.

## Validation performed on this source archive

- ZIP integrity verified before editing.
- Python syntax/AST validation passed for all 41 Python files.
- Jinja parsing passed for all 17 templates.
- Homepage rendering checked for signed-out and signed-in states.
- JavaScript syntax checks passed for all static JavaScript files.
- SQLite overlay-token schema migration and Fernet encryption length were tested independently.
- Full application import / live integration tests could not be run in this environment because `Authlib` is not installed in the execution environment. It is present in `requirements.txt`; install the declared dependencies before local runtime testing.

This is a source-code readiness patch, not a Google approval or a production deployment. Google Cloud Console configuration and live production verification remain necessary.
