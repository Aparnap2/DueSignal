# DueSignal — Security Checklist

- **Tenant Isolation:** Every query and mutation filters by `tenant_id` resolved from `RequestContext`; cross-tenant IDs return `404 Not Found`.
- **RBAC:** `require_roles(UserRole.ADMIN, UserRole.OPERATOR)` protects all state-changing endpoints (CSV import, classification, matching, promises, disputes, draft generation/approval/rejection/simulated-send). `viewer` receives `403 Forbidden`.
- **Secrets & Config:** `.env` is gitignored; `Settings.validate_secret_key_in_prod` fails fast if the default dev key is used in `staging` or `production`.
- **Upload Safety:** Non-`.csv` files, empty files, and invalid UTF-8 are rejected; filenames are sanitized (`_safe_filename`) and stored under tenant-scoped private storage (`UPLOAD_STORAGE_DIR`).
- **AI Safety:** LLM outputs are validated with Pydantic (`ClassificationOutput`); invalid JSON or missing fields safely fall back to `UNCERTAIN` + `requires_human_review=True`. AI never modifies invoice payment status or sends emails.
- **Audit Integrity:** `audit_events` is append-only; no `PUT`, `PATCH`, or `DELETE` endpoints exist.
