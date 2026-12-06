LlamaQueue Alpha — Chat Display Limit Compatibility Patch

Source: LlamaQueue v1.5 Alpha Streaming Reliability Patch archive.

This patch preserves Alpha's chat features and restores the earlier display-limit behavior:
- Server chat history remains capped at 300 messages (unchanged).
- Dashboard / Omni defaults to 30 visible messages.
- The appearance control is restored so the visible-message limit can be adjusted from 5 to 100.
- OBS uses the same saved display limit instead of Alpha's fixed 8-message cap.
- An Alpha-forced saved value of 60 is migrated back to 30; other valid saved values are retained.

Alpha features such as pinned chatters/moderator mentions, badge icons, platform icons, inline emotes, gift/subscription/Cheers/Bits event rendering, and moderation controls are retained from the Alpha source.

Extract the contents of this ZIP directly into:
C:\Users\Owner\Downloads\LlamaQueue-Connected-Account-Chat-Sending-Fix\translation_fix_work

Only these four files are modified by this patch:
- routers/chat.py
- static/js/chat.js
- static/js/chat-overlay.js
- templates/chat.html
