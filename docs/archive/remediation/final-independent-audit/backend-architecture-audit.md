# Independent Audit 3 — Backend Persistence & Worker Architecture

**Audit Date:** 2026-12-01  
**Inspected Files:** `backend/app/db/database.py`, `backend/app/db/job_repository.py`, `backend/app/services/job_service.py`, `backend/app/worker.py`, `backend/tests/conftest.py`

## 1. Verified Capabilities
- SQLite WAL-mode persistence (`PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000;`) with `schema_migrations` (`v1`) and reversible `migrate_down_v1()`.
- Atomic `BEGIN IMMEDIATE` job claiming in `JobRepository.claim_next_queued_job()` prevents duplicate execution across concurrent workers and recovers stale `processing` jobs (`retry_count < 2`).
- Standalone worker loop (`python -m app.worker`) and process-restart recovery verified by `test_db_migrations_persistence_and_multi_worker_claiming`.

## 2. Defects & Scalability Limitations Found
1. **BUG — Idempotency Key Cross-Tenant Leak & Expired Job Reuse (`job_repository.py` / `job_service.py`):**
   - `get_job_by_idempotency_key(key)` queries `WHERE idempotency_key = ?` without scoping by `owner_id` and without excluding expired jobs.
   - **Direct Observed Failure:** Running `pytest` on `2026-12-01` failed `test_end_to_end_pdf_upload_rotate_and_download` (`assert 'expired' == 'succeeded'`) because `backend/tests/conftest.py` shares `./storage/startup_pdf.db` across runs and returned yesterday's expired job for `"e2e-idem-rotation-001"`.
2. **Deployment Topology Constraint:** SQLite WAL + local filesystem storage (`LocalStorage`) supports **single-host** multi-worker deployments (`backend` + `worker` sharing a volume), **not** multi-node horizontally scaled deployments (which require PostgreSQL + Redis + S3-compatible object storage).
