# LlamaQueue Security and Reliability Audit — Candidate Build

## Scope and standard

This is a source-level security/reliability hardening pass over the supplied project snapshot. It is not a penetration-test certification or production sign-off. Queue and Omni remain separate systems. ModeratorService was not modified.

## Changes made in this pass

1. **Bounded Omni action limiter** — replaced an unbounded per-account/action dictionary with an LRU-bounded map capped at 10,000 keys. Expired events are pruned when a key is used. The limiter remains per-process and must be supplemented by edge/proxy rate limits.
2. **Application-wide same-origin protection for session mutations** — authenticated POST/PUT/PATCH/DELETE requests now require a matching Origin or Referer origin, including Queue, settings, account, and Omni mutation routes. This supplements SameSite cookies; it does not replace authentication/authorization. Verify the externally visible scheme and Host behavior behind the production proxy before enabling this build.
3. **Dashboard WebSocket origin validation** — the session-cookie authenticated `/chat/ws` endpoint rejects missing, malformed, or foreign origins before accepting the connection. The check maps `ws` to `http` and `wss` to `https`; a local same-origin WebSocket test exposed and verified the correction. The OBS overlay WebSocket remains bearer-token authenticated and is not session-cookie authenticated.
4. **Worker lifecycle serialization** — ChatHub serializes per-process start/stop task-map transitions to prevent simultaneous page loads/reconnects from spawning duplicate Twitch/YouTube workers for the same account in one process.
5. **Queue renumber flush correction** — QueueService sessions disable autoflush. `_renumber()` now flushes pending deletes/updates before querying rows, preventing deleted queue entries from being included in normalization and leaving gaps in positions.
6. **Earlier sweep retained** — security headers, dashboard `textContent` rendering, badge image host validation, chat send/moderation guards, and worker supervision remain in the candidate.

## Checks performed

- Python source AST parse: passed for all `.py` files.
- Python bytecode compilation: passed.
- JavaScript syntax checks for `static/js/chat.js` and `static/js/chat-overlay.js`: passed.
- SQLite QueueService exercise: joins, move-up, move-to-position, move-to-front, removal, contiguous positions, and lobby completion passed after the autoflush correction.
- Local ASGI route tests with a disposable SQLite database: dashboard and Unified Chat pages, appearance persistence and bounds, invalid input, cross-origin mutation rejection, invalid overlay token, security headers, and same-origin/foreign-origin WebSocket behavior passed. See `LOCAL_INTEGRATION_TEST_RESULTS.md` for the exact environment limitation and test details.
- ZIP integrity: verified after packaging.

## Important verification blockers / residual risks

- The environment lacked `Authlib`, `google-auth`, `google-api-python-client`, and `google-auth-oauthlib`, and outbound package installation was unavailable. Local ASGI route tests were therefore run with temporary import-only shims for these SDKs. Those tests exercised application routes and local persistence but did not execute any real provider SDK behavior. A normal local startup must first install `requirements.txt`.
- No live Twitch/YouTube OAuth, send, moderation, reconnect, quota, or revocation test was possible; no provider credentials were available.
- Same-origin checks compare the request's scheme/Host. Confirm the production reverse proxy forwards HTTPS correctly and that the ASGI server's proxy-header trust configuration is correct. Do not broadly trust arbitrary forwarded headers from the public internet.
- ChatHub workers, message buffers, WebSocket clients, and the rate limiter are process-local. Run one application worker unless a deliberate distributed worker/coordination architecture is implemented. Multiple Uvicorn/Gunicorn workers can create duplicate upstream listeners and split in-memory chat state.
- Queue position normalization is transactional within one request, but concurrent queue mutations from separate requests/processes are not serialized by a per-account database lock. Stress-test under the actual production database and consider transaction-level serialization/constraints before claiming concurrency safety.
- No CSP was introduced because the current templates contain inline scripts/styles. A strict CSP requires a nonce/hash migration and browser regression testing.
- Legacy `services/youtube_service.py` uses `pickle.load()` for a local token file. It is not referenced by the active app source found in this audit, but if that legacy path is ever activated, the pickle file must be treated as trusted-only input or replaced with a non-executable credential format.
- Rate limiting remains process-local and is not a DDoS control. Add trusted edge/proxy request limits for public traffic.
- No external penetration test, dependency vulnerability scan, browser automation, deployment test, or production telemetry review was performed.

## Release status

**Candidate for controlled staging tests — not production-certified and not “ironclad.”** Local route and WebSocket tests passed after fixing the same-origin WebSocket scheme check. Do not describe provider connectivity or production deployment behavior as verified until the outstanding checks above pass. Any failure in those checks should be fixed and retested against this exact candidate build.

## Tester tools visibility control (2026-12-10)

- Added a Settings > Tester tools checkbox that reveals or hides both the Omni “Preview sample chat” button and Dashboard “Populate Test Queue” control.
- Both controls are hidden by default. The preference is stored in browser localStorage (`llamaqueue-tester-tools-enabled`) and synchronized across tabs in the same browser.
- This is a visibility preference, not an authorization boundary. The `/test_queue` route must continue to enforce authenticated access and request-origin protections independently.
- No database schema or queue/Omni service behavior was changed.
