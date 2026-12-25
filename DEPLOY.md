# Deploying Twiggy Genie

Not deployed yet -- these are the configs and steps to do it whenever you're
ready. Needs your own accounts (Render or Railway for the backend, Vercel for
the frontend); Postgres is already on Neon.

## Backend (Render)

`render.yaml` at the repo root is a Render Blueprint.

1. Push this repo to GitHub (already done).
2. On [render.com](https://render.com): New -> Blueprint -> pick this repo. Render reads `render.yaml` and creates the service.
3. Set the `sync: false` env vars in the Render dashboard (not committed, for obvious reasons):
   - `DATABASE_URL` -- your Neon connection string
   - `MCP_ISSUER_URL` -- set this to the Render service's own public URL once you have it (e.g. `https://twiggy-backend.onrender.com`)
   - `GROQ_API_KEY` -- your Groq key
4. Deploy. Then run the seed script once against the deployed DB (either via Render's shell, or locally with `DATABASE_URL` pointed at Neon):
   ```bash
   cd backend && source .venv/bin/activate && python -m app.seed
   ```
   (Idempotent -- safe to re-run.)
5. Confirm `https://<your-render-url>/health` returns `{"status":"ok"}` and `https://<your-render-url>/mcp` is reachable.

Railway works the same way without the blueprint: New Project -> Deploy from GitHub -> set root directory to `backend` -> same env vars -> start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

## Frontend (Vercel)

`frontend/vercel.json` is already set up for a Vite SPA.

1. On [vercel.com](https://vercel.com): New Project -> import this repo -> set **Root Directory** to `frontend`.
2. Framework preset: Vite. Build command `npm run build`, output `dist` (both already in `vercel.json`).
3. Env var: `VITE_API_URL` = your deployed backend URL (from the Render/Railway step above).
4. Deploy. Visit the Vercel URL, sign up, and chat with Genie.

## After deploying

- Update this repo's README with the live links.
- Re-check in an incognito window (per the submission checklist).
- `MCP_ISSUER_URL` on the backend should match its own public URL for the MCP auth metadata to be internally consistent, though it isn't checked against incoming requests unless `validate_token_resource` is enabled (it isn't, by default here).
