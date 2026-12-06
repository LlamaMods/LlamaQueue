# Google Authorization and YouTube Retention Correction

This correction is based on `LlamaQueue-Connected-Account-Chat-Sending-Fix (14).zip` and cross-referenced against the user's yesterday baseline, `LlamaQueue-Connected-Account-Chat-Sending-Fix (6).zip`.

## Product behavior restored

- Google sign-in requests `openid`, `email`, `profile`, and `youtube.force-ssl` together.
- The application uses one Google OAuth client for sign-in and YouTube reauthorization; there is no identity-only Google client that bypasses YouTube authorization.
- The Google callback verifies the authorized YouTube channel, retrieves its channel metadata, and saves encrypted YouTube chat credentials before establishing the Google-backed LlamaQueue session.
- A Google-backed session is not established if the YouTube channel cannot be identified or a durable refresh-capable credential cannot be stored.
- Google OAuth requests offline access. If Google omits a refresh token and the account has no previously saved refresh token, the flow retries once with explicit consent. Existing encrypted refresh tokens are preserved when Google omits a replacement token.
- Twitch sign-in remains on its own Twitch OAuth flow.

## Retention correction

The global in-memory YouTube cleanup now iterates over the union of account IDs present in:

- message buffers;
- YouTube live-chat identifiers;
- live-chat identifier timestamps; and
- blocked-video lookup state.

Expired or unknown-age identifiers and associated lookup state are removed even when an account has no message buffer. Expired YouTube messages are removed while Twitch messages remain untouched. The existing five-minute cleanup loop is unchanged.

## User-facing disclosures

- The public homepage explains that Google sign-in includes YouTube authorization because the Google-backed queue workflow reads the connected channel's live chat.
- The consent page, Privacy Policy, and Terms describe the same behavior.
- Privacy Policy version: `2026-12-05-v3`.
- Terms version: `2026-12-05-v2`.
- Existing users must accept the revised versions before using protected features.

## Deliberately preserved

This correction does not change the queue implementation, creator-controlled manual ordering, Twitch chat behavior, per-account YouTube worker isolation, OBS token protection/rotation, dashboard authentication, or the public homepage/private-workspace separation. The legacy `services/youtube_service.py` file remains unchanged from the prior baseline and is not imported by the active application paths identified during this review; it is left for a separately tested cleanup.

## Validation performed

- 41 Python files parsed and compiled.
- 17 Jinja templates parsed.
- JavaScript syntax checks passed.
- OAuth registration checked with a stubbed Authlib interface: one Google client and the required YouTube scope.
- OAuth route wiring checked for offline access, one-time consent retry, channel lookup, and encrypted credential persistence.
- YouTube retention method exercised against expired messages, fresh messages, Twitch messages, orphan identifiers, missing timestamps, and orphan blocked-video state.
- Privacy/Terms version constants match the public page headers.
- No stale dual-Google-client or optional-YouTube-login references remain.
- ZIP integrity verified after packaging.

Full application startup and live Google OAuth/YouTube API testing still require the project's installed dependencies and configured Google Cloud project. This source package is not a Google approval or a production deployment.
