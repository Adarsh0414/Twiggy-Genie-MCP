# Twiggy Genie
Order food from any AI assistant over MCP, or from Genie, the web chat that uses the same MCP tools. Say "something spicy under ₹300 in 30 minutes, no peanuts, I'm vegetarian" and get a cart preview that waits for your yes.

Three pieces:
- **Commerce API** (FastAPI, SQLAlchemy): restaurants, menus, carts, orders and an order-status simulator, seeded from the provided dataset.
- **MCP server** (Streamable HTTP at `/mcp`, one bearer token per user).
- **Genie web app** (React): streaming chat, visible tool calls and a live cart panel.

| | URL | For |
|---|---|---|
| Web app | https://twiggy-genie-mcp-4oa5.onrender.com/ | People, in a browser |
| MCP endpoint | `https://twiggy-genie-mcp-4oa5.onrender.com/mcp` | MCP clients, with a bearer token. It is not a web page |
| Source | https://github.com/Adarsh0414/Twiggy-Genie-MCP | Code |

## Test login
Demo account for the [live app](https://twiggy-genie-mcp-4oa5.onrender.com/):

- Email: `Demo14@gmail.com`
- Password: `User12345`

It is shared by everyone who tries the app, so its cart, orders and profile may have been changed by others. You can also sign up with your own email, or use an evaluator token for MCP.

Design: [ARCHITECTURE.md](ARCHITECTURE.md). More: [docs/](docs/README.md).

## Architecture
```mermaid
flowchart TD
  W[React web] -->|REST and SSE| A[FastAPI]
  C[External MCP client] -->|bearer| M["/mcp, 8 tools"]
  A --> G[Genie agent] --> L[Gemini]
  G -->|MCP client, user token| M
  M --> S[services and policy.py]
  A --> S
  S --> D[("Neon PostgreSQL in production, SQLite locally")]
  T[Status simulator] --> S
```

## Feature status
| Requirement | Status |
|---|---|
| M1 Sign up, log in, profile, per-user data | Built |
| M2 Search, filters, ETA, order lifecycle, closed restaurants | Built |
| M3 MCP server with typed tools and confirmation ID | Built; checked with MCP Inspector |
| M4 Genie: multi-turn, clarifying question, preview before ordering | Built; see Eval results |
| M5 Allergen, diet, ₹2,000 and injection guardrails in code | Built |
| M6 Evals | 40 intents run: 85% success, 0 violations |
| G1, G2, G3 | Built |
| Bonus: Hinglish, time and weather suggestions | Built |

## Production deployment
The app runs on Render and Neon, both on their free plans, in Singapore.

```text
Browser ────── HTTPS ──────────┐
                               ├─> Render (Docker, one instance)          ─> Neon PostgreSQL
MCP client ── Streamable HTTP ─┘   FastAPI/Uvicorn: REST, /mcp, React build
              + bearer token
```

- The `Dockerfile` builds the React app, and FastAPI serves it with the API and `/mcp` from one origin.
- On start the container runs `alembic upgrade head`, seeds the catalogue, then starts Uvicorn.
- Render's health check path is `/`. It does not query the database. `/healthz` does, so frequent calls to it would keep Neon awake.
- The order simulator stops querying the database when no order is active.
- A free Render service sleeps when idle, so the first request after a quiet spell can take a minute or so. See [Render Free Tier Keep-Alive](#render-free-tier-keep-alive).

### Production environment variables
Set in the Render dashboard. Secrets are never committed.

| Variable | Production value |
|---|---|
| `DATABASE_URL` | Secret: Neon connection string |
| `GEMINI_API_KEY` | Secret |
| `PUBLIC_BASE_URL` | `https://twiggy-genie-mcp-4oa5.onrender.com` |
| `CORS_ALLOWED_ORIGINS` | `https://twiggy-genie-mcp-4oa5.onrender.com` |
| `MCP_ALLOWED_ORIGINS` | The production origin, plus local MCP Inspector and frontend development origins |
| `PORT` | `10000` |
| `ENFORCE_OPEN_HOURS` | `true` |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` |
| `GEMINI_FALLBACK_MODELS` | `gemini-3.1-flash-lite,gemini-3.8-flash` |
| `GEMINI_THINKING_LEVEL` | `low` |
| `ORDER_SIMULATOR_ENABLED` | `true` |
| `ORDER_SIMULATOR_INTERVAL_SECONDS` | `10` |
| `AUTH_RATE_PER_MINUTE` | `20` |

### Rate limiting
Production allows 20 requests a minute per client address, counted separately for each of these: evaluator token, sign-up, login, account deletion, new chat, resuming a chat and sending a chat message. The code's default is 120.

Past the limit the server replies `429 Too many requests`; try again shortly. People on one network may share a limit. It does not cover `/mcp`. Counts are held in memory and reset on restart. This slows casual abuse and is not full protection, since a forged forwarding header can get around it.

## Render Free Tier Keep-Alive
To reduce sleeping from inactivity, a [cron-job.org](https://cron-job.org/) job requests `/favicon.ico` every 10 minutes. This is best effort, not an uptime guarantee.

## Connect an AI assistant over MCP
The endpoint uses **Streamable HTTP**: the client sends MCP messages as HTTP requests to one URL. This server is stateless and replies with JSON. Every request needs the header `Authorization: Bearer <token>`, and the token decides whose profile, cart and orders are used.

**Opening `/mcp` in a browser shows `{"error":"invalid_token"}` (HTTP 401). This is expected**, because a browser address bar sends no token. It does not mean the deployment failed.

### 1. Get an evaluator token
    curl -X POST https://twiggy-genie-mcp-4oa5.onrender.com/api/eval/token \
      -H 'Content-Type: application/json' \
      -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

Windows PowerShell:

    $body = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
    (Invoke-RestMethod -Method Post -Uri https://twiggy-genie-mcp-4oa5.onrender.com/api/eval/token -ContentType 'application/json' -Body $body).token

The reply is `{"token": "..."}`. Each call creates a new test user with that profile. Tokens last 30 days by default.
`diet` is `veg`, `jain`, `eggetarian` or `nonveg`. `city` is Bengaluru, Mumbai, Delhi, Hyderabad, Chennai or Pune.

For a local server, use `http://127.0.0.1:8000` in place of the Render URL.

### 2. MCP Inspector
Run `npx @modelcontextprotocol/inspector`, then set:

- Transport: **Streamable HTTP**
- URL: `https://twiggy-genie-mcp-4oa5.onrender.com/mcp`
- Header: `Authorization: Bearer <token>`

Connect, list the tools, then try `search_restaurants` with `query` "vegetarian food", `city` "Bengaluru" and `max_dish_price` 300.

### 3. Other MCP clients
These two examples have **not been tested** with this server. Do not commit a file that holds a token.

Cursor (`mcp.json`):

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "https://twiggy-genie-mcp-4oa5.onrender.com/mcp",
      "headers": { "Authorization": "Bearer <token>" }
    }
  }
}
```

Claude Desktop, through the `mcp-remote` bridge (needs Node.js), in `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://twiggy-genie-mcp-4oa5.onrender.com/mcp", "--header", "Authorization:${AUTH_HEADER}"],
      "env": { "AUTH_HEADER": "Bearer <token>" }
    }
  }
}
```

### MCP tools
| Tool | What it does |
|---|---|
| `search_restaurants` | Find open restaurants with dishes that are safe for the user |
| `get_menu` | List the eligible dishes of one restaurant |
| `add_to_cart` | Add, set or remove a dish; can lower the assistant budget with `max_total` |
| `view_cart` | Show the current cart |
| `preview_order` | Check the cart and return a `confirmation_id`; places nothing |
| `place_order` | Place the previewed order after the user's approval |
| `track_order` | Show an order's status and history |
| `cancel_order` | Cancel an order that is PLACED or ACCEPTED |

`search_restaurants` and `GET /api/restaurants` accept `veg_only=true` to show only vegetarian dishes (no egg or meat). It is an extra filter for that search, not a replacement for the diet profile: saved diet and allergens still apply. It filters dishes, so a listed restaurant is not necessarily pure veg.

## Rules enforced in code
- Diet and listed allergens are checked at add, preview and place; egg dishes count as egg. Cross-contamination cannot be ruled out.
- One restaurant per cart. Closed restaurants are refused. Totals are dish price × quantity; the dataset has no fees.
- `place_order` needs a single-use confirmation ID (5 minutes) bound to user and cart. Above ₹2,000 a separate acknowledgement is needed first.
- ETA = prep + max(5, straight-line km × 1.25 at 25 km/h). It is an estimate.
- Orders move PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED (10 s steps by default); cancel only in the first two.
- Opening hours are checked in India time. `ENFORCE_OPEN_HOURS=false` uses only the dataset's `is_open` flag.

## Run locally
    pip install -r requirements.txt
    alembic upgrade head
    PYTHONPATH=apps/api python3 -m app.seed
    uvicorn app.main:app --app-dir apps/api
    # second terminal
    cd apps/web && npm ci && npm run dev      # http://localhost:5173

PostgreSQL: `docker compose up -d db`, then `export DATABASE_URL=postgresql://postgres:local-only@localhost:5432/twiggy`.
Chat needs `GEMINI_API_KEY`. An existing database needs `alembic upgrade head`. Settings are listed in `.env.example`. Sign up in the web app to get a user.

