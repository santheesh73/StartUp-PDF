# AUD-02 — Database Isolation & Job Idempotency Fix Report

**Date:** 2026-12-04  
**Finding:** Shared test database caused cross-run contamination (`test_end_to_end_pdf_upload_rotate_and_download` failed with `'expired' == 'succeeded'`), and `get_job_by_idempotency_key` lacked owner scoping and expiration filtering.

## Changes Implemented
- Updated `backend/tests/conftest.py` with an `autouse` `isolated_test_environment(tmp_path)` fixture that isolates `STORAGE_DIR`, `TEMP_STORAGE_DIR`, and `DB_PATH` per test, clears `lru_cache` singletons, and preserves `_job_store` bindings cleanly.
- Updated `JobRepository.get_job_by_idempotency_key(key, owner_id)` in `backend/app/db/job_repository.py` to scope lookups by `owner_id` and exclude expired jobs (`status != 'expired' AND expires_at > now`, also checking `result.expiresAt`).
- Updated `JobService.create_job()` in `backend/app/services/job_service.py` to use `self.repo.get_job_by_idempotency_key(..., owner_id=owner_id)` as the authoritative source of truth.

## Verification
- Previously failing `tests/test_end_to_end_rotation.py::test_end_to_end_pdf_upload_rotate_and_download` now passes cleanly.
- `tests/test_final_audit_fixes.py::test_aud02_idempotency_scoping_and_expiration` verified same-user idempotency, cross-user isolation, and new job creation after expiration.
