# Startup-PDF — Production Deployment Guide

## 1. Architecture Components
- **Backend API (`backend/Dockerfile`):** FastAPI + Uvicorn (`--workers 1` required while `JobService` uses in-memory job tracking) serving `/api/v1/*` on port `8000` with persistent volume `/app/storage`.
- **Website (`website/Dockerfile`):** Next.js 14 production server on port `3000` configured with `NEXT_PUBLIC_API_BASE_URL`.
- **Orchestration (`docker-compose.prod.yml`):** Coordinates `backend` and `website` services with persistent `pdf_storage` volume.

## 2. Required Environment Variables
- **Backend (`backend/.env.example`):** `ENVIRONMENT=production`, `STORAGE_DIR=/app/storage`, `FILE_RETENTION_MINUTES=60`, `MAX_UPLOAD_SIZE_BYTES=52428800`, `CORS_ORIGINS=["https://your-domain"]`.
- **Website (`website/.env.example`):** `NEXT_PUBLIC_API_BASE_URL=https://api.your-domain/api/v1`.

## 3. Health Checks, Deployment & Rollback
- **Liveness:** `GET /api/v1/health/live` -> `200 {"status": "alive"}`
- **Readiness:** `GET /api/v1/health/ready` -> `200 {"status": "ready"}` (verifies writable storage & core PDF engine)
- **Deploy:** `docker compose -f docker-compose.prod.yml up -d --build`
- **Rollback:** `docker compose -f docker-compose.prod.yml down` and re-deploy the previous tagged image (`git checkout <prev-tag>`).
- **Reverse Proxy:** Terminate TLS (HTTPS) and enforce IP rate limiting at Nginx/Cloudflare/ALB in front of Uvicorn.
