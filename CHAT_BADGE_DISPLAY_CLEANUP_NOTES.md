# Twitch chat badge/name cleanup

## Problem
Twitch messages were rendering the same badge information twice:
- Badge artwork had titles/alt text such as `broadcaster Broadcaster`.
- The UI also rendered raw protocol labels such as `broadcaster 1` and `gengar 1` as text chips.
- Broadcaster/moderator role glyphs could duplicate the native Twitch badge artwork.

## Changes
- Badge artwork titles/alt text now use the clean badge version title (for example, `Broadcaster`, `Subscriber`, `Gengar`).
- Twitch badge payloads include a canonical `set_id`, clean title, and optional image URL.
- Dashboard and OBS render Twitch badges once, using artwork with clean accessible labels and a clean text fallback if the image fails.
- Raw Twitch protocol labels and duplicate owner/moderator role indicators are suppressed when native badges are present.
- Subscription tier and tenure markers (for example, `T3` and `6M`) remain visible.
- YouTube badge handling remains separate and unchanged in intent.

## Files
- `chat/runtime.py`
- `static/js/chat.js`
- `static/js/chat-overlay.js`

No queue, connection, persistence, or database behavior is changed by this patch.
