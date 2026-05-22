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
PAPERMIND_DATABASE_PATH=/data/tokens.db
PAPERMIND_UPLOAD_DIR=/data/uploads
PAPERMIND_CACHE_DIR=/data/cache
```

The backend listens on the platform-provided `PORT` variable and exposes `/health`.

The app still uses SQLite for guest tokens and usage logs. For production, choose a host with a persistent disk mounted at `/data`, or expect token state to reset on redeploy.

## Frontend

Set this Netlify environment variable before deploying:

```env
VITE_API_BASE_URL=https://your-backend.example.com
```

The included `netlify.toml` builds the frontend from `frontend/` and publishes `frontend/dist`.
