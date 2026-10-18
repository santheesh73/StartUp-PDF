# Startup-PDF End-to-End Data Flows

**Document ID:** ARCH-DAT-001  
**Project:** Startup-PDF  
**Phase:** 1 of 14  
**Author:** Lead DevSecOps & Principal Software Architect

---

## 1. Flow 1: Import and Process a PDF Locally on Mobile

**Scenario:** User selects "Merge PDF" or "Protect PDF" on the mobile application.

```mermaid
sequenceDiagram
    autonumber
    actor User as Mobile User
    participant App as Mobile UI (Flutter)
    participant Picker as OS Scoped Document Picker
    participant Engine as PDFium / Dart Engine
    participant FS as Local Scoped Storage

    User->>App: Tap "Merge PDF" & Select files
    App->>Picker: Request read access via OS Intent/Picker
    Picker-->>App: Return scoped content URIs / File descriptors
    App->>Engine: executeOperation(PdfOperationRequest)
    Note over App,Engine: ZERO NETWORK TRANSMISSION<br/>Data strictly confined to device memory
    Engine->>FS: Stream output to sandbox temp location
    Engine-->>App: Success(PdfOperationResult)
    App->>User: Display preview & offer "Save to Files"
```

- **Network Data Transmission:** **0 BYTES (NONE).**
- **Data Leaving Device:** **NONE.** Processing occurs exclusively on the local CPU/memory.
- **File Safety:** Source files remain unaltered; output is written to a newly allocated file descriptor in the app's private sandbox.

---

## 2. Flow 2: Upload a Document to the Online Workspace

**Scenario:** User drops files into the browser workspace for online processing.

```mermaid
sequenceDiagram
    autonumber
    actor User as Web User
    participant Web as Next.js Workspace
    participant Sched as Zod Validator
    participant API as FastAPI Backend (/api/v1/jobs)
    participant Scratch as Isolated Storage (/storage/temp/UUID)

    User->>Web: Drag & Drop PDF files
    Web->>Sched: Validate file extension, MIME type, and size (<= 50MB)
    Web->>API: POST /api/v1/jobs (JobRequest with file metadata)
    API->>Scratch: Allocate isolated scratch directory keyed by UUID
    API-->>Web: 202 Accepted (JobResponse with UUID & Status: Pending)
    Web->>User: Display active job indicator
```

- **Network Data Transmission:** File bytes transmitted over encrypted TLS connection to backend.
- **Data Leaving Device:** Selected file bytes sent to customer-chosen backend instance.
- **Integrity Guarantee:** Request shape validated against OpenAPI schemas.

---

## 3. Flow 3: Submit an Online Processing Job

**Scenario:** User configures job parameters (e.g. compress level or watermark text) and dispatches execution.

```mermaid
sequenceDiagram
    autonumber
    participant Web as Next.js Client
    participant API as FastAPI Backend
    participant Worker as Backend Processing Worker
    participant Engine as Pikepdf / LibreOffice

    Web->>API: POST /api/v1/jobs (Submit parameters)
    API->>API: Validate parameters against tool-catalog schema
    API->>Worker: Enqueue job task
    Worker->>Engine: Run tool transformation in isolated process
    Engine-->>Worker: Processing completed (output file generated)
```

- **Integrity Check:** Parameters sanitized; directory traversal patterns stripped.
- **Isolation:** Processing executes under unprivileged worker permissions.

---

## 4. Flow 4: Track Job Status and Retrieve Result

**Scenario:** Client polls job progress and downloads the finalized artifact.

```mermaid
sequenceDiagram
    autonumber
    participant Web as Next.js Client
    participant API as FastAPI Backend (/api/v1/jobs/{id})
    participant Storage as Scratch Storage

    loop Every 1-2 seconds
        Web->>API: GET /api/v1/jobs/{job_id}
        API-->>Web: JobResponse (status, progressPercent)
    end
    Note over Web,API: Job status transitions to "completed"
    Web->>API: GET /api/v1/files/download/{file_id}
    API->>Storage: Stream processed artifact
    Storage-->>Web: PDF byte stream (Content-Disposition: attachment)
    Web->>Web: Trigger browser file download
```

- **Security:** Download links expire; download requests require matching job session identifiers.

---

## 5. Flow 5: Handle Cancellation and Failures

**Scenario:** User cancels job or engine encounters corrupted input.

```mermaid
sequenceDiagram
    autonumber
    actor User as Web User
    participant Web as Next.js Client
    participant API as FastAPI Backend (/api/v1/jobs/{id}/cancel)
    participant Worker as Worker / Scratch Disk

    alt User Cancellation
        User->>Web: Click "Cancel Job"
        Web->>API: POST /api/v1/jobs/{job_id}/cancel
        API->>Worker: Send SIGTERM to conversion subprocess
        Worker->>Worker: Wipe /storage/temp/{job_id}
        API-->>Web: JobResponse (Status: Cancelled)
    else Engine Processing Failure
        Worker->>Worker: Detect Corrupted PDF stream / invalid syntax
        Worker->>API: Record JobError (code: PDF_CORRUPTED)
        Worker->>Worker: Wipe scratch artifacts
        API-->>Web: JobResponse (Status: Failed, Error details)
        Web->>User: Display actionable, non-technical error message
    end
```

- **Safety:** Prevents orphaned zombie processes and immediately purges scratch files.

---

## 6. Flow 6: Automated File Cleanup & Retention

**Scenario:** Periodic background janitor purges abandoned or expired files.

```mermaid
sequenceDiagram
    autonumber
    participant Cron as Automated Janitor (Background Task)
    participant Storage as Temp Storage (/storage/temp)

    loop Every 10 minutes
        Cron->>Storage: Scan directory timestamps
        Note over Cron,Storage: Identify workspaces older than 60 minutes
        Cron->>Storage: Secure delete (unlink directories & files)
    end
```

- **Retention SLA:** Hard deletion strictly enforced at 60 minutes post-creation.

---

## 7. Flow 7: Future Online AI Feature with Explicit Consent

**Scenario:** User invokes "AI Summarizer" or "Translate PDF".

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant App as Mobile App / Web
    participant Modal as Explicit Consent Dialog
    participant AIService as Privacy-Preserving AI Gateway

    User->>App: Click "Summarize Document"
    App->>Modal: Render Consent Modal:<br/>"This tool sends text to Google Gemini for summarization.<br/>Do you want to proceed?"
    alt User Denies
        User->>Modal: Click "Cancel"
        Modal-->>App: Abort operation
        App->>User: Retain document locally; zero data sent
    else User Confirms
        User->>Modal: Click "Agree & Summarize"
        App->>AIService: Transmit extracted text over TLS
        AIService-->>App: Return bulleted summary
        App->>User: Display summary
    end
```

- **Privacy Rule:** No document text or metadata is EVER transmitted to an AI model without explicit, per-invocation user confirmation.
