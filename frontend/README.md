# Genie (frontend)

React + Vite chat UI. Talks to `/api/auth`, `/api/cart`, and the streaming
`/api/chat` endpoint (Server-Sent Events) on the backend -- see the top-level
[README](../README.md) for setup and [ARCHITECTURE.md](../ARCHITECTURE.md)
for how the agent loop works.

```bash
npm install
cp .env.example .env.local
npm run dev
```

- `src/Login.jsx` — signup/login with diet/allergens/budget/city.
- `src/Chat.jsx` — message list with a live tool-call trace (🔧 called / ✓ result) and a streamed reply.
- `src/CartPanel.jsx` — live cart + most recent order status.
- `src/api.js` — REST calls plus `streamChat()`, which parses the backend's SSE stream.
