# Startup-PDF — Frontend API Integration Specification
## Phase 7 Contract-First Client Implementation

**Document ID:** DOC-API-002  
**Project:** Startup-PDF  
**Target:** Next.js Client (`website/lib/api/`) & Backend REST API (`/api/v1`)  
**Date:** 2026-10-22  

---

## 1. Architecture & Base Configuration

The frontend API integration is encapsulated in `StartupPdfApiClient` (`website/lib/api/client.ts`).

### Public Base URL Resolution
The base URL is resolved in the following priority order:
1. Explicit constructor argument `config.baseUrl`.
2. `process.env.NEXT_PUBLIC_API_BASE_URL` (official Phase 7 standard).
3. `process.env.NEXT_PUBLIC_API_URL` (backward compatibility).
4. `/api/v1` (relative fallback for same-origin proxy setups).

```ts
const envBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";
this.baseUrl = (config.baseUrl ?? envBase).replace(/\/+$/, "");
```

No private tokens, cloud API keys, or backend secrets are exposed in browser bundle code.

---

## 2. Integrated API Endpoints

| Endpoint | HTTP Method | Client Method | Request Payload | Response Schema |
|---|---|---|---|---|
| `/health` | `GET` | `getHealth()` | None | `HealthResponseSchema` |
| `/tools` | `GET` | `listTools()` | None | `ToolListResponseSchema` |
| `/files/upload` | `POST` | `uploadFile(file, name)` | `multipart/form-data` | `FileUploadResponseSchema` |
| `/jobs` | `POST` | `createJob(req, opts)` | `JobRequest` (JSON) | `JobResponseSchema` |
| `/jobs/{id}` | `GET` | `getJob(id)` | None | `JobResponseSchema` |
| `/jobs/{id}/result` | `GET` | `getJobResult(id)` | None | `JobResultResponseSchema` |
| `/jobs/{id}/cancel` | `POST` | `cancelJob(id)` | None | `JobResponseSchema` |
| `/jobs/{id}/download` | `GET` | `downloadJobOutput(id)` | None | Binary stream (`application/pdf`) |

---

## 3. Job Lifecycle State Machine

The client strictly reflects the backend deterministic 6-state machine:

```
[queued] ---> [processing] ---> [succeeded] ---> [expired]
    |               |
    v               v
[cancelled]     [failed]
```

### Polling Algorithm (`pollJobStatus`)
1. **Initial Delay:** 1.2s – 1.5s.
2. **Backoff Multiplier:** 1.15x per cycle, capped at 3000ms maximum interval.
3. **Cancellation:** Accepts an `AbortSignal`. If the user cancels or the component unmounts, the timer is cleared and the request is aborted immediately.
4. **Terminal Detection:** Stops polling as soon as `status` is one of `succeeded`, `failed`, `cancelled`, or `expired`.

---

## 4. Download Workflow & Output Verification

1. Client issues `GET /api/v1/jobs/{job_id}/download`.
2. Sanitizes filename from `Content-Disposition` header or falls back to `startup_pdf_{jobId.slice(0, 8)}.pdf`.
3. Validates that the first 1024 bytes of the downloaded `Blob` contain the ISO 32000-1 magic bytes:
   ```ts
   // %PDF- (ASCII bytes: 0x25, 0x50, 0x44, 0x46, 0x2d)
   isPdfSignatureValid(buffer);
   ```
4. If invalid, aborts with `CORRUPTED_OUTPUT_SIGNATURE` (status: 502).
5. Triggers browser download via temporary object URL and revokes it within 1000ms:
   ```ts
   const objectUrl = window.URL.createObjectURL(result.blob);
   anchor.href = objectUrl;
   anchor.download = sanitizeFilename(result.filename);
   anchor.click();
   window.URL.revokeObjectURL(objectUrl);
   ```

---

## 5. Error Normalization

Non-2xx HTTP responses and network failures are normalized into `ApiError`:
- Extracts structured backend error responses: `{ code, message, details, correlationId, retryable }`.
- Distinguishes network disconnections (`NETWORK_ERROR`, status 0) from confirmed job failure.
- Avoids rendering raw error objects or HTML to protect against XSS injection.