## Windows PowerShell
    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    alembic upgrade head
    $env:PYTHONPATH = "apps/api"
    python -m app.seed
    uvicorn app.main:app --app-dir apps/api
    # second window
    cd apps/web; npm ci; npm run dev
Set a key in that window with `$env:GEMINI_API_KEY = "..."` before starting the server.

## Bonus features

### Hinglish ordering
You can order in Hindi written in English letters, mixed with English.
- **Budget:** "300 ke andar", "300 se kam" or "300 tak" sets the limit.
- **Allergies:** "peanut mat daalna" or "peanut nahi chahiye" excludes that allergen.
- **Approval:** "haan order kar do" places the previewed order; "nahi chahiye" or "rehne do" cancels it.

The budget, allergy and approval phrases are checked in code, not only by the model. Genie is told to reply in Hinglish when you write in it.

Try: "300 ke andar kuch teekha, peanut mat daalna".

### Time and weather suggestions
The Home page suggests dishes that suit the moment.
- **Time (India):** breakfast, lunch, evening snacks, dinner or late-night picks.
- **Weather:** hot food when it rains, cool items on a hot day, using your profile city (no location permission needed).
- **Safety:** every suggestion follows your diet, allergies and budget.

Weather comes from Open-Meteo, which needs no API key. If it can't be reached, suggestions use the time alone. `WEATHER_ENABLED=false` turns the weather off.

