# DueSignal — Operations Runbook

## Health & Diagnostics
- Check API & DB readiness: `curl -s http://localhost:8000/health`
- Run database migrations: `cd backend && uv run alembic upgrade head`
- Seed & exercise synthetic demo: `python3 scripts/demo_e2e.py`

## Common Failure Modes
1. **`503 Service Unavailable` on `/health`:** PostgreSQL is unreachable or stopped. Start with `bash scripts/start_db.sh` or `docker compose up -d postgres`.
2. **`409 Conflict` on `/drafts/{id}/simulate-send`:** Draft is not in `APPROVED` state or was already simulated as sent.
3. **`403 Forbidden` on mutations:** Caller has `X-User-Role: viewer`; switch to `operator` or `admin`.
