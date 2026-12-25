# Startup-PDF Interaction Guidelines

**Document ID:** INT-GDL-001  
**Project:** Startup-PDF  
**Phase:** 2 of 14 — Shared Product Contracts, Tool Catalog, Design System & API Boundaries  
**Date:** 2026-10-18  
**Status:** Approved Standard  

---

## 1. Core Principles

Startup-PDF user interactions follow five foundational tenets across Web and Mobile:

1. **Truth in Progress:** Never display artificial delays, fake progress bars, or simulated stages. If a progress percentage is known from the engine, display determinate progress. If unknown, display a clean indeterminate spinner with accurate phase labels (`Uploading`, `Queued`, `Processing`).
2. **Explicit Consent for Cloud Execution:** Local processing is the default on mobile and browser-feasible operations. Whenever an operation requires remote backend execution, the user MUST be informed with an explicit confirmation dialog detailing what will be transmitted. Never silently upload documents.
3. **Preserve Originals by Default:** All transformations produce new artifacts or downloads; original user documents remain untouched unless an explicit destructive in-place save is intentionally chosen and confirmed.
4. **Resilient Feedback & Safe Errors:** Errors must always be actionable, indicating whether the operation is retryable, without exposing internal server paths, stack traces, or document content.
5. **Universal Accessibility (WCAG 2.1 AA):** All interactive components support keyboard navigation, standard focus management, appropriate ARIA roles, and high-contrast visuals.

---

## 2. File Selection & Drop-Zone Interactions

### 2.1 Drop-Zone Visual States
The drop-zone component (`DropZone` / `FilePicker`) supports four distinct states:

| State | Visual Treatment | Screen Reader / ARIA | Interaction Behavior |
|:---|:---|:---|:---|
| **Default (Idle)** | 1px dashed border (`zinc-300` / `zinc-700`), surface background, upload icon, accepted file format hints. | `role="button"`, `tabindex="0"`, descriptive label: "Select or drop PDF files here" | Clicking opens OS file picker; keyboard Space/Enter activates file picker. |
| **Drag-Over (Active)** | 2px solid accent border (`red-600`), elevated background (`zinc-100` / `zinc-800`), slight scale (1.005x). | Dynamic state announcement: "File hovering over drop zone" | Dragging valid file highlights drop-zone. |
| **File Rejected** | 1px solid error border (`red-500`), error alert badge, specific rejection message (e.g., "File size exceeds 50MB limit" or "Invalid format: Only .pdf accepted"). | `aria-invalid="true"`, error message linked via `aria-describedby` | Rejects file immediately on drop without network upload. |
| **File Accepted** | Drop-zone collapses into file list item showing filename, formatted byte size, page count thumbnail (if available), and remove button. | `aria-live="polite"` announcing file addition | User can add more files (if `supportsBatch` is true) or proceed to options. |

### 2.2 Multi-File Sequencing (e.g., Merge PDF)
- Files display in an ordered list with reorder handles (drag-and-drop) and keyboard move controls (Alt+Up/Alt+Down).
- Clear action to delete individual files or clear all.
- File count and aggregate size calculated and displayed live.

---

## 3. Job Lifecycle & Progress Presentation

Job lifecycle states map directly to the canonical contract states:

```
[ Idle / Ready ]
       │
       ▼ (User initiates action)
[ Consent Check ] ──(Denied)──► [ Cancelled / Return ]
       │ (Approved or Local)
       ▼
   [ Queued ]
       │
       ▼
 [ Processing ] ──(User cancels)──► [ Cancelled ]
    │        │
    │        └────(Engine Error)──► [ Failed ]
    ▼
[ Succeeded ]
    │
    ▼ (Retention Window Closes)
 [ Expired ]
```

### 3.1 State Indicators & Feedback

