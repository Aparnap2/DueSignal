# ADR 002: Bounded AI and Deterministic Financial Logic

**Status:** Accepted  
**Date:** 2026-12-18

## Context

Accounts receivable involves money, due dates, and customer commitments where hallucinated or unvalidated state changes are unacceptable.

## Decision

1. **Deterministic business logic:** All amounts (decimal/minor units), due dates, aging buckets, invoice statuses, and reminder eligibility rules are computed deterministically in Python.
2. **Bounded AI:** LLMs are used only for email classification, structured extraction of mentioned dates/amounts, and follow-up draft generation.
3. **Human authority:** Low-confidence classifications, ambiguous invoice matches, payment promises, dispute resolutions, and outbound email approvals require explicit human confirmation. AI never modifies invoice payment status.

## Consequences

- **Positive:** Predictable financial calculations, full auditability, safe fallback to manual review on invalid or low-confidence AI output.
- **Negative:** Requires explicit human-in-the-loop queues for uncertain cases.
