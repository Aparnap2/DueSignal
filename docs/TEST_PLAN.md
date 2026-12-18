# DueSignal — Test Plan

## Automated Test Suites (`backend/tests/`)
- `test_health.py`: Health endpoint liveness and degraded DB handling.
- `test_aging.py`: Aging boundary conditions (0, 1, 30, 31, 60, 61, 90, 91 days), paid exclusion, disputed visibility/ineligibility, and Decimal minor-unit precision.
- `test_csv_import.py`: Valid CSV import, missing columns, invalid/negative amounts, invalid dates, row-level isolation, idempotent re-import, cross-tenant isolation, and non-CSV rejection.
- `test_email_intelligence.py`: Idempotent email ingestion, classification categories, ambiguous/sender-only routing to manual review, invalid JSON/missing fields/unsupported dates fallback, manual match auditing, and cross-tenant email isolation.
- `test_workflows.py`: Promise creation/confirmation/past-date handling, dispute pause & resolution, follow-up eligibility, draft approval/rejection/simulated-send gates, RBAC (`viewer` 403), and immutable audit trail.
- `test_ai_evaluation.py`: Per-category precision, recall, F1, false invoice matches, and ambiguity handling against `fixtures/expected/email_eval_labels.json`.
- `test_e2e_workflow.py`: Full end-to-end workflow across 100 synthetic invoices and 65 synthetic emails.
