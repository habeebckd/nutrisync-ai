# Deployment

## Local
```bash
cp .env.example .env   # fill JWT_SECRET and FIELD_ENCRYPTION_KEY
docker compose up --build
# API http://localhost:8000/api/docs  ·  Web http://localhost:5173
# The migrate service creates tables and seeds sample foods on start.
```

## Production (outline)
- Containers: `api` (uvicorn, 2+ workers behind a reverse proxy with TLS), `web` (static build via nginx/CDN), managed PostgreSQL with daily backups + PITR, managed Redis.
- Secrets from the platform secret store; never in images.
- Run `alembic upgrade head` as a release step.
- Run exactly one `python -m app.worker`: push reminders, account cleanup.
- Push reminders need HTTPS and the `VAPID_*` settings (`python -m app.services.push` makes the keys).
- Photo and receipt reading needs `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`.
- Backups: daily snapshot, 30-day retention; restore drill quarterly (documented in RELEASE_CHECKLIST).
