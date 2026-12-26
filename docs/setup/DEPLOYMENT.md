# Deploy (your accounts)
Current deployment: https://twiggy-genie-mcp-4oa5.onrender.com/ (Render free web service in Singapore, Docker, Neon PostgreSQL). Details are in the root `README.md`.

To repeat it:

1. Push this folder to a new public GitHub repo. Never commit keys.
2. Create a PostgreSQL database (UTF8) with a provider you choose; check its current price and sleep policy.
3. Create a Docker web service from the repo, one instance, health check `/`. Do not use `/healthz` there: it queries the database and keeps Neon awake.
4. Set `DATABASE_URL`, `GEMINI_API_KEY`, `PUBLIC_BASE_URL` (your https URL), `MCP_ALLOWED_ORIGINS` and `CORS_ALLOWED_ORIGINS` (your https URL). The host's `PORT` is used.
5. In a private window: sign up, order, then call `/api/eval/token` and connect MCP Inspector to `/mcp`.
6. On the https URL, install the app on an Android phone and an iPhone, turn on airplane mode and reload to see the offline page. After a later deploy, reopen the app and check the Refresh notice.
7. Keep it running until 31 January 2027.

## Keep-alive
A free Render service sleeps after 15 minutes without traffic. To reduce this, a cron-job.org job is configured to send a GET to `/favicon.ico` every 10 minutes. This is best effort, not an uptime guarantee. Do not ping `/healthz`. Free instance hours (750 a month) are shared by all free services in the Render workspace.
