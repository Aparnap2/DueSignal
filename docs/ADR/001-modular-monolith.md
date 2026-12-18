# ADR 001: Modular Monolith Architecture

**Status:** Accepted  
**Date:** 2026-12-18

## Context

DueSignal V1 needs to deliver a reliable, auditable accounts receivable workflow (CSV ingestion, aging, email classification, promise/dispute tracking, draft approval, and audit logging) with a small operational footprint and fast iteration.

## Decision

Keep the backend as a **modular monolith** in FastAPI (`backend/app/services/*`), using PostgreSQL as the single relational store and Redis/Celery for asynchronous background jobs. Do not introduce microservices, Kafka, Kubernetes, or Temporal in V1.

## Consequences

- **Positive:** Transactional integrity across state transitions (e.g., invoice + dispute + audit event in one DB transaction), simple local Docker setup, straightforward end-to-end testing.
- **Negative:** Module boundaries must be enforced by code organization and conventions rather than network boundaries.
