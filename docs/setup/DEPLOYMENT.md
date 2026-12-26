# Deploy (your accounts)
1. Push this folder to a new public GitHub repo. Never commit keys.
2. Create a PostgreSQL database (UTF8) with a provider you choose; check its current price and sleep policy.
3. Create a Docker web service from the repo, one instance, health check `/healthz`.
4. Set `DATABASE_URL`, `GEMINI_API_KEY`, `PUBLIC_BASE_URL` (your https URL), `MCP_ALLOWED_ORIGINS` and `CORS_ALLOWED_ORIGINS` (your https URL). The host's `PORT` is used.
5. In a private window: sign up, order, then call `/api/eval/token` and connect MCP Inspector to `/mcp`.
6. On the https URL, install the app on an Android phone and an iPhone, turn on airplane mode and reload to see the offline page. After a later deploy, reopen the app and check the Refresh notice.
7. Keep it running until 31 January 2027.
