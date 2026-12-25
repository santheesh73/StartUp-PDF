# Startup-PDF Job State Machine Specification
## Formal Lifecycle States, Transitions, and Implementation Validation

**Document ID:** ARC-JSM-001  
**Project:** Startup-PDF  
**Phase:** 6 of 14 — Secure Online Processing Backend & API Integration  
**Date:** 2026-10-22  
**Status:** IMPLEMENTED AND VERIFIED  

---

## 1. State Machine Overview

Online processing jobs follow a strictly deterministic, unidirectional state machine. Once a job reaches a **terminal state**, it can never transition back to an active state.

```
       [ Client Submits Job ]
                 │
                 ▼
            ┌─────────┐
            │ queued  │ ──────────────┐
            └─────────┘               │
                 │                    │
                 ▼                    ▼
          ┌────────────┐        ┌───────────┐
          │ processing │ ───────│ cancelled │
          └────────────┘        └───────────┘
            │        │
      ┌─────┘        └─────┐
      ▼                    ▼
┌───────────┐        ┌──────────┐
│ succeeded │        │  failed  │
└───────────┘        └──────────┘
      │
      ▼
┌───────────┐
│  expired  │
└───────────┘
```

---

## 2. State Definitions

| State | Type | Description | Allowed Next States |
|:---|:---:|:---|:---|
| `queued` | Active | Job has been validated and placed into the dispatch backlog. Resource allocation pending. | `processing`, `cancelled`, `failed` |
| `processing` | Active | Worker engine is actively executing the transformation. Progress percent increments (1–99%). | `succeeded`, `failed`, `cancelled` |
| `succeeded` | Terminal | Processing completed successfully. Output artifact is generated and available for download. | `expired` |
| `failed` | Terminal | Engine or validation error occurred. Structured error code recorded. Scratch inputs purged. | None |
| `cancelled` | Terminal | Job was aborted via user request or client cancellation before completion. | None |
| `expired` | Terminal | Result artifact exceeded retention SLA (default: 60 minutes) and was purged by janitor task. | None |

---

## 3. Transition Rules & Invariants

1. **Initial State:** Every job created via `POST /api/v1/jobs` enters `queued` with `progressPercent = 0`.
2. **Terminal Invariance:** `failed`, `cancelled`, and `expired` are permanent. Any subsequent call to `/cancel` on these jobs returns the existing terminal state without modifying state timestamps.
3. **Progress Monotonicity:** While in `processing`, `progressPercent` must strictly increase or remain constant; it may never decrease.
4. **Result Availability:** The `result` object is populated ONLY when the job enters `succeeded`. In all other states, `result` is `null`.
5. **Error Mutex:** The `error` object is populated if and only if the job enters `failed` (or contains an informational note when engines are `in_development`).
6. **Expiration Trigger:** A job in `succeeded` state transitions to `expired` once `currentTime > expiresAt` (configured by backend file lifecycle policy). Intermediate files are automatically deleted upon expiration.

---

## 4. Implementation & Enforcement

The state machine is formally implemented in `backend/app/services/job_state.py`:
- `LEGAL_TRANSITIONS: dict[JobStatus, set[JobStatus]]`: Authoritative transition table.
- `validate_transition(current: JobStatus, target: JobStatus) -> None`: Raises `InvalidStateTransitionError` on any illegal mutation attempt.
- Tested and verified in `backend/tests/test_job_state.py`.
