# Architecture
```mermaid
flowchart TD
  W[React web] -->|REST and SSE| A[FastAPI]
  C[External MCP client] -->|bearer| M["/mcp, 8 tools"]
  A --> G[Genie agent] --> L[Gemini]
  G -->|MCP client, user token| M
  M --> S[services and policy.py]
  A --> S
  S --> D[(SQLite or PostgreSQL)]
  T[Status simulator] --> S
```
| Module (apps/api/app) | Role |
|---|---|
| policy.py | diet, allergen, ETA, hours |
| services/ | search, cart, orders: the only business logic |
| main.py, routes.py | auth, profile, REST |
| mcp_server.py | 8 tools, bearer and Origin guard |
| agent.py, llm.py | tool loop, approval handling, model adapter |
| models.py, migrations/ | users 1-1 profile; user 1-1 cart 1-n items; user 1-n orders 1-n items and status events |

## Web app (apps/web/src)
| Path | Role |
|---|---|
| store.tsx | the single copy of cart, chat and review state; cart requests run one at a time |
| components/ | shell, cart, dish card, dialogs, form controls, food image with drawn fallback |
| pages/ | auth, onboarding, home, chat, browse, orders, game zone, profile |
| lib/quest.ts, lib/settings.ts | cosmetic XP and display preferences, browser storage only |
| styles/ | design tokens and plain CSS |

## PWA
| Path | Role |
|---|---|
| public/manifest.webmanifest, public/icons/ | install identity and icons |
| public/sw.js, public/offline.html | caches only the offline page, manifest and icons; all other requests use the network |
| lib/pwa.ts, components/PwaStatus.tsx | install prompt, offline and update state |
| components/InstallButton.tsx, FloatingGenie.tsx | Home install button; shortcut to the Chat page |

`vite.config.ts` stamps a build hash into `sw.js` so each release is detected as an update.

## Data model
| Data | Relation |
|---|---|
| user, profile | one to one; the profile holds address, diet, allergens, budget |
| cart, cart items | one cart per user, one restaurant per cart |
| orders, order items, status events | many orders per user; names and prices are copied at order time |
| confirmations, high-value acknowledgements | hashed, expiring, single use, tied to user and cart |
| conversations, chat messages | per user |

## Why the confirmation ID lives in code
A prompt can be ignored or overridden by injected text. `services/orders.py` stores only a hash of the ID, bound to the user, cart version and contents, with an expiry, and consumes it once. Any cart change makes it invalid.

## Ask or act
The system prompt tells the model to ask one short question when a request is vague or a reference matches nothing, and to change nothing until then. This part relies on the model. Safety does not: diet, allergens, limits and approval are enforced in code.

## Trade-offs
- In-memory approvals and rate limits: simple, but only one instance can run.
- Text rules for allergies and approvals: predictable, but they miss unusual phrasing. Profile allergens are always enforced.
- Live status polls the database each second: simple, but would not scale far.
- SQL filters instead of vector search: the dataset is structured.

## Approval
cart → (over ₹2,000: acknowledgement) → preview (hashed ID, cart version and fingerprint) → explicit yes → place (re-check all, consume once).
The model is never offered `place_order`; fixed code calls it after a clear yes.

## Choices
One app: simple to run and explain. SQL filters, no vector database: the data is structured. Tokens are opaque and stored hashed, so they can be revoked. Restaurant descriptions are never returned by any tool.

## Deployment
One container serves web, API and MCP from one origin, with an external PostgreSQL.

`services/budget.py` computes the order cap from `user_profiles.order_limit_amount`, the active conversation's `budget_limit` (`carts.conversation_id`) and `carts.max_total` (external MCP clients only). `ack_link.py` serves `/ack`, a signed 5-minute page for large MCP orders.

Gemini function-call IDs are returned on the matching function responses, and model parts (with thought signatures) are replayed unchanged within a turn. The web app serves its own Fraunces and Inter fonts.
