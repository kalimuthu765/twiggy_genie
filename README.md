# Twiggy Genie

Order food from any MCP-capable AI assistant (Claude, Cursor, ChatGPT) or
from Twiggy's own agent, Genie — built for the India AI Open Round 2 brief.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the system diagram, data model and
trade-offs.

## Repo layout

```
backend/     FastAPI commerce API + MCP server (Streamable HTTP, /mcp)
frontend/    Genie web agent (React)
dataset/     Provided restaurants/dishes/intents (seeded into Postgres)
```

## Setup

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in DATABASE_URL (Postgres) and JWT_SECRET
python -m app.seed     # loads dataset/restaurants.json + dishes.json
uvicorn app.main:app --reload --port 8000
```

API docs at `http://localhost:8000/docs`.

### Frontend (Genie)

```bash
cd frontend
npm install
cp .env.example .env.local   # VITE_API_URL=http://localhost:8000
npm run dev
```

## Getting a test token

Two ways to get a bearer token for the MCP server (`/mcp`):

1. **Eval/test token** (required by the grading contract) — creates a fresh
   user with the given profile, no signup needed:

   ```bash
   curl -X POST http://localhost:8000/api/eval/token \
     -H "Content-Type: application/json" \
     -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
   ```

   Response: `{"token": "..."}` — use as `Authorization: Bearer <token>` against `/mcp`.

2. **Signup/login** (for using Genie as a real user):

   ```bash
   curl -X POST http://localhost:8000/api/auth/signup \
     -H "Content-Type: application/json" \
     -d '{"email":"you@example.com","password":"changeme","city":"Bengaluru","diet":"veg","allergens":[],"budget":1000}'
   ```

## Connecting an MCP client

The MCP server speaks Streamable HTTP at `/mcp` and requires a bearer token
per request (same JWTs as the REST API). Point Claude Desktop, Cursor, or
MCP Inspector at:

- URL: `https://<your-deployed-backend>/mcp` (or `http://localhost:8000/mcp` locally)
- Transport: Streamable HTTP
- Auth: `Authorization: Bearer <token from /api/eval/token or /api/auth/login>`

Claude Desktop config (`claude_desktop_config.json`) example:

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "http://localhost:8000/mcp",
      "headers": { "Authorization": "Bearer <your token>" }
    }
  }
}
```

MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
```

then connect to `http://localhost:8000/mcp` (Streamable HTTP) with the same
`Authorization: Bearer <token>` header. (Verified in this environment using
the official `mcp` Python SDK's own client over the real protocol --
`initialize`, `list_tools`, `call_tool`, including the guardrail and
confirmation-flow error paths -- since Node/`npx` wasn't available here;
Inspector itself talks the identical Streamable HTTP protocol.)

Tools exposed: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`,
`preview_order`, `place_order`, `track_order`, `cancel_order`.

## Feature status

| Area | Status |
|---|---|
| Auth + profile (M1) | ✅ |
| Commerce API: search/menu/cart/orders + lifecycle simulator (M2) | ✅ |
| MCP server, 8 tools, confirmation flow (M3) | ✅ |
| Genie agent: multi-turn, clarify, confirm-before-order (M4) | 🚧 |
| Guardrails in code: diet/allergen/budget/injection (M5) | ✅ |
| Evals script, 25+ intents (M6) | 🚧 |
| Streaming + tool trace (G1) | 🚧 |
| Preference memory (G2) | ⬜ |
| Live tracking push (G3) | ⬜ |

## AI usage log

This project was built with Claude Code (Anthropic) as a pair-programming
assistant: scaffolding the FastAPI backend, SQLAlchemy models, MCP server,
guardrail logic, the Genie frontend, and the eval harness, with the author
reviewing and directing each step. See commit history for the day-by-day
breakdown.
