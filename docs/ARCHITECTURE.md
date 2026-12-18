# DueSignal Architecture

## Overview

DueSignal V1 is implemented as a **modular monolith**: a single FastAPI backend organized into domain service modules (`invoices`, `aging`, `email`, `matching`, `classification`, `promises`, `disputes`, `followups`, `audit`), backed by PostgreSQL and Redis/Celery, paired with a Next.js TypeScript frontend.

## Implemented Foundation (Phase 0)

- `backend/app/core/config.py`: Startup-validated Pydantic `Settings`
- `backend/app/core/clock.py`: Injectable `Clock` (`SystemClock` / `FixedClock`) for deterministic business-date calculations
- `backend/app/core/database.py`: SQLAlchemy 2.0 engine, `SessionLocal`, and health check
- `backend/app/core/logging.py`: Structured JSON logging via `structlog`
- `backend/app/api/v1/health.py`: `/health` and `/api/v1/health` readiness/liveness endpoints
- `backend/migrations/`: Alembic migration environment
- `apps/web/`: Next.js App Router scaffold with TypeScript strict mode

## Planned Domain Modules (Phases 1–5)

- **Phase 1:** Tenant, User, Customer, Invoice models; CSV import + schema validation + idempotency; deterministic aging engine; invoice dashboard.
- **Phase 2:** Email ingestion adapter; LLM provider abstraction; structured classification + confidence/evidence; invoice matching; manual review queue.
- **Phase 3:** Payment promises, disputes, and follow-up eligibility rules.
- **Phase 4:** Next-action rules engine, draft generation, human approval workflow, simulated delivery adapter, and append-only audit events.
- **Phase 5:** Complete operational dashboard and queues.