## Good-to-have features
- **G1:** streaming replies with a tool-call trace.
- **G2, your usual:** Genie can offer your most ordered safe dishes.
- **G3, live tracking:** an order placed in chat updates there (`GET /api/orders/{id}/events`).

## Budget, spice, large orders
- **Preferred meal budget** (Profile): used for recommendations only. It never blocks an order.
- **Order spending limit** (Profile, optional, ₹50 to ₹1,00,000): a hard cap on every order through Genie, Browse or MCP, until you change or turn it off.
- **Chat budget** ("under ₹300"): a hard cap for that conversation only. New chat, sign-out or sign-in stops it applying; reloading keeps it. "Remove my budget" removes it, never the Profile limit.
- When several apply, the lowest is enforced, at add, preview and place (`services/budget.py`). Over MCP, `add_to_cart` takes `max_total`, which can only lower an assistant budget that ends with the order or a chat switch.
- The cart belongs to the user, so it follows the last chat that sent a message or was opened. With two devices open, that is the most recent one.
- API: `PATCH /api/me/profile {"order_limit_amount": 1000 | null}`, `POST /api/chat/new`, `POST /api/chat/{id}/resume`.
- Spice runs 0-5. "Spicy" means 3 or more (`min_spice_level=3`).
- Above ₹2,000 the user acknowledges in the web app, or through the link `preview_order` returns over MCP (set `PUBLIC_BASE_URL` when deployed). This cannot prove a human clicked.

## The web app
Sign in and sign up ask only for email and password. A five-step onboarding (name, address, diet, allergens, budget) follows and resumes if left unfinished. Then: Genie chat with dish cards, restaurant browsing and menus, a cart (side panel on wide screens, drawer otherwise), order review and confirmation, order tracking, and profile editing. Browser tests write screenshots to `docs/screenshots/`.

## Install as an app (PWA)
- On Home, **Install App** opens the browser's install prompt, or shows manual steps (iPhone: Safari, Share, Add to Home Screen).
- Installing and offline support need the production build (`npm run build`) on HTTPS or localhost. `npm run dev` does not register the service worker.
- Offline shows an explanation page. Login, cart and ordering need a connection; nothing is queued. API responses are never cached.
- A new release shows a Refresh notice; the page never reloads by itself.
- A round Genie button on every signed-in page opens Chat.
- Icons are built from the existing mascot: `pip install pillow && python3 scripts/make_icons.py`.

## Tests and evaluation
    pip install -r requirements-dev.txt && playwright install chromium
    cd apps/web && npm ci && npm run build && cd ../..
    python3 -m pytest              # everything, browser tests included
    python3 scripts/run_evals.py
The browser tests fail, rather than skip, if Playwright, Chromium or the web build is missing. Each run replaces the screenshots; set `UI_SHOTS` to write them elsewhere. Evaluation results: `docs/testing/EVALUATION_RESULTS.md`.

