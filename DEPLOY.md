# Deploying Twiggy Genie

**Currently deployed:**
- Backend + MCP server: [twiggy-backend-production-9910b3f5.up.railway.app](https://twiggy-backend-production-9910b3f5.up.railway.app) (Railway)
- Frontend: [frontend-sable-one-99.vercel.app](https://frontend-sable-one-99.vercel.app) (Vercel)
- Database: Neon Postgres (same instance used in local dev)

Originally planned for Render (`render.yaml` is still here as an alternative),
but Render requires a card on file before creating *any* service, even free
tier -- switched to Railway, which didn't.

## Backend (Railway)

```bash
cd backend
railway login                      # browser or device-code flow
railway init --name twiggy-backend
railway variable set "DATABASE_URL=..." "JWT_SECRET=..." "GROQ_API_KEY=..." # etc, see .env.example for the full list
railway up                         # uploads this directory and deploys it
railway domain                     # generates a public *.up.railway.app URL
railway variable set "MCP_ISSUER_URL=<the domain from above>"
railway redeploy -y
```

Railway's Nixpacks builder auto-detects the Python app and runs `Procfile`'s
`web:` command. No GitHub connection needed -- `railway up` uploads the
local directory directly, which also means `railway up` is how you redeploy
after making changes (there's no git-push auto-deploy configured here).

**Gotcha that actually happened**: don't build the variable-set command with
`source .env` in bash. The Neon connection string contains an unescaped `&`
(`...?sslmode=require&channel_binding=require`), which bash's job control
backgrounds mid-line -- the assignment silently runs in a forked subshell
and never reaches the parent environment, so `$DATABASE_URL` is empty by the
time you reference it. Read `.env` in Python (or any non-shell parser)
instead, as `backend/evals/run_evals.py`-style code already does elsewhere
in this repo.

## Frontend (Vercel)

```bash
cd frontend
vercel login                                    # browser or device-code flow
vercel link --yes                               # creates/links a project
vercel env add VITE_API_URL production          # paste the Railway backend URL
vercel deploy --prod --yes
```

`vercel.json` already sets the Vite build command/output directory. Vercel
tried to auto-connect the GitHub repo on `link` and failed (needs a GitHub
login connection in the account's dashboard first) -- harmless, since
`vercel deploy` uploads the local directory directly and doesn't need it.

## A real bug this surfaced: MCP rejected the production domain

`mcp_server.streamable_http_app()` auto-enables DNS-rebinding protection
(Host-header allowlisting) whenever its `host` parameter is one of
`127.0.0.1` / `localhost` / `::1` -- which is also its *default* when you
don't pass `host` explicitly, regardless of where the server is actually
running. Locally this is invisible (the default matches reality); deployed,
every request legitimately carrying the real Railway hostname in its Host
header got `421 Invalid Host header`, including from this repo's own MCP
client tests. `app/main.py` now builds `TransportSecuritySettings` itself,
with `allowed_hosts` derived from `MCP_ISSUER_URL` (plus `localhost` for
local dev) -- so the protection stays on, just scoped to the host that's
actually valid, instead of being silently disabled or silently wrong.

## After deploying

- Re-check in an incognito window (per the submission checklist) -- done above.
- `python -m app.seed` only needs to run once per database; it already ran against the shared Neon instance both runs use.
- If you rotate `GROQ_API_KEY` (e.g. the free-tier daily cap resets or you switch keys), update it with `railway variable set "GROQ_API_KEY=..."` and `railway redeploy -y`.
