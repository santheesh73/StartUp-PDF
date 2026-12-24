# Startup-PDF — Security & Privacy Revalidation Report

**Date:** 2026-11-30

## 1. Revalidated Security Controls
- **Authentication & Multi-Tenancy:** Scrypt password hashing, HMAC-SHA256 revocable tokens, and `enforce_resource_ownership()` verified by `test_auth_lifecycle_and_multi_tenant_isolation` (403 on cross-user & anonymous access; 401 on revoked tokens).
- **Rate Limiting:** Shared SQLite `RateLimiter` verified across separate instances (`429 RATE_LIMIT_EXCEEDED`).
- **Upload & Download Safety:** Magic-byte validation, path traversal sanitization (`../../etc/evil.pdf` -> `evil.pdf`), `403` on direct raw upload download, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store`.
- **PDF Active Content:** Static scanning without JS execution; HTML-to-PDF blocks `file://`, `169.254.169.254`, and `<script>` tags.

## 2. Privacy & AI Disclosures
- Zero silent uploads; offline mobile execution; 60-minute retention TTL with startup `purge_expired()`.
- AI endpoints (`/api/v1/ai/summarize`, `/api/v1/ai/translate`) strictly require `userConsent=true` (`400 CONSENT_REQUIRED` otherwise) and return `503 AI_PROVIDER_UNAVAILABLE` when no credentials exist.
