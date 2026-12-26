# Apply-Maxx

Evidence-first career workspace. The Vite + React + TypeScript web client is in `src/`; the FastAPI + SQLAlchemy service is in `backend/`.

- **Live Frontend**: https://apply-maxx-3dxg.vercel.app/

## Local startup

1. Copy `.env.example` to `.env` and set a unique `AUTH_SECRET`.
2. Start PostgreSQL, MinIO, and Redis:
   ```sh
   docker compose up -d --wait
   ```
   (Optional) Include Temporal server: `docker compose --profile temporal up -d`
3. Run database migrations against PostgreSQL:
   ```sh
   uv run alembic upgrade head
   ```
4. Start the API server:
   ```sh
   uv run uvicorn backend.app.main:app --reload
   ```
   (Optional) Start a single Temporal worker: `uv run python -m backend.app.temporal_worker`
5. Start the web client:
   ```sh
   npm run dev
   ```

## Production deployment architecture

- **Frontend (Vercel)**:
  - Framework preset: `Vite`
  - Build command: `npm run build`
  - Output directory: `dist`
  - Environment variable: `VITE_API_BASE_URL=https://api.your-domain.com` (public API URL; never place backend secrets in `VITE_*` variables)
  - SPA routing: configured in `vercel.json`
- **Backend (Separate Python host, e.g. Render / Railway / Fly / ECS)**:
  - Explicit pre-start migration step: `uv run alembic upgrade head`
  - Production startup command: `uv run uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}`
  - Health check: `GET /health`
  - Required env vars (Backend host only — never put in Vercel):
    - Core: `APP_ENV=production`, `APP_URL=https://apply-maxx-3dxg.vercel.app`, `AUTH_SECRET`, `DATABASE_URL` (PostgreSQL with connection pooling), `REDIS_URL`, `STORAGE_ENDPOINT`, `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`
    - LLM: `AI_PROVIDER=gemini`, `AI_MODEL=gemini-2.0-flash`, `GEMINI_API_KEY`, optional `AI_FALLBACK_PROVIDER=groq` + `GROQ_API_KEY` (or `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`)
    - Job aggregators: `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `ADZUNA_COUNTRY=in`, `JOOBLE_API_KEY`, `JOOBLE_LOCATION=India`
  - Optional Temporal worker (run **one** dedicated worker process/replica unless scaling intentionally): `uv run python -m backend.app.temporal_worker`

## Typography (Roobert)

The UI uses `--font-sans: 'Roobert', 'Plus Jakarta Sans', ...` (`Plus Jakarta Sans` and `JetBrains Mono` are loaded via Google Fonts). If you have a licensed Roobert webfont, place `Roobert-Regular.woff2`, `Roobert-Medium.woff2`, and `Roobert-SemiBold.woff2` in `public/fonts/` and add `@font-face` rules in `src/styles.css`.

## Infrastructure management

- Inspect status: `docker compose ps`
- Stop services (keep data): `docker compose stop`
- Reset local volumes (destroys local dev data): `docker compose down -v`

## Verification

- Backend lint & tests: `uv run ruff check backend && uv run pytest -v`
- Frontend lint & build: `npm run lint && npm run build`
- API client tests: `node --test tests/api_client.test.ts`
- End-to-end tests: `npx playwright test`
