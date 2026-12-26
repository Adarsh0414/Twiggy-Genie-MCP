# Profile identity

| Field | Rule |
|---|---|
| display_name | 1-40 characters, any script; no control characters or markup. Empty means unknown. Required by the onboarding screen, not the API. |
| nickname | optional, up to 24 characters |
| greeting_name_preference | `display_name` (default) or `nickname` |

Migration: `c5a9e2f17d30`. Greeting: `getGreetingName` in `apps/web/src/lib/domain.ts` returns the nickname if chosen and present, else the name, else nothing (never the email).
Used on Home, Chat, the header and sidebar, Profile, Game Zone and the order-placed message. Names are not sent to the model.
`POST /api/eval/token` does not take name fields.
