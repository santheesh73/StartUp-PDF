# Startup-PDF — Backend Persistence & Multi-Worker Report

**Date:** 2026-11-30  
**Database Engine:** SQLite 3 (WAL mode, `busy_timeout=5000`, `foreign_keys=ON`)  
**Files:** `backend/app/db/database.py`, `backend/app/db/job_repository.py`, `backend/app/services/job_service.py`, `backend/app/worker.py`

## 1. Schema & Reversible Migrations
- `schema_migrations`: tracks applied schema versions (`v1`).
- Tables: `users`, `sessions`, `file_ownership`, `jobs`, `rate_limits`.
- Reversible downgrade verified via `db.migrate_down_v1()` -> `db.migrate_up()` in `test_pre_phase15_remediation.py`.

## 2. Multi-Worker Atomic Job Claiming & Recovery
- `JobRepository.claim_next_queued_job(worker_id, stale_seconds)` runs inside `BEGIN IMMEDIATE` transaction so two competing workers (`worker-1`, `worker-2`) never claim the same job.
- Stale `processing` jobs exceeding `stale_seconds` are automatically recovered up to `retry_count < 2`.
- Standalone worker process: `python -m app.worker` (configured as `worker` service in `docker-compose.prod.yml`).
- Verified in `test_db_migrations_persistence_and_multi_worker_claiming` across simulated process restarts.
