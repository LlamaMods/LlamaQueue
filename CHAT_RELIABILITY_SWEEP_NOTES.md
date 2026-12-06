# LlamaQueue Chat Reliability Sweep — Patch 1

This patch applies to the **top-level project root** only. The supplied archive also contains a nested `Llama_Queue` duplicate; do not apply these files inside that nested folder.

## Files replaced

- `main.py`
- `chat/runtime.py`
- `chat/models.py` (adds the durable YouTube resume-cursor table)
- `routers/chat.py`
- `static/js/chat.js`
- `static/js/chat-overlay.js`

No queue, registration, template, or Alpha feature files are changed. One additive database table is introduced for YouTube resume cursors; the existing `Base.metadata.create_all()` startup creates it automatically on existing SQLite databases.

## Changes

### Server-owned chat reception
- FastAPI lifespan startup restores Twitch and YouTube workers for every saved `ChatConnection`.
- Worker tasks are supervised. Unexpected worker exits and transient exceptions restart with exponential backoff and jitter, capped at 60 seconds.
- The supervisor reloads saved credentials from the database before restarting a worker.
- Application shutdown cancels and awaits managed chat workers cleanly.
- Disconnecting a platform cancels its supervisor and worker before returning.

### Twitch EventSub
- A new EventSub session must successfully subscribe to the core `channel.chat.message` feed before it is reported connected.
- EventSub subscription HTTP requests use an 8-second timeout so the initial subscription is less likely to exceed Twitch's welcome deadline.
- Application-level keepalive timeout is enforced from the welcome message.
- On `session_reconnect`, LlamaQueue opens the supplied reconnect URL and waits for its welcome before closing the old socket. Frames received from the old socket during handover are buffered and processed before reading the new socket.
- New sessions after an unexpected disconnect subscribe again.
- Revoked/invalid authorization is reported as a reconnect-required status instead of retrying forever.

Official Twitch protocol reference:
https://dev.twitch.tv/docs/eventsub/handling-websocket-events/

### YouTube Live Chat
- The existing `streamList` implementation and `nextPageToken` resume behavior are retained.
- YouTube `nextPageToken` values are now persisted in the new `chat_resume_cursors` database table, keyed by user and live-chat ID.
- On worker restart or server restart, LlamaQueue reloads the saved cursor for that exact live chat instead of starting from scratch. A new broadcast gets its own cursor.
- The cursor is committed only after every item in a response has been handled, avoiding advancing past messages that were not processed. Replayed pages are protected by message-ID deduplication during the active process.
- If YouTube rejects an expired/invalid cursor, LlamaQueue clears that cursor and resumes from the latest stream position instead of retrying the bad token forever.
- Unexpected exceptions now escape the worker to the supervisor rather than silently ending the worker.
- gRPC unauthenticated responses and invalid/revoked refresh grants produce a reconnect-required status.
- Transient stream failures continue to retry while preserving the durable page token.

Official YouTube stream reference:
https://developers.google.com/youtube/v3/live/docs/liveChatMessages/streamList

### Dashboard and OBS clients
- Dashboard WebSocket connection attempts have a 12-second connection deadline. A stuck `CONNECTING` socket is closed and retried.
- OBS now reconnects with exponential backoff, checks heartbeats, and recovers from a server snapshot.
- The OBS WebSocket endpoint now answers `ping` with `pong`.
- Both WebSocket endpoints detach clients in `finally`, including unexpected disconnect paths.

### Message fan-out and duplicate handling
- Message IDs are deduplicated per user/platform (last 10,000 IDs per user).
- Outbound frames are sent to connected clients concurrently, with a 5-second send timeout per client.
- A slow/disconnected client is removed without serially blocking every other client.
- The active-session server history remains an unbounded `deque`; no 30/60/300 server-side cap has been reintroduced.
- Reconnect snapshots send only the most recent configured visible-message count (5–100), preventing a long-running session from sending its entire history to the browser on every reconnect. The full in-memory history remains on the server.

## Verification performed

- Python syntax compilation passed for all changed Python files.
- Node syntax checks passed for both changed JavaScript files.
- SQLAlchemy/SQLite smoke test passed for creating, reading, updating, and separating persisted cursors by live-chat ID.
- Isolated smoke checks passed for:
  - duplicate event suppression;
  - concurrent fan-out to multiple clients;
  - status broadcasts;
  - worker restart after unexpected exit;
  - stopping retry loops for invalid authorization.

These checks do not replace live integration/stress tests with real Twitch and YouTube credentials.

## Important deployment and remaining work

1. **Run one application process / one Uvicorn worker per deployment for now.** This patch supervises workers within one process; it does not yet use a distributed database lease. Multiple app processes would each start the saved platform listeners.
2. The YouTube resume cursor is durable across worker and server restarts. The full chat message history is still held in process memory, so messages already displayed before a server restart are not restored from the database.
3. Twitch documents that unexpected WebSocket disconnections have no event replay. The `session_reconnect` handover is handled, but a hard network loss can still create a gap before a fresh session and subscriptions are established.
4. Validate with a live test: start both platforms, leave the installed app closed/backgrounded, reconnect the app, force a Twitch EventSub reconnect using Twitch CLI, interrupt network access, and restart the server during an active stream.
