<!--
  Frontend project documentation
  Records how to start the dev server, proxy configuration, and environment variables for deployment
-->

# Shopkeeper Agent Frontend

The query-chat frontend that pairs with the `shopkeeper-agent` backend. Tech stack: React + Vite + Tailwind CSS + pnpm.

## Getting Started

```bash
cd frontend
pnpm install
pnpm dev
```

By default, the dev proxy forwards `/api` to `http://127.0.0.1:8000`, matching the backend's `POST /api/query` SSE endpoint.

To change the backend address:

```bash
cp .env.example .env
```

Then adjust:

```bash
VITE_DEV_PROXY_TARGET=http://127.0.0.1:8000
```

If the frontend and backend are deployed on different domains, you can set:

```bash
VITE_API_BASE_URL=http://127.0.0.1:8000
```
