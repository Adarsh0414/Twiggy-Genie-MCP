# Code guide

For the system diagram and approval flow, see `../architecture/ARCHITECTURE.md`.

## Folder map
| Folder | Contents |
|---|---|
| `apps/api/app` | FastAPI backend, MCP server, chat agent |
| `apps/api/migrations` | Alembic database migrations |
| `apps/web` | React and TypeScript web app (Vite) |
| `data/source` | Restaurant, dish and intent dataset |
| `scripts` | Audits, evaluation, image and release tools |
| `tests` | Pytest API, MCP, agent and browser tests |
| `evals/results` | Evaluation output |

## Backend (`apps/api/app`)
| File | What it does | Main entry points |
|---|---|---|
| `main.py` | App factory, auth, profile, order status simulator | `create_app`, `simulate` |
| `routes.py` | REST routes for browse, cart and orders | `register` |
| `auth.py` | Password check, opaque tokens (stored hashed) | `issue_token`, `resolve_user_id` |
| `agent.py` | Genie chat loop, stated city and budget parsing | `register`, `stated_budget` |
| `llm.py` | Gemini adapter with fallback models | `Gemini.turn`, `default_provider` |
| `mcp_server.py` | 8 MCP tools, bearer and Origin guard | `build`, `attach`, `Guard` |
| `ack_link.py` | Signed `/ack` page for large MCP orders | `make`, `register` |
| `policy.py` | Diet, allergen, ETA and opening-hour rules | `ineligible_reason`, `eta_minutes`, `is_orderable` |
| `models.py` | Database tables | `User`, `Profile`, `Cart`, `Order`, `Conversation` |
| `database.py` | Engine creation | `make_engine` |
| `seed.py` | Idempotent catalogue import | `python -m app.seed` |

## Services (`apps/api/app/services`)
| File | What it does | Main functions |
|---|---|---|
| `catalog.py` | Search, menus, browse, price bands | `search`, `menu`, `browse` |
| `cart.py` | Cart changes and chat budget | `change`, `view`, `set_chat_budget` |
| `budget.py` | The only place that decides the order cap | `limits`, `exceeded` |
| `orders.py` | Preview, place, track, cancel, history | `preview`, `place`, `cancel`, `hide_delivered` |
| `account.py` | Permanent account deletion | `erase` |

## REST API
| Method and path | Purpose |
|---|---|
| `GET /healthz` | Health check |
| `POST /api/auth/signup`, `login`, `logout` | Accounts |
| `GET /api/me`, `PATCH /api/me/profile`, `DELETE /api/me` | Profile and account deletion |
| `POST /api/eval/token` | Evaluator user and token |
| `GET /api/browse`, `/api/restaurants`, `/api/restaurants/{id}/menu` | Discovery (`/api/restaurants` takes optional `veg_only=true`) |
| `GET /api/cart`, `POST /api/cart/items`, `POST /api/cart/high-value-ack` | Cart |
| `POST /api/orders/preview`, `/api/orders/place` | Checkout |
| `GET /api/orders`, `/api/orders/{id}`, `POST /api/orders/{id}/cancel` | Orders |
| `DELETE /api/orders/history`, `/api/orders/history/{id}` | Hide delivered orders |
| `POST /api/chat/new`, `/api/chat/{id}/resume`, `/api/chat/stream` | Genie chat |
| `GET` and `POST /ack` | Large-order acknowledgement |

## MCP tools (`/mcp`)
`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

`search_restaurants` takes an optional boolean `veg_only` (default `false`): vegetarian dishes only, on top of the saved diet and allergen rules. It applies to search, not `get_menu` or Browse.

## Web app (`apps/web/src`)
| Path | What it does |
|---|---|
| `main.tsx`, `App.tsx` | Startup and routes |
| `api.ts` | HTTP client and chat stream |
| `store.tsx` | Single copy of cart, chat and order-review state |
| `lib/domain.ts` | Shared constants and formatting |
| `lib/pwa.ts` | Install, offline and update state |
| `lib/quest.ts`, `lib/settings.ts` | Cosmetic XP and display preferences (browser only) |
| `pages/` | Auth, Onboarding, Home, Browse, Chat, Orders, GameZone, Profile |
| `components/` | Shell, cart, dish cards, dialogs, loaders, mascot, PWA controls |
| `components/games/` | Six arcade games, loaded only when opened |
| `styles/`, `styles.css` | Design tokens and plain CSS |

## Scripts
| Script | Use |
|---|---|
| `run_evals.py` | Run the 40 intents |
| `audit_data.py`, `audit_names.py`, `audit_images.py` | Regenerate the reports in `docs/` |
| `register_images.py`, `fetch_food_images.py`, `make_icons.py` | Image and icon tooling |
| `make_zip.py` | `python3 scripts/make_zip.py out.zip`: release ZIP without secrets or databases |

## Environment settings
See `.env.example`. The app reads shell or hosting variables, not a `.env` file.
