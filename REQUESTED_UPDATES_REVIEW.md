# LlamaQueue — requested updates review

This patch is based on the uploaded `LlamaQueue-Connected-Account-Chat-Sending-Fix (2).zip`.

## Included
- YouTube offline detection now checks the channel's public `/live` page, not `liveBroadcasts.list`.
- The quota-metered broadcast lookup is only attempted after a public live page indicates a live broadcast, and is suppressed for that live video after a failed lookup (including quota exhaustion).
- A known live chat ID and `nextPageToken` are reused after transient stream disconnects. A changed video ID resets the old chat ID and cursor.
- YouTube StreamList workers are isolated per LlamaQueue account. Matching YouTube channel IDs do not share message streams or identity caches between accounts.
- YouTube quota/discovery and stream errors are handled without immediately terminating the worker.
- Backend and browser retain up to 300 chat messages for scrollback. The destructive 30-message DOM cap and adjustable Max messages control are removed.
- Creator-mention automatic pins track the message IDs that triggered them. When the triggering message expires from the 300-message retained history, an automatic-only pin is removed. Manual pins remain; their temporary mention highlight is cleared.
- Twitch chat-notification event fallback labels are made readable and event details/actor extraction are expanded.

## Not included / limitations
- YouTube emote graphics are not implemented. The current `chat/youtube_stream_pb.py` message model exposes text-message details but no parsed custom-emoji/emote segment field. This remains an optional investigation rather than a guessed implementation.
- Public YouTube `/live` page parsing is not an official API contract. YouTube may change its page markup or block requests. A page/network failure is treated as unknown, not offline.
- YouTube workers are account-scoped. Multiple application processes may each run a worker for an account if the app is deployed with multiple processes; deployment should continue to use a single coordinated worker process or add distributed ownership before scaling horizontally.
- This ZIP is not deployed. Render testing is required for live detection, StreamList reconnect/resume, and independent accounts connected to the same YouTube channel.

## Validation performed
- Python source compilation passed.
- `node --check` passed for `static/js/chat.js`.
- No live YouTube/Twitch credentials or Render deployment were available for integration testing.


## YouTube manual backup connect button

The YouTube connection card now includes a **Backup connect** button for an already-linked YouTube account. It queues exactly one explicit `liveBroadcasts.list` discovery attempt for that channel. It does not start a repeating API poll. Automatic public `/live` detection remains active before and after the manual check. If the API quota is exhausted or no live chat is found, the worker stays alive and reports the outcome instead of terminating.

Deployment note: Render is the live deployment target/branch for this project. This patch is intended for that live codebase; it is not a separate staging-only implementation.


## YouTube account-isolation and disconnect cleanup fix
- YouTube workers now run per LlamaQueue user, not per channel ID. Each worker uses only that account's Google OAuth credentials.
- YouTube messages, identity records, status updates, tombstones, and manual backup-connect requests are scoped to the authorizing LlamaQueue account. Matching channel IDs do not create cross-account fan-out.
- Disconnect and Google authorization revocation cancel only that account's YouTube worker, remove its in-memory YouTube messages, clear its live-chat state, and notify its connected dashboard/OBS clients to remove displayed YouTube messages. Twitch history is preserved.
- The Google connect route now uses the configured Google OpenID and `youtube.force-ssl` scopes from `auth/google.py`; it no longer sends Twitch permission names to Google.


## Live viewer counts
- Added separate Twitch and YouTube viewer labels to the existing platform cards. Counts are sent over the existing chat WebSocket and cached in its snapshot; browsers do not make platform API requests.
- Twitch uses Helix `GET /helix/streams` once per minute from the existing Twitch worker. This is Twitch API traffic and does not consume YouTube Data API quota.
- YouTube uses `videos.list(part="liveStreamingDetails")` once every five minutes while a live video ID is known. The method costs 1 YouTube Data API quota unit per request, so the added cost is approximately 12 units per live hour per channel per application process. No viewer-statistics requests are made while the channel is offline.
- YouTube polling runs inside each account's own worker, not once per browser. This avoids sharing one account's authorized YouTube Data with other LlamaQueue accounts connected to the same channel.
- If YouTube does not expose `concurrentViewers` (for example, hidden/unavailable counts), the UI displays a dash rather than inventing zero. Offline platforms display `Viewers: Offline`.
- The viewer-count task is cancelled when the YouTube worker detects the broadcast has ended or when the worker is stopped. Transient statistics request failures preserve the last good count and do not affect chat.


## Omni live-session message cleanup
- YouTube chat messages are transient Omni display data, not an archive. When the authorized YouTube Live API confirms that the channel is offline, the account's YouTube messages are removed from in-memory history and connected dashboard/OBS clients are told to clear them.
- Cleanup runs once per offline period; a confirmed new live session starts a fresh retention window. API/network uncertainty does not trigger deletion because it is not proof that the broadcast ended.


## Overlay URL revocation and account-deletion hardening
- Added an authenticated, same-origin `POST /chat/overlay/rotate` endpoint. It replaces the account's bearer token, returns the new OBS URL, and closes all active overlay WebSocket sessions using the old token.
- The chat page now exposes a confirmation-protected Rotate URL control. The owner must update the OBS Browser Source after rotation.
- Dashboard WebSockets are not closed by overlay rotation; only registered overlay clients are revoked.
- `ChatHub.forget_user()` now independently cancels and awaits every remaining worker task for the account before clearing in-memory state and closing its clients. This is a final safeguard even if a connection row was missing or a worker reference remained.
- Removed the unused legacy membership-priority service and its obsolete notes. The active queue implementation remains creator-controlled FIFO/manual ordering.
- Overlay access remains bearer-link based, not a named per-agent ACL. The owner authorizes recipients by sharing the URL and can revoke all recipients at once by rotating it. This limitation is now stated in the Privacy Policy and Terms.
