# DueSignal — Data Model

All entities are tenant-scoped via `tenant_id` (UUID foreign key to `tenants.id`). Money is stored in integer minor units (`amount_minor`, `BigInteger`) and exposed as quantized `Decimal` (`0.01`). Dates (`issue_date`, `due_date`, `promised_date`) are SQL `DATE`; timestamps are timezone-aware UTC `TIMESTAMPTZ`.

## Core Tables (`backend/app/models/core.py`)
- `tenants`, `users` (`uq_users_tenant_email`)
- `customers` (`uq_customers_tenant_email`)
- `import_batches` (tracks CSV `file_hash`, counts, and `storage_path`)
- `invoices` (`uq_invoices_tenant_number`, `amount_minor`, `status`)
- `email_messages` (`uq_email_tenant_provider_msg`, `review_status`)
- `invoice_email_links` (`uq_invoice_email_link`, `match_method`, `confirmed_by_human`)
- `classifications` (`category`, `confidence`, `evidence` JSONB, `requires_human_review`)
- `payment_promises` (`promised_date`, `status`, `confirmed_at`)
- `disputes` (`category`, `status`, `resolution_notes`, `resolved_at`)
- `follow_up_tasks` (`action_type`, `due_at`, `status`)
- `email_drafts` (`approval_status`, `approved_by_id`, `simulated_sent_at`)
- `audit_events` (append-only, no update/delete endpoints)
