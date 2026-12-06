# LlamaQueue Legal & Privacy Foundation — Policy Revision Draft

Current coordinated policy versions: Privacy `2026-12-05-v3`; Terms `2026-12-05-v2`.

This revision preserves the existing legal-page structure and acceptance gate. It is a policy draft for the release that will also include the corresponding implementation work. **Do not publish this revision until the runtime behavior described below has been implemented and tested.**

## Revised public pages

- `/privacy`: identifies account, authorization, YouTube API, Twitch/Nightbot, queue, browser, and chat data; explains use and display; separates LlamaQueue queue records from YouTube API Data; documents 30-day refresh/deletion and revocation/deletion deadlines; includes Google's security settings link and required policy references.
- `/terms`: clarifies connected-account authorization, user responsibility, agent approval, and creator-controlled queue priority.
- `/legal/consent`: provides a short plain-language summary of the account integrations and their user-facing purposes before acceptance.
- `/data-deletion`: explains local deletion, provider revocation requests, YouTube API Data deletion timelines, and the fact that deleting LlamaQueue data does not delete content held by the providers.
- `/deleted`: avoids claiming that a provider confirmed token revocation when the application only sent a request.

## Required implementation alignment before release

1. Implement and test YouTube API Data refresh-or-delete behavior so covered stored data is refreshed or deleted within 30 calendar days.
2. Ensure user-requested deletion and in-app YouTube revocation remove associated YouTube API Data as soon as possible and within 7 calendar days.
3. Ensure authorization revoked through Google Account security settings is periodically detected and associated YouTube API Data is deleted as soon as possible and within 30 calendar days.
4. Change queue priority to creator-assigned LlamaQueue priority, independent of YouTube membership or Twitch subscription status/tenure, before publishing the revised wording.
5. Confirm sharing of YouTube Authorized Data is limited to the authorizing user and agents expressly approved by that user. Review dashboard and overlay behavior against this requirement.
6. Verify the actual database, in-memory buffers, logs, backups, and provider-revocation behavior against the published statements.
7. Replace the YouTube live-page HTML scraper with a documented YouTube API method before the coordinated production push. Preserve the existing `liveChatMessages.streamList` chat listener unless separate testing demonstrates a reason to change it.
8. Confirm the public Privacy Policy and Terms URLs are configured in Google Cloud OAuth branding and are accessible over HTTPS.
9. Verify the deployed Render build is the exact source reviewed and test disconnect, deletion, reauthorization, and policy re-acceptance end to end.

## Important notes

- This is a practical policy and implementation draft, not legal advice or a guarantee of audit approval. Obtain qualified legal review where appropriate.
- Do not reduce OAuth scopes as part of this policy revision. Review scope necessity separately against the current implemented features and the actual OAuth configuration.
- The policy text must not be published until the implementation matches it. If actual production behavior differs, correct the implementation or revise the disclosure before release.
- YouTube policy requirements and the official developer policy can change. Recheck the current official policy immediately before submission.

Public contact: Rjmortii@gmail.com. Public operator label: LlamaQueue, independently operated software project.


## YouTube API Data refresh lifecycle implementation

The application now runs a daily YouTube data lifecycle pass from the FastAPI lifespan.
For each connected YouTube account, it refreshes owned-channel metadata through
`channels.list(mine=True)` every 20 days and records the last successful refresh in
`youtube_data_lifecycle`. This cadence leaves a 10-day margin before the 30-day
refresh-or-delete limit.

YouTube chat identity cache rows are refreshed when the identity is observed again
in live chat; rows not observed for 30 days are deleted. Expired YouTube live-chat
resume cursor rows are also pruned after 30 days. If a channel metadata refresh
cannot be completed and there is no provable successful refresh within 30 days,
cached YouTube-derived channel metadata and YouTube chat identity/cursor cache
records for that account are cleared. OAuth connection credentials are retained
for the separate authorization-revocation workflow.

Google sign-in requests the required YouTube scope, retrieves the authorized
channel metadata, and saves the encrypted YouTube chat connection as part of
the Google-backed account flow. Successful channel metadata retrieval is
timestamped in the lifecycle table and refreshed by the lifecycle service.
Disconnecting YouTube chat removes its lifecycle row and cached YouTube-derived
channel profile fields; a later Google sign-in requires and re-establishes the
YouTube grant.


## Google authorization revocation monitor implementation

The daily background maintenance loop also validates saved YouTube chat authorization.
For connections with a refresh token, it forces an OAuth refresh through Google's
token endpoint. A successful refresh updates the encrypted access token and expiry.
Only Google's explicit `invalid_grant` response is treated as an invalid/revoked
authorization; transient provider or network failures do not trigger data deletion.

For legacy connections without a refresh token, the monitor makes an authenticated
`channels.list(mine=True)` request through YouTube Data API v3. An HTTP 401 means the
access token is no longer usable and the connection is removed; other API failures
are treated as transient. This fallback uses one YouTube Data API quota unit per
daily check for each such legacy connection.

When an authorization is invalidated, the application removes the YouTube chat
connection, YouTube chat identity cache, resume cursor, lifecycle record, and
YouTube-derived channel profile fields. It also removes YouTube messages from the
server's in-memory Omni history and tells connected dashboard/OBS clients to clear
their displayed YouTube messages. Each LlamaQueue account now runs its own YouTube worker using only that
account's stored Google authorization. Matching YouTube channel IDs do not cause
cross-account message, identity, status, or deletion fan-out. When authorization
is revoked or disconnected, only that account's YouTube worker and transient
YouTube chat data are cleared. Twitch messages and Twitch connections are
preserved.
