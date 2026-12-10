# LlamaQueue engineering sweep — review build

This build contains the coordinated six-item improvement pass requested for the current tester environment, plus the previously agreed dashboard rendering fix.

## Included changes

1. **Same-origin checks for Omni actions**
   - Added a reusable Origin/Referer validation helper that checks scheme and host (including port), rejects opaque/null origins, and uses Referer only as a fallback.
   - Applied it to chat sending, message deletion, and user moderation endpoints.
   - Requests without a verifiable same-origin browser header are rejected with HTTP 403. The request scheme must match too, preventing an HTTP-origin request from being accepted by the HTTPS site.
- The three guarded endpoints reject valid JSON that is not an object with HTTP 400 rather than raising an attribute error.

2. **Badge image URL validation**
   - Dashboard chat and OBS overlay now accept badge artwork only over HTTPS from Twitch's static CDN or Google/YouTube image hosts.
   - Untrusted URLs fall back to the existing text badge presentation.

3. **Action rate limits**
   - Per-account, per-process sliding-window limits: 8 chat sends per 10 seconds and 10 moderation actions per 60 seconds.
   - Exceeded limits return HTTP 429 and a Retry-After header.
   - This is an accidental-repeat/abuse guard for the current single-process deployment, not a distributed edge rate limiter.

4. **Baseline browser security headers**
   - Added nosniff, same-origin frame restriction, strict-origin-when-cross-origin referrer policy, a restrictive Permissions-Policy for unused device capabilities, and legacy cross-domain policy denial.
   - Existing overlay no-referrer behavior is preserved.
   - No Content-Security-Policy was added because the existing pages use inline assets and require a separate compatibility pass before CSP can be safely enforced.

5. **Omni worker supervision**
   - Platform worker tasks now run under a supervisor that reloads the account's current connection and credentials before retrying.
   - Unexpected worker exit/failure triggers bounded exponential retry (5 seconds up to 60 seconds).
   - Explicit cancellation and disconnected accounts still stop the worker; platform workers remain separate.

6. **Atomic Queue ordering operations**
   - Remove, move-up, move-down, move-to-front, move-to-position, and complete-lobby now normalize queue positions inside the same database transaction as the primary change.
   - Removed the separate second commit from these operations.

7. **Previously agreed dashboard XSS fix included**
   - Current Party and Next Party rows are built with DOM elements and `textContent`, not player-controlled `innerHTML` interpolation.

## Validation performed

- Python source compilation (`compileall`) passed.
- SQLite-backed QueueService exercise passed for join, move-up, move-to-position, remove, contiguous position normalization, and complete-lobby.
- Origin helper cases passed for same-origin, cross-origin, scheme mismatch, Referer fallback, missing headers, and opaque `null` origin.
- Sliding-window rate-limit helper passed its configured send threshold check.
- JavaScript syntax checks (`node --check`) passed for `static/js/chat.js` and `static/js/chat-overlay.js`.
- Full source archive assembled with the complete project tree.

## Validation boundaries

- Full application imports and live integration tests were not run in this environment because the installed runtime is missing `google.auth`; Python compilation does not validate third-party imports or external platform behavior.
- Twitch/YouTube OAuth, chat sending, moderation, WebSocket reconnection, and browser rendering still require a live tester pass.

## Manual checks before deployment

- From the Omni page, send one Twitch message, one YouTube message, and one `all` message; verify the existing response behavior.
- Delete a test chat message and perform a test timeout/ban only on a safe test account/channel.
- Confirm requests without Origin/Referer are rejected for those three actions. Verify the deployment proxy forwards the original HTTPS scheme so legitimate browser requests pass the scheme check.
- Trigger the action limit deliberately and verify HTTP 429 plus Retry-After, then verify it clears after the window.
- Confirm Twitch badge art still loads and unknown image hosts render text fallback in both dashboard and OBS overlay.
- Confirm normal browser navigation, login/OAuth callbacks, and OBS overlay loading still work with the new headers.
- Simulate an unexpected YouTube worker exit in a test environment and verify the supervisor restarts it; verify disconnect still stops it.
- Exercise queue remove/move/complete actions and confirm positions remain contiguous and correct.

## Deliberate exclusions

- ModeratorService remains under maintenance and was not changed.
- Queue and Omni remain separate systems.
- No broad CSP, distributed rate-limiting service, new dependency, or architecture rewrite was introduced.