| State | Web Representation | Mobile Representation | User Action Available |
|:---|:---|:---|:---|
| **Queued** | Subtle pulsating badge ("Queued in processing queue..."), cancel button | Linear indeterminate indicator, "Waiting for processor...", cancel button | Cancel Job |
| **Processing** | If progress available: Determinate progress bar (0-100%) with percentage text. If unavailable: Smooth indeterminate bar with phase message ("Analyzing document...", "Transforming pages..."). | Progress indicator with percentage or indeterminate pulse, current stage text. | Cancel Job |
| **Succeeded** | Green check badge (`#16A34A`), prominent "Download Document" primary button, file summary (new size, page count), "Process Another" secondary action. | Success card, "Save to Files" / "Share" buttons, thumbnail preview. | Download / Share / Reset |
| **Failed** | Red alert banner (`#DC2626`), human-readable error explanation, "Try Again" button (if `retryable: true`), request correlation ID for support. | Error card, retry button, copy error report. | Retry / Change Settings / Dismiss |
| **Cancelled** | Neutral notice ("Job was cancelled."), reset button. | SnackBar or card notice ("Cancelled"), return to file selector. | Start Over |
| **Expired** | Muted warning ("Download link has expired. Documents are automatically purged after 1 hour for privacy."), action to re-process. | "File expired", prompt to run again locally. | Re-process |

---

## 4. User Consent & Cloud Processing Dialogs

When a tool requires server-side processing (`requiresNetwork: true` or server execution mode selected):

1. **Disclosure Requirement:**
   - Modal dialog must present the remote processing requirement before any bytes are transmitted to the backend.
   - Text must clearly state:
     - Target service (Startup-PDF Secure Processing Service).
     - Data retention policy (Temporary processing only; automatically deleted within 60 minutes).
     - Cryptographic security (TLS 1.3 in transit; encrypted temporary storage).
2. **Dialog Actions:**
   - `Continue to Online Processing` (Accent CTA).
   - `Cancel` (Neutral button, leaves document entirely in local state).
3. **Remembered Preference:**
   - Optional checkbox: "Always ask before uploading documents" (Checked by default for privacy).

---

## 5. Form Controls & Parameter Validation

1. **Inline Validation:** Validate inputs on blur or change; do not wait for submission to display errors.
   - Page range inputs (e.g. `1-5, 8, 11-14`): Instant regex validation (`^(\d+(-\d+)?)(,\s*\d+(-\d+)?)*$`) with immediate feedback if range exceeds document page count.
   - Password fields: Visibility toggle, password strength meter (for Protect PDF), clear distinction between owner/permissions password and user/open password.
2. **Accessible Form Associations:**
   - Every input has an explicit `<label for="...">` or `FormField(label: ...)`.
   - Helper text and error messages are associated via `aria-describedby`.
   - Disabled states must have sufficient contrast or clear explanatory tooltips.

---

## 6. Confirmation Dialogs

Confirmation dialogs are mandatory for:
- Removing pages or splitting without keeping original copy (if non-destructive mode is toggled off).
- Discarding unsaved changes in Edit PDF or Redact PDF.
- Submitting documents with passwords or redaction marks.

**Dialog Structure:**
- Header: Clear statement of the consequence (e.g., "Discard Unsaved Edits?").
- Body: Neutral explanation of data impact ("All annotations and redaction marks added in this session will be lost.").
- Primary Action: Danger/Warning button (`Discard`) or Confirm button.
- Secondary Action: Cancel/Keep Editing button (receives default keyboard focus to prevent accidental confirmation).

---

## 7. Empty States & Navigation

1. **Workspace Empty State:**
   - Displayed when no document is currently loaded.
   - Contains tool icon, title, short description, drop-zone / file picker button, and recent/sample file shortcut if applicable.
2. **Category Navigation:**
   - Filterable pill/tab bar for the 8 canonical categories (`Organize`, `Optimize`, `Convert to PDF`, `Convert from PDF`, `Edit`, `Security`, `Scan`, `AI`).
   - Active category is visually highlighted with high contrast.
   - Keyboard accessible via arrow keys (`Left`/`Right` or `Up`/`Down`).

---

## 8. Keyboard Navigation & Accessibility Matrix

| Key Combo | Drop-Zone | Tool Card | Modal Dialog | File List |
|:---|:---|:---|:---|:---|
| `Tab` / `Shift+Tab` | Focuses zone | Focuses card | Traps focus within modal | Traps / cycles items |
| `Space` / `Enter` | Opens file picker | Navigates to tool route | Activates focused button | Opens file preview |
| `Escape` | Clears active selection | N/A | Closes modal | Cancels reorder |
| `Alt+Up` / `Alt+Down` | N/A | N/A | N/A | Reorders selected file |
