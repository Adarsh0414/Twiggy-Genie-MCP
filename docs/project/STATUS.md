# Project status (26 Dec 2026)

## Built
Backend and REST API, 8 MCP tools, Genie chat agent, React web app, budget and safety rules, order flow with live status in chat, usual dishes, Hinglish ordering, time and weather suggestions, opening hours, account deletion, Game Zone, installable PWA.

## Checked
- 180 non-browser and 14 browser tests pass (SQLite).
- Agent evals with real Gemini: 34/40 (85%), 0 constraint violations.
- MCP Inspector: order placed on a local server; reused confirmation ID refused.

## Left before submission
1. Push to a public GitHub repository.
2. Deploy (`../setup/DEPLOYMENT.md`) and add the test login to `README.md`.
3. Fill the live URL, MCP URL and repository URL in `SUBMISSION_DETAILS.md`.
4. Run `docker build` if the host uses Docker.

## Known limit
In chat, a city named negatively ("not Hyderabad") can still be picked up if the model sends no city.
