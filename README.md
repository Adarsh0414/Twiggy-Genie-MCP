# Twiggy Genie
Order food from any AI assistant over MCP, or from Genie, the web chat that uses the same MCP tools. Say "something spicy under ₹300 in 30 minutes, no peanuts, I'm vegetarian" and get a cart preview that waits for your yes.

Three pieces:
- **Commerce API** (FastAPI, SQLAlchemy): restaurants, menus, carts, orders and an order-status simulator, seeded from the provided dataset.
- **MCP server** (Streamable HTTP at `/mcp`, one bearer token per user).
- **Genie web app** (React): streaming chat, visible tool calls and a live cart panel.

Live app: not deployed yet. MCP endpoint: `<your host>/mcp`. Design: [ARCHITECTURE.md](ARCHITECTURE.md). More: [docs/](docs/README.md).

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
| Bonus: Hinglish, time and weather suggestions | Built; not yet checked on a live link |

## Evaluator token and MCP
    curl -X POST http://127.0.0.1:8000/api/eval/token -H 'Content-Type: application/json' \
      -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

In MCP Inspector choose Streamable HTTP, URL `/mcp` on your host, header `Authorization: Bearer <token>`.
Tools: `search_restaurants`, `get_menu` (find food), `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

## Rules enforced in code
- Diet and listed allergens are checked at add, preview and place; egg dishes count as egg. Cross-contamination cannot be ruled out.
- One restaurant per cart. Closed restaurants are refused. Totals are dish price × quantity; the dataset has no fees.
- `place_order` needs a single-use confirmation ID (5 minutes) bound to user and cart. Above ₹2,000 a separate acknowledgement is needed first.
- ETA = prep + max(5, straight-line km × 1.25 at 25 km/h). It is an estimate.
- Orders move PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED (10 s steps by default); cancel only in the first two.
- Opening hours are checked in India time. `ENFORCE_OPEN_HOURS=false` uses only the dataset's `is_open` flag.

## Test login
Not created yet: add the demo account here after deployment.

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
- SQLite: 180 non-browser and 14 browser tests pass on the current build.
- MCP Inspector CLI: all 8 tools on a local server, including refusal of made-up and reused confirmation IDs.
- MCP Inspector (26 Dec, run by me, local server): an order was placed from search to confirmation, and reusing the confirmation ID was refused. [Order](docs/testing/mcp-inspector-order.png) · [Refusal](docs/testing/mcp-inspector-refused.png)
- Agent evals with real Gemini: see Eval results below.
- Not checked: Claude Desktop, Cursor, PostgreSQL after the latest changes, Docker build, a public deployment.
- Pending chat approvals, rate limits and acknowledgement links live in memory: run one instance.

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
Claude wrote the plan, code, tests and documents from my specification. I reviewed the project code and tested ordering with Gemini and MCP Inspector. Full log: [docs/project/AI_USAGE.md](docs/project/AI_USAGE.md).

## Model choice
Default is `gemini-3.5-flash-lite`, then `gemini-3.1-flash-lite`, then `gemini-3.8-flash` if one is busy, rate limited or slow (20 s). Set `GEMINI_MODEL` and `GEMINI_FALLBACK_MODELS` to change this. Switching happens only at the start of a turn.
