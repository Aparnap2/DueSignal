# DueSignal — System Design

## Modular Monolith Components
- **API Layer (`backend/app/api/v1/`):** FastAPI routers for health, invoices, dashboard, emails, promises, disputes, followups/drafts, and audit events.
- **Core (`backend/app/core/`):** Startup-validated Pydantic `Settings`, injectable `Clock` (`SystemClock`/`FixedClock`), SQLAlchemy 2.0 `SessionLocal`, `RequestContext` tenant/RBAC guard, and `structlog` JSON logging.
- **Domain Services (`backend/app/services/`):**
  - `invoices/csv_import.py`: UTF-8 CSV validation, minor-unit normalization, duplicate detection, private file persistence.
  - `aging/service.py`: Deterministic overdue days, aging buckets, and reminder eligibility.
  - `classification/`: Provider abstraction + Pydantic schema validation + safe fallback to `UNCERTAIN`.
  - `matching/service.py`: Exact invoice-reference matching + manual human confirmation.
  - `promises/service.py`: Payment promise tracking + verification tasks.
  - `disputes/service.py`: Dispute lifecycle + automatic reminder pause/restore.
  - `followups/`: Eligibility rules, draft generation, approval gates, and `SimulatedEmailDeliveryAdapter`.
  - `audit/service.py`: Append-only `AuditEvent` recording.
