# DueSignal

**Receivables Operations · AI-assisted · Human-controlled**

> Every overdue invoice has a next action.

DueSignal is an accounts receivable operations desk for small B2B agencies. It consolidates invoice aging, customer email intelligence, payment promise tracking, dispute handling, follow-up draft generation, human approval queues, and an append-only audit trail.

> **Synthetic Demo Notice:** V1 operates on synthetic invoice and email datasets with simulated email delivery. No real customer emails are sent and no autonomous financial state changes occur.

## Tech Stack

- **Frontend:** Next.js 15+ (App Router), TypeScript (strict), Tailwind CSS (`apps/web`)
- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic (`backend`)
- **Database & Queue:** PostgreSQL 16, Redis 7 + Celery
- **Testing & Quality:** Pytest, Ruff, Mypy (`--strict`), Playwright

## Quick Start (Docker Compose)

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
2. Start all services:
   ```bash
   docker compose up --build
   ```
3. Verify health:
   - Backend API: `http://localhost:8000/health`
   - Frontend UI: `http://localhost:3000`

## Local Development (Without Full Compose)

Start PostgreSQL alone (low-RAM friendly):
```bash
bash scripts/start_db.sh
```

Run backend checks and server:
```bash
cd backend
uv sync
uv run alembic upgrade head
uv run ruff check .
uv run mypy app
uv run pytest
uv run uvicorn app.main:app --reload --port 8000
```

Run frontend checks and dev server:
```bash
cd apps/web
pnpm install
pnpm typecheck
pnpm dev
```

Stop PostgreSQL when done:
```bash
bash scripts/stop_db.sh
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [ADR 001: Modular Monolith](docs/ADR/001-modular-monolith.md)
- [ADR 002: AI Boundaries](docs/ADR/002-ai-boundaries.md)
- [ADR 003: Email Delivery Adapter](docs/ADR/003-email-delivery-adapter.md)
