# AUD-01 — Endpoint Security Enforcement Report

**Date:** 2026-12-04  
**Finding:** Missing ownership, rate limiting, and generated-output ownership enforcement across direct processing routers.

## Changes Implemented
- Added shared helpers `apply_processing_rate_limit()` and `get_authorized_document_bytes()` in `backend/app/api/deps.py`.
- Updated `documents.py`, `signatures.py`, `comparison.py`, `security.py`, and `optimization.py` to:
  - Validate `get_optional_user()` (enforcing `401` when `AUTH_REQUIRED=true` or token is invalid/revoked).
  - Enforce `enforce_resource_ownership()` on all input `fileId`s (including dual `doc1FileId`/`doc2FileId` in `comparison.py`).
  - Enforce shared multi-worker `RateLimiter` (`429 RATE_LIMIT_EXCEEDED`).
  - Record `repo.record_file_owner(out_file_id, caller_id, "output")` on every generated output artifact.
- Preserved public `/health`, `/health/live`, `/health/ready`, and `/tools` endpoints.

## Verification
- `backend/tests/test_final_audit_fixes.py`: `test_aud01_endpoint_ownership_and_generated_output_isolation` and `test_aud01_auth_required_and_revoked_token_and_rate_limit` passed.
