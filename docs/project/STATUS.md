# Project status (26 Dec 2026)

## Built
Backend and REST API, 8 MCP tools, Genie chat agent, React web app, budget and safety rules, order flow with live status in chat, usual dishes, Hinglish ordering, time and weather suggestions, opening hours, account deletion, Game Zone, installable PWA.

## Checked
- All 195 tests pass, browser tests included (SQLite).
- Agent evals with real Gemini: 34/40 (85%), 0 constraint violations.
- MCP Inspector, local: all 8 tools; order placed; reused confirmation ID refused.
- Production web app: sign-up, ordering, tracking and allergen restrictions.
- Production MCP: connection, tool discovery and `search_restaurants` only.

## Deployed
- App: https://twiggy-genie-mcp-4oa5.onrender.com/
- MCP endpoint: `https://twiggy-genie-mcp-4oa5.onrender.com/mcp`
- Code: https://github.com/Adarsh0414/Twiggy-Genie-MCP

## Keep-alive
A cron-job.org job is configured to reduce idle sleep (`../setup/DEPLOYMENT.md`).

## Left
1. Enter the details from `SUBMISSION_DETAILS.md` in the portal.

## Known limit
In chat, a city named negatively ("not Hyderabad") can still be picked up if the model sends no city.
