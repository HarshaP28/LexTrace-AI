# Deployment Guide — LexTrace AI

## 1. Local Docker Compose (Single Command)

```bash
cp .env.example .env
docker compose up --build
```
- Frontend (Nginx): **http://localhost:3000** (proxies `/api/*` → backend container).
- Backend (FastAPI): internal port `8000` with healthcheck at `/api/health`.
- Persistent volume `lextrace_data` mounts `/app/data/storage` (SQLite DB, user uploads, vector index, cached ONNX model).

> **Note:** On the development laptop inspected for this build, Docker Desktop was not installed. Install Docker Desktop (WSL 2 backend on Windows) before running `docker compose up --build` locally.

## 2. Cloud Hosting (Render / Railway / Fly.io)

Recommended low-cost setup (512 MB–1 GB RAM is plenty — no PyTorch!):

1. **Deploy Backend (`backend/Dockerfile`):**
   - Attach a **persistent disk/volume** mounted at `/app/data/storage` (min 1 GB).
   - Set environment variables:
     - `APP_ENV=production`
     - `APP_SECRET_KEY=<random 48-char secret>`
     - `CORS_ORIGINS=https://your-frontend-domain`
     - `SESSION_COOKIE_SECURE=true`
     - `SEED_ADMIN_EMAIL=<your-email>`
     - `SEED_ADMIN_PASSWORD=<strong-password>`
     - `EMBEDDING_ENABLED=true`
     - `LLM_PROVIDER=extractive` (or `gemini` + `GEMINI_API_KEY`)
   - Health check path: `/api/health`.
2. **Deploy Frontend (`frontend/`):**
   - Build command: `npm ci && npm run build`
   - Output dir: `dist/`
   - Proxy `/api/*` to the backend URL (or deploy `frontend/Dockerfile` with `nginx.conf` updated to the backend host).
3. **Post-Deploy Verification Checklist:**
   - `GET /api/ready` returns `{"ready": true, "corpus": {"documents": 4, "sections_and_rules": 201}}`.
   - Log in, create a matter & thread, restart the container, confirm data persists.
   - Verify `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY` headers.
   - Change or delete the default demo account.

## 3. Clean Uninstall

```bash
docker compose down -v --rmi local
```
For local venv installs, delete `backend\.venv`, `frontend\node_modules`, `frontend\dist`, and `data\storage`.
