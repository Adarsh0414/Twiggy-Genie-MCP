# Changelog

## 26 Dec 2026
- Search ignores descriptive words and also matches cuisine; prompt updated. Eval task success went from 60% to 85% under the same scoring rule.
- The order simulator stops querying the database when no order is active, so a hosted database can sleep.
- Deployed to Render (Docker) with Neon PostgreSQL; production web app and MCP smoke test checked.
- Docs updated for the deployment, with a demo login.

## 25 Dec 2026
- PWA: manifest, icons, service worker, offline page, update notice, Install button, floating Genie.
- Budget fix: a chat budget no longer outlives its chat; optional Profile order limit added (migration `d7f3b2a91c45`). Login page redesigned.
- Six arcade games and contextual loading animations.
- Visual overhaul: Home, chat, Browse, Profile and Game Zone; display names for 57 restaurants; nickname and greeting; account deletion (migration `c5a9e2f17d30`). Settings page removed.

## 24 Dec 2026
- Core build: rules, database, auth, search, cart, orders, MCP server, Genie agent, React UI, evaluation.
- UI redesign, order history hiding (migration `b4e8d1a9c602`), price bands, images and mascot.
