# Test results

## Latest (26 Dec 2026, SQLite)
All 195 tests pass, browser tests included, run in batches.

## Other checks
- PostgreSQL 16 (an earlier build): 90 passed, 1 skipped.
- MCP Inspector CLI: 8 tools, full order flow, replay refused, no token gets 401.
- MCP Inspector by the candidate: order placed, replay refused (screenshots in this folder).

## Production (Render + Neon PostgreSQL)
- Docker build and deployment succeeded.
- Web app tested by the candidate: sign-up, ordering, tracking and allergen restrictions.
- MCP smoke test: connection, tool discovery and `search_restaurants` only.

## Not verified
- Automated tests on PostgreSQL with the latest build.
- Claude Desktop and Cursor.
- App install on a real phone, Firefox, Safari, screen readers.

## Run
    pip install -r requirements-dev.txt && playwright install chromium
    cd apps/web && npm ci && npm run build && cd ../..
    python3 -m pytest
