# Test results

## Latest (26 Dec 2026, SQLite)
180 non-browser and 14 browser tests pass, run in batches.

## Other checks
- PostgreSQL 16 (an earlier build): 90 passed, 1 skipped.
- MCP Inspector CLI: 8 tools, full order flow, replay refused, no token gets 401.
- MCP Inspector by the candidate: order placed, replay refused (screenshots in this folder).

## Not verified
- PostgreSQL on the latest build, Docker build, public deployment.
- App install on a real phone, Firefox, Safari, screen readers.

## Run
    pip install -r requirements-dev.txt && playwright install chromium
    cd apps/web && npm ci && npm run build && cd ../..
    python3 -m pytest
