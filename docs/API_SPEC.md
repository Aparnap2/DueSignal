# DueSignal — API Specification (`/api/v1`)

All endpoints require `X-Tenant-ID` (defaults to demo tenant when `AUTH_DISABLED_FOR_DEMO=true`) and enforce `X-User-Role` (`admin`, `operator`, `viewer`).

| Method | Endpoint | Purpose |
| ------ | -------- | ------- |
| `GET` | `/health`, `/api/v1/health` | Liveness & PostgreSQL readiness |
| `POST` | `/api/v1/invoices/import` | Multipart CSV import with row-level errors |
| `GET` | `/api/v1/invoices` | Search/filter/paginate invoices with aging |
| `GET` | `/api/v1/invoices/{id}` | Invoice detail + linked activity |
| `GET` | `/api/v1/dashboard/summary` | Aging buckets & queue metrics |
| `POST` | `/api/v1/emails/ingest` | Idempotent email ingestion |
| `GET` | `/api/v1/emails/review-queue` | Unmatched/uncertain email queue |
| `POST` | `/api/v1/emails/{id}/classify` | Classify & attempt deterministic match |
| `POST` | `/api/v1/emails/{id}/match` | Manually link email to invoice |
| `GET` | `/api/v1/promises` | List payment promises |
| `POST` | `/api/v1/promises` | Create/confirm promise |
| `POST` | `/api/v1/promises/{id}/confirm` | Confirm unconfirmed promise |
| `GET` | `/api/v1/disputes` | List disputes |
| `POST` | `/api/v1/disputes` | Open dispute (pauses reminders) |
| `POST` | `/api/v1/disputes/{id}/resolve` | Resolve dispute & recalculate status |
| `GET` | `/api/v1/followups/tasks` | List follow-up tasks |
| `GET` | `/api/v1/drafts` | List follow-up drafts |
| `POST` | `/api/v1/followups/{invoice_id}/draft` | Generate draft for eligible invoice |
| `POST` | `/api/v1/drafts/{id}/approve` | Approve draft (admin/operator only) |
| `POST` | `/api/v1/drafts/{id}/reject` | Reject draft with reason |
| `POST` | `/api/v1/drafts/{id}/simulate-send` | Simulate delivery of approved draft |
| `GET` | `/api/v1/audit-events` | Read-only append-only audit history |