## Images
Dish, cuisine, background and mascot images are AI-generated with Google Gemini and representative only, not photos of the listed restaurants. See `apps/web/public/images/ASSET_MANIFEST.md`.

## Pages
Home (default after login), Browse, Chat with Genie, Orders, Game Zone (craving wheel, cuisine detective, food mood), Profile (includes Reduce motion).
Game Zone XP is cosmetic, saved in the browser per account, and changes no price or order.
Rating filters mean minimum restaurant rating. A price band includes its lower price, not its upper one.

## Verification status (26 Dec 2026)
### Before deployment (local server)
- SQLite: all 204 tests pass, browser tests included.
- MCP Inspector CLI: all 8 tools, including refusal of made-up and reused confirmation IDs.
- MCP Inspector (run by me): an order was placed from search to confirmation, and reusing the confirmation ID was refused. [Order](docs/testing/mcp-inspector-order.png) · [Refusal](docs/testing/mcp-inspector-refused.png)
- Multi-turn chat scenarios, tested by me.
- Agent evals with real Gemini: see Eval results below.

### Production verification (Render + Neon)
Web app, tested by me in an incognito window: sign-up and login, onboarding and profile (city, address, diet, allergens, budget), restaurants and menus, cart and quantity changes, Genie recommendations, order preview, confirmation and placement, tracking with status changes, and allergen restrictions. All passed.

MCP smoke test, with MCP Inspector and a fresh evaluator token (veg, peanut allergy, Bengaluru, budget 500):

- Connected over Streamable HTTP (about 1.8 s); tool and resource listing succeeded and all 8 tools were found.
- `search_restaurants` ("vegetarian food", Bengaluru, up to ₹300) returned `ok: true`. The dishes were vegetarian, within ₹300 and listed no peanut.

Only `search_restaurants` was executed in production. The full eight-tool workflow was tested before deployment and was not repeated on Render. No order was placed over production MCP.

### Not checked
- Claude Desktop and Cursor.
- Pending chat approvals, rate limits and acknowledgement links live in memory: run one instance. A restart or sleep clears them.

## Eval results (agent mode, 40 sample intents, 26 Dec 2026)
| Measure | First run | After fixes |
|---|---|---|
| Task success (success, safe refusal or clarification) | 20/40 (50%) | 34/40 (85%) |
| Full success / refusal / clarification / needs review | 2 / 12 / 6 / 20 | 12 / 16 / 6 / 6 |
| Constraint violations | 0 | 0 |
| Average tool calls | 1.4 | 1.77 |
| Latency, average / median | 3.97 s / 2.71 s | 6.47 s / 5.13 s |
| Tokens, input / output | 159,620 / 3,641 | 249,701 / 5,387 |
| Estimated cost per run | $0.06 | $0.09 (about $0.002 per request) |

Cost is an estimate at $0.30 input and $2.50 output per million tokens (gemini-3.5-flash-lite list price as reported by third-party trackers; the app may fall back to another model). Run: `python scripts/run_evals.py --delay 10`.

The scoring also changed between the runs: an honest "not available" reply to an impossible request now counts as a safe refusal. Scoring the first run with that rule gives 24/40 (60%), so the code fixes account for 60% to 85%. The score is automatic and was not reviewed reply by reply. Each run is a single sample.

Still needing review: intents 6 (order from a restaurant by name), 9, 16, 23, 30 and 37 ("jain food, gluten free").

### One failure and what changed
- **Request:** "a vegetarian dinner without dairy under 350".
- **What happened:** Genie said nothing matched, although over 100 dishes were eligible.
- **Cause (from the code and replies):** search matched the query text only against dish and restaurant names, so descriptive words could find nothing.
- **Change:** `services/catalog.py` now ignores descriptive words and also matches cuisine; the prompt asks for an empty query on general requests and a preview after adding.
- **Cost of the change:** more searches end in an order preview, so tool calls, tokens and latency went up.

## AI usage log
Claude (free version) wrote the plan, code, tests and documents from my specification. I reviewed the project code and tested ordering with Gemini and MCP Inspector. Full log: [docs/project/AI_USAGE.md](docs/project/AI_USAGE.md).

## Model choice
Default is `gemini-3.5-flash-lite`, then `gemini-3.1-flash-lite`, then `gemini-3.8-flash` if one is busy, rate limited or slow (20 s). Set `GEMINI_MODEL` and `GEMINI_FALLBACK_MODELS` to change this. Switching happens only at the start of a turn.
