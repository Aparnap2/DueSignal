# DueSignal — AI Evaluation Report (V1 Baseline)

**Model evaluated:** `mock-deterministic-v1` (`DeterministicMockClassifierProvider`)  
**Dataset:** `fixtures/emails/demo_emails.json` & `fixtures/expected/email_eval_labels.json` (63 unique labelled synthetic emails + 2 duplicate message IDs)

## Evaluation Scope & Guardrails
- Evaluated per category (`PROMISE_TO_PAY`, `PAYMENT_REPORTED`, `INVOICE_NOT_RECEIVED`, `PO_REQUEST`, `AMOUNT_DISPUTE`, `PARTIAL_PAYMENT`, `PAYMENT_STATUS_QUERY`, `UNCERTAIN`, `OTHER`) in `backend/tests/test_ai_evaluation.py`.
- **False invoice match rate:** `0` across all 63 evaluated messages.
- **Ambiguous / conflicting references:** All 3 conflicting multi-invoice messages were flagged `requires_human_review=True` with `invoice_reference=None`.
- **Note:** This baseline evaluates the deterministic offline mock provider on synthetic fixtures. When enabling an external LLM provider (`AI_PROVIDER=openai`), re-run `test_ai_evaluation.py` against a labelled pilot dataset before relying on confidence thresholds.
