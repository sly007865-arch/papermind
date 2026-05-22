# PaperMind Deployment

PaperMind uses a Vite frontend and a FastAPI backend. Deploy them as two services:

- Netlify hosts the frontend.
- A Python container host runs the backend.

## Backend

Deploy the `backend` directory as a Docker service.

Required environment variables:

```env
PAPERMIND_ADMIN_PASSWORD=change-me
PAPERMIND_MINIMAX_KEY=your-minimax-key
PAPERMIND_LLAMA_KEY=your-llamacloud-key
PAPERMIND_CORS_ORIGINS=https://your-site.netlify.app

# Recommended on Render Free, Supabase/Neon/Postgres-compatible.
PAPERMIND_DATABASE_URL=postgresql://user:password@host:5432/database?sslmode=require

# SQLite fallback paths. Use these only when not using Postgres.
PAPERMIND_DATABASE_PATH=/data/tokens.db
PAPERMIND_UPLOAD_DIR=/data/uploads
PAPERMIND_CACHE_DIR=/data/cache
```

The backend listens on the platform-provided `PORT` variable and exposes `/health`.

For Render Free, use `PAPERMIND_DATABASE_URL` with an external Postgres database. This lets local `start.bat` and the deployed Render backend share the same landlord config, guest tokens, quotas, and usage logs.

If `PAPERMIND_DATABASE_URL` is not set, the app falls back to SQLite. In that mode, choose a host with a persistent disk mounted at `/data`, or expect token state to reset on redeploy.

## Frontend

Set this Netlify environment variable before deploying:

```env
VITE_API_BASE_URL=https://your-backend.example.com
```

The included `netlify.toml` builds the frontend from `frontend/` and publishes `frontend/dist`.
