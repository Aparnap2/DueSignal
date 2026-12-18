# DueSignal — Product Requirements Document (V1)

**Tagline:** Every overdue invoice has a next action.  
**Category:** AI-assisted, human-controlled accounts receivable operations for small B2B agencies.

## Objectives
1. Consolidate invoice aging (`Current`, `1_30`, `31_60`, `61_90`, `90_PLUS`) in one operator desk.
2. Ingest customer emails idempotently and classify them into 9 bounded categories with confidence and evidence.
3. Match emails to invoices deterministically without auto-linking on sender alone.
4. Track payment promises and disputes separately from authoritative payment status.
5. Gate all outbound follow-up drafts behind explicit human approval and simulated delivery in V1.
6. Record every sensitive action in an append-only audit trail.

## Non-Goals (V1)
- No payment initiation, autonomous write-offs, or invoice amount edits.
- No autonomous outbound email sending (`EMAIL_DELIVERY_MODE=simulated` only).
- No live QuickBooks or Gmail API sync in V1.
