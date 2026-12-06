# LlamaQueue v1.5 Alpha – Streaming Reliability Patch

This patch is based on the v1.5 Alpha Lead Moderator / Pin Fix build. It preserves Alpha's rich chat/event processing and makes narrowly scoped reliability changes.

## Message windows
- Server-side per-user history: rolling 300 messages (`chat/runtime.py`).
- Dashboard / Omni rendered history: rolling 60 messages (`static/js/chat.js`).
- OBS overlay: rolling 8 messages, in addition to Alpha's existing 24-second hold / 6-second fade behavior (`static/js/chat-overlay.js`).
- Browser duplicate tracking is bounded to 600 IDs.

## Twitch EventSub
- Failure to subscribe to `channel.chat.message` now fails that connection attempt, so Twitch is not reported as connected without the primary chat feed.
- Failures for optional delete, notification, and cheer subscriptions remain warnings and do not tear down otherwise-working chat.
- Alpha's badge, emote, subscription, gift, cheer/Bits, YouTube event, moderator, and pin implementations are retained.

## Validation
Python syntax compilation and JavaScript syntax checks are run when packaging. This is not a live Twitch/YouTube integration test; validate OAuth permissions and live events on the next safe restart.
