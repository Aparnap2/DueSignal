# DueSignal — Deployment Guide

## Prerequisites
- Docker & Docker Compose v2+
- Configured `.env` (copied from `.env.example`, with a strong `SECRET_KEY` and `AUTH_DISABLED_FOR_DEMO=false` in production)

## Docker Compose Deployment
```bash
cp .env.example .env
docker compose up --build -d
docker compose exec backend uv run alembic upgrade head
```

## Ports (Configurable via `.env`)
- Frontend UI: `3000`
- Backend API: `8000`
- PostgreSQL: `DUESIGNAL_PG_PORT` (default `5433`)
- Redis: `DUESIGNAL_REDIS_PORT` (default `6380`)
