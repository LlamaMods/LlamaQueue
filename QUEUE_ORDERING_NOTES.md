# LlamaQueue Queue Ordering

## Queue placement
- Every viewer joins the queue in arrival order (FIFO).
- Twitch subscription status, Twitch tier, Twitch Prime status, YouTube membership status, and subscription/membership tenure do not determine queue placement.
- Queue ordering is controlled by the creator through the existing LlamaQueue management actions: Move Up, Move Down, Move to Front, and Move to Position.
- Creators can change queue order at any time. New entries join at the end unless the creator manually reorders them.
- Existing queue entries retain their stored position during this change; legacy platform-derived priority metadata is discarded.

## Membership display
- Twitch and YouTube membership/subscription badges may continue to appear in chat as display information.
- Membership and tenure data are not passed to queue placement logic.
- Chat identity records continue to support display-only badges and moderation context.

## Compatibility and cleanup
- The original QueueEntry database model remains unchanged.
- Queue join commands and Nightbot integrations remain available.
- Existing creator queue-management actions remain available.
- Legacy `queue_entry_priorities` and `queue_priority_settings` tables are dropped at application startup so platform-derived queue-priority records and settings are not retained.
