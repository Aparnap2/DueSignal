# ADR 003: Email Delivery Adapter Abstraction

**Status:** Accepted  
**Date:** 2026-12-18

## Context

DueSignal V1 must demonstrate the full follow-up approval and delivery workflow without sending real emails to customers or requiring live Gmail OAuth credentials during initial development.

## Decision

Define an abstract `EmailDeliveryAdapter` interface in `backend/app/services/followups/`. V1 ships with `SimulatedEmailDeliveryAdapter` only, which records delivery metadata and emits an `AuditEvent` after verifying the draft is in `APPROVED` status. A future `GmailDeliveryAdapter` (Phase 6) can implement the same interface without altering core workflow or approval rules.

## Consequences

- **Positive:** Zero risk of accidental outbound emails in V1; clean separation between approval state and transport.
- **Negative:** Real Gmail sending requires implementing the adapter and OAuth token management in a later phase.
