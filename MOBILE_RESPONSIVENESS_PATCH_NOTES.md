# LlamaQueue Mobile + Installed PWA Responsiveness Patch

## Scope

This patch improves the shared responsive layout used by both the website and the installed PWA. It does not alter queue logic, chat transport, platform integrations, or message rendering behavior.

## Files

- `templates/base.html` — enables viewport safe-area support for notched phones.
- `templates/chat_overlay.html` — enables viewport safe-area support for mobile overlay previews.
- `static/revamp.css` — adds safe-area-aware mobile shell sizing, robust header/sidebar sizing, mobile table scrolling, and narrow-screen layout refinements.
- `static/chat.css` — removes the overly large minimum chat-feed height on short phones, improves focus-mode sizing, and protects composer controls from home-indicator areas.
- `static/sw.js` — increments the static cache version so installed PWAs replace the old cached responsive styles.

## Specific corrections

- Long queue/creator names no longer force the mobile header wider than the screen.
- The mobile navigation drawer respects top and bottom OS safe areas.
- Wide queue/history tables scroll within their cards rather than forcing page-wide horizontal scrolling.
- Moderator status cards collapse cleanly on narrow screens.
- Chat feed height adapts to both narrow and short landscape viewports instead of enforcing a 360px minimum.
- Chat focus mode keeps the message composer visible within short mobile viewports.
- The website and standalone PWA use the same responsive rules; standalone mode additionally respects OS safe areas.
- The PWA static cache is versioned from `v1` to `v2` so the new CSS can replace stale cached styles.

## Automated viewport checks

Chromium layout checks were run against representative dashboard, chat, moderator, settings, Nightbot, and statistics layouts at:

- 320 x 568
- 360 x 640
- 390 x 844
- 430 x 932
- 568 x 320 (landscape)
- 844 x 390 (landscape)
- 768 x 1024
- 1024 x 768
- 1366 x 900

No document-level horizontal overflow was detected in these fixtures. Chat focus mode was separately checked at 320 x 568, 360 x 640, 390 x 844, 568 x 320, and 844 x 390; the composer remained inside the viewport.

These are automated Chromium viewport/layout checks, not physical-device tests. Final confirmation should still include at least one iOS Safari/PWA device and one Android Chrome/PWA device, because native safe-area, keyboard, and standalone-window behavior can vary by OS version.
