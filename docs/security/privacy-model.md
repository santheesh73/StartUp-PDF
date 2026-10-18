# Privacy Model & Data Governance Framework

**Document ID:** SEC-PRV-001  
**Project:** Startup-PDF  
**Classification:** Core Architectural Principle  
**Phase:** 1 of 14

---

## 1. Privacy by Architecture

Startup-PDF is designed from the ground up to prevent unauthorized exposure, retention, or monetizing of user documents. Rather than relying on policy promises alone, our platform enforces privacy through hard architectural boundaries.

---

## 2. Platform Privacy Profiles

### 2.1 Mobile Application (Offline-First Privacy)
- **Local Isolation:** All supported PDF tools process data entirely in local application memory and private storage.
- **Zero Network Egress:** The core engine contains no network client; no document bytes or document metadata are transmitted.
- **Fail-Safe Offline Guarantee:** If an operation encounters an error or requires an unsupported format, the mobile app reports the limitation clearly to the user. **At no time will the application silently upload the file to a cloud service.**
- **Hardware Enclave:** Cryptographic keys for digital signatures (`sign-pdf`) remain in the device's secure hardware enclave (iOS Keychain / Android Keystore).

### 2.2 Online Web Workspace (Transparent Ephemeral Processing)
- **Explicit Ingress:** Files are uploaded only when the user explicitly triggers an operation in the web browser.
- **Ephemeral Workspaces:** Uploaded files reside in temporary scratch folders (`/storage/temp/{UUID}/`) with isolated permissions.
- **Automated Janitor:** Files are automatically destroyed after 60 minutes or immediately upon download / job cancellation.
- **No Training on Customer Data:** Customer documents are never stored, aggregated, analyzed for telemetry, or used to fine-tune AI models.

### 2.3 AI Features (Intelligence Category)
- **Opt-In Mandate:** Tools in the PDF Intelligence category (`ai-summarizer`, `translate-pdf`) present an interactive confirmation modal displaying the target service and payload size prior to execution.
- **On-Device Preference:** Wherever supported by device hardware, lightweight on-device models (e.g. Google ML Kit / LiteRT) are prioritized over cloud inference.

---

## 3. Engineering Enforcement Standards

| Category | Standard | Verification Method |
| :--- | :--- | :--- |
| **Secrets Management** | Zero plaintext secrets or credentials in git repository | Root `.gitignore` + Pre-commit scanners |
| **Log Sanitization** | Automatic regex redaction of passwords and session tokens | Custom log formatters in Python and Dart |
| **Document Content** | Strict prohibition on logging raw document bytes or OCR text | Code review + automated grep assertions |
| **Memory Safety** | Zero-out cryptographic byte buffers upon completion | Native memory wipe routines |
| **File Deletion** | Secure unlinking of temporary scratch directories | Automated background janitor test suite |
