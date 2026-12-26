# Decisions
- Signup needs only email and password. Placeholder city/diet are stored, `onboarded=false`, and preview/place
  return ONBOARDING_REQUIRED until onboarding is finished. Clients that send a full profile are complete, as before.
- New migration `7a1c2e9b4d10`; existing users default to onboarded.
- Additive only: `/api/me` returns email and onboarded; `/api/browse` (includes closed restaurants);
  `/api/cart` adds `delivery` and `default_budget`; orders add `items`, `address`, `city`; chat sends a
  `recommendations` event built from tool results. MCP tools and contracts are unchanged.
- Order rules changed in one place only, and only to be stricter (the onboarding check).
- Plain CSS with tokens, not Tailwind: the project never used Tailwind.
- The dataset serves six cities. Bhopal is not one, so the UI must not silently pair a Bhopal address with another city.

## Budget rules
- A chat budget stays for later orders in the same conversation.
- Cart context is per user, not per device: the last chat to send a message or be opened wins. External MCP calls use that context.
- `carts.max_total` is used only by external MCP clients and ends on order or chat switch.
- Tapping the "Something under ₹300" suggestion chip sets that chat's budget to ₹300.

## Build choices
- Rules are pure functions so REST, MCP and the agent share them. Unknown allergen data fails closed.
- Synchronous SQLAlchemy with psycopg: simpler to test. SQLite is the local default; PostgreSQL URLs use `postgresql+psycopg://` and the database must be UTF8.
- Rate limits and pending approvals are held in memory, so run one instance.

## Dataset facts that look like bugs
- Ratings run 3.2 to 4.8, so a 5+ filter shows nothing.
- Dish prices run ₹92 to ₹706, so price bands above ₹1,000 are empty.
- Restaurants show as closed outside their dataset hours. Tests fix the clock at 13:00 IST.
