# Online Processing Authorization Model & Deployment Prerequisites
## Access Control Strategy, Session Scoping, and Public Production Boundaries

**Document ID:** SEC-AUT-001  
**Project:** Startup-PDF  
**Phase:** 6 of 14 — Secure Online Processing Backend & API Integration  
**Date:** 2026-10-22  
**Author:** Application Security Architect, DevSecOps Lead  
**Status:** SPECIFIED AND GOVERNED  

---

## 1. Current State & Scope Boundaries

In accordance with strict project engineering guidelines, **no premature production identity or multi-tenant user authentication system has been fabricated in Phase 6**.

During Phase 6:
- Access to uploaded file tokens (`fileId`) and processing jobs (`jobId`) is managed via cryptographically strong, unguessable version 4 UUIDs (128-bit pseudo-random entropy).
- Operations are isolated per file reference and job token.
- Cross-job inspection without knowledge of the specific UUID is computationally infeasible ($2^{122}$ search space).

---

## 2. Security Disclaimer & Known Limitation

> [!WARNING] **Unguessable UUIDs Do Not Constitute Complete Production Authorization**  
> While 128-bit UUIDs prevent brute-force discovery of jobs and files during local development and single-tenant testing, a secret UUID is equivalent to an unauthenticated bearer token. In a multi-tenant public deployment, knowledge of a UUID (e.g., via referrer leakage, client-side logging, or shared browser history) would permit unauthorized artifact retrieval.

---

## 3. Ephemeral Anonymous Session Model (Phase 7 Target)

For the upcoming Phase 7 website workspace, client interactions will utilize short-lived ephemeral session tokens:

```
[ Client Browser ] ───( Cookie: pdf_session={UUID} )───> [ FastAPI Backend ]
                                                              │
                       ┌──────────────────────────────────────┴──────────────────────────────────────┐
                       │ Validate Session Ownership                                                  │
                       │ - fileId must belong to pdf_session                                          │
                       │ - jobId must belong to pdf_session                                          │
                       │ - downloadUrl requires matching session token                               │
                       └─────────────────────────────────────────────────────────────────────────────┘
```

1. **Anonymous Session Cookie:** Set via `HttpOnly`, `SameSite=Strict`, `Secure` cookie with a 2-hour TTL.
2. **Resource Ownership Binding:** Uploaded files and jobs are tagged with the creator's `session_id`.
3. **Cross-Session Rejection:** A request for `/api/v1/jobs/{job_id}/download` submitted with a mismatched session cookie will return `403 Forbidden` (`ACCESS_DENIED`), regardless of whether the `jobId` is known.

---

## 4. Production Deployment Prerequisites

Prior to public internet deployment of the online processing backend:
1. **Authenticated User Binding:** Integrate standard OAuth2 / OIDC JWT verification (e.g. Supabase Auth or Firebase Auth) for registered accounts, binding document artifacts to verified `sub` claims.
2. **Signed Download URLs:** Implement HMAC-SHA256 signed download tokens with a short expiration window (5–15 minutes) for document downloads, preventing link sharing.
3. **Rate Limiting:** Enforce IP-based and session-based sliding-window rate limits (e.g. via `slowapi` or Cloudflare WAF) to protect against upload abuse.
4. **CORS Hardening:** Restrict `CORS_ORIGINS` to verified production domain origins, rejecting arbitrary wildcard origins.
