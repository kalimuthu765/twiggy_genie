# Twiggy Genie

Order food from any MCP-capable AI assistant (Claude, Cursor, ChatGPT) or
from Twiggy's own agent, Genie — built for the India AI Open Round 2 brief.

**Live**: [frontend-sable-one-99.vercel.app](https://frontend-sable-one-99.vercel.app) ·
backend/MCP at [twiggy-backend-production-9910b3f5.up.railway.app](https://twiggy-backend-production-9910b3f5.up.railway.app)
(`/mcp` for MCP clients, `/health` for a liveness check). Test login:
`demo@twiggygenie.com` / `demopass123`. Genie's live chat depends on a
free-tier Groq key that may be rate-limited at any given moment -- see
[Known limitations](#known-limitations-groq-free-tier-rate-limits) below;
the REST API and MCP server don't depend on Groq and are unaffected.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the system diagram, data model and
trade-offs, and [DEPLOY.md](DEPLOY.md) for how it's deployed (Railway +
Vercel) and how to redeploy it.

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

Open `http://localhost:5173`, sign up with a diet/allergens/budget/city, and chat.

Genie's agent (`backend/app/agent.py`) needs a Groq API key for tool-calling --
set `GROQ_API_KEY` in `backend/.env` (get one free at console.groq.com). It
calls the exact same tool implementations as the MCP server
(`app/tool_impl.py`, on top of `app/commerce.py`), just in-process instead of
over `/mcp`, so guardrails behave identically either way.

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

### Test login

`python -m app.seed` also creates one ready-made account (veg, allergic to
peanut, Bengaluru, ₹500 budget) -- log into Genie (locally at
`http://localhost:5173`, or live at the link at the top of this README) with:

- **Email**: `demo@twiggygenie.com`
- **Password**: `demopass123`

## Connecting an MCP client

The MCP server speaks Streamable HTTP at `/mcp` and requires a bearer token
per request (same JWTs as the REST API). Point Claude Desktop, Cursor, or
MCP Inspector at:

- URL: `https://twiggy-backend-production-9910b3f5.up.railway.app/mcp` (live) or `http://localhost:8000/mcp` (local)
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
`Authorization: Bearer <token>` header. Also verified directly with the
official `mcp` Python SDK's own client over the real protocol --
`initialize`, `list_tools`, `call_tool` for all 8 tools, including the
guardrail and confirmation-flow error paths.

Tools exposed: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`,
`preview_order`, `place_order`, `track_order`, `cancel_order`.

## Tests

```bash
cd backend && source .venv/bin/activate
pytest tests/ -v
```

Unit tests for the pure guardrail logic (`app/guardrails.py`: diet hierarchy,
allergen matching, ETA/haversine, open-hours wraparound), the agent's
injection defense (`app/agent._strip_for_llm`), and the eval harness's own
grading logic (`evals/run_evals.grade`) -- no DB or network required, so
they run in about a second.

## Evals (M6)

```bash
cd backend && source .venv/bin/activate
python -m evals.run_evals            # first 25 of the 40 sample intents
python -m evals.run_evals --n 40     # all of them
```

Runs each intent through the real stack end to end (`/api/eval/token` ->
`/api/chat` -> Groq agent -> tools -> Postgres) and grades it against its
`expect` block from `dataset/intents.json` -- diet/allergen correctness,
budget limits, confirm-before-order, clarifying questions, and the
restaurant-description prompt injection. Writes a full per-intent trace to
`evals/results.json` (committed) and prints a summary. See [Eval
results](#eval-results-m6) below for the numbers from the last run.

## Feature status

| Area | Status |
|---|---|
| Auth + profile (M1) | ✅ |
| Commerce API: search/menu/cart/orders + lifecycle simulator (M2) | ✅ |
| MCP server, 8 tools, confirmation flow (M3) | ✅ |
| Genie agent: multi-turn, clarify, confirm-before-order (M4) | ✅ |
| Guardrails in code: diet/allergen/budget/injection (M5) | ✅ |
| Evals script, 25+ intents (M6) | ✅ (96% success last clean run -- see [Eval results](#eval-results-m6)) |
| Streaming + tool trace (G1) | ✅ (word-chunked streaming of the final reply; tool calls/results shown live as they happen) |
| Preference memory (G2) | ⬜ |
| Live tracking push (G3) | ⬜ |

## Eval results (M6)

**Last full clean run — 25/25 intents, 96% success (24/25):**

| Metric | Value |
|---|---|
| Intents run | 25 |
| Success rate | 96% (24/25) |
| Avg tool calls / intent | 2.28 |
| Avg latency / intent | 42.0s |
| Total tokens | 201,087 |
| Constraint violations | `asks_clarifying_question` × 1 |

The one failure (intent #11, "make it two" as a cold-open message) turned
out to be a bug, not a model mistake -- see [An eval failure, and what
changed](ARCHITECTURE.md#an-eval-failure-and-what-changed) in
ARCHITECTURE.md. Fixed it (`max_retries=1` -> `3` on the Groq client), then
hit a second, harder limit on the very next verification run: this free key
is also capped at **100 requests/day**, independent of the per-minute token
cap below, and today's testing had already spent that budget. That run's
raw (mostly-429) trace is committed as
`backend/evals/results_rpd_exhausted.json` as honest evidence of the cap
itself, rather than reporting fabricated numbers; `backend/evals/results.json`
holds whichever run completes next once the daily quota resets. The fix
itself (and every other behavior described in this README) was verified
plenty of times over via the many individual chat requests run manually
throughout development -- it's specifically *re-running all 25 back-to-back*
that this free key can no longer do today.

## Known limitations: Groq free-tier rate limits

The `GROQ_API_KEY` used for Genie's agent is on Groq's free tier, which caps
two independent things:

- **8,000 tokens/minute**, org-wide, regardless of model. A single ordering
  conversation (search + menu + add + preview, each round-trip resending the
  growing message history) can approach that ceiling, especially for
  multi-restaurant comparisons; `app/agent.py` strips verbose/untrusted
  fields (notably `description`) from what's sent back to the model to stay
  well under it.
- **100 requests/day**, org-wide. Much harder to work around during active
  development/grading -- every manual chat message and every eval run spends
  from the same budget. See [Eval results](#eval-results-m6) above for where
  this actually bit during this build.

The OpenAI client's built-in retry (`max_retries=3`) absorbs transient
`429`s on the per-minute cap; nothing absorbs the daily one except waiting
for it to reset or upgrading to Groq's paid Dev Tier, which removes both
ceilings -- nothing else about the integration changes.

## AI usage log

This project was built with Claude Code (Anthropic) as a pair-programming
assistant: scaffolding the FastAPI backend, SQLAlchemy models, MCP server,
guardrail logic, the Genie frontend, and the eval harness, with the author
reviewing and directing each step. See commit history for the day-by-day
breakdown.
