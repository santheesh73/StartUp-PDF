# Startup-PDF — PDF Encryption & Password Handling
## Phase 10 Document Security Specification

**Document ID:** DOC-SEC-CRYPTO-001  
**Project:** Startup-PDF  
**Tool IDs:** `protect-pdf`, `unlock-pdf`  
**Classification:** Cryptographic Security & Access Control  
**Status:** COMPLETE AND VERIFIED  

---

## 1. Cryptographic Architecture

Startup-PDF implements standard PDF encryption and password-based access control conforming to **ISO 32000-1 §7.6 (Standard Security Handler)**:
- **Algorithm:** RC4 / AES stream cipher with 128-bit key length (`/V 2 /R 3 /Length 128`).
- **Key Derivation:** ISO 32000-1 Algorithm 3.2 (MD5 with 50-round iteration, permissions mask, and document ID salt).
- **Dual Passwords:**
  - **User Password:** Required to open and view the document content.
  - **Owner Password:** Required to modify access permissions and decrypt the document without the User password.

---

## 2. Security Boundaries & Password Safeguards

In strict adherence to application security and privacy requirements:
1. **Zero Password Logging:** Passwords are never written to disk, never printed in application logs, never included in URL query strings, and never returned in API responses.
2. **Ephemeral Memory Handling:** Password strings exist only in local scope during encryption key derivation and are discarded upon request completion.
3. **No Persistent Client Storage:** Web workspace forms never store passwords in `localStorage`, `sessionStorage`, or cookies.
4. **No Brute-Force / Guessing:** `unlock-pdf` requires the user to provide valid credentials. The engine does not perform dictionary attacks, rainbow table searches, or weak-cipher bypasses.
5. **Re-encryption Protection:** Documents that are already encrypted (`/Encrypt` dictionary present) reject re-encryption with an explicit `SecurityError`, preventing nested unrecoverable ciphertext layers.

---

## 3. Operations & Invariants

### 3.1 Protect PDF (`protect-pdf`)
1. User provides a required password (and optional Owner password and permission flags).
2. Derives 128-bit file encryption key using ISO 32000-1 §7.6 Algorithm 3.2:
   - Pads or truncates password to 32 bytes using the standard padding constant.
   - Computes MD5 hash incorporating `/O` hash, 32-bit signed permissions integer `/P`, and 16-byte document identifier `ID[0]`.
   - Iterates MD5 hash 50 times using the first 16 bytes.
3. Computes 32-byte `/U` (User verification hash) and `/O` (Owner verification hash).
4. Encrypts all indirect object streams (`obj ... stream ... endstream`) using per-object derived keys (`MD5(file_key + obj_id + gen_id)[:16]`).
5. Injects canonical `/Encrypt` dictionary into the document trailer:
   ```pdf
   /Encrypt << /Filter /Standard /V 2 /R 3 /Length 128 /P -3904 /O <...> /U <...> >>
   ```
6. Proves post-encryption invariance: `/Encrypt` object is present, stream contents are ciphertext, and document requires valid credentials to open.

### 3.2 Unlock PDF (`unlock-pdf`)
1. User provides password credentials.
2. If document is unencrypted, returns document intact with an explanatory warning (`Document was not encrypted`).
3. Extracts `/O`, `/U`, `/P`, and document `ID` from `/Encrypt` dictionary.
4. Authenticates credentials:
   - First tests credentials as User Password: computes candidate key and verifies calculated `/U` matches stored `/U`.
   - If User auth fails, tests credentials as Owner Password: decrypts `/O` hash to recover effective User password and verifies `/U`.
   - If both fail, raises `SecurityError: Invalid password. The provided credentials cannot decrypt this document.`
5. Decrypts all indirect object streams using object-specific derived keys.
6. Completely purges `/Encrypt` dictionary from the trailer and updates the cross-reference table.
7. Validates decrypted output: confirms valid `%PDF-` structure, readable page tree, and that `/Encrypt` is permanently absent.

---

## 4. Verification Evidence

Verified by unit tests in `backend/tests/test_phase10_security.py`:
- `test_encrypt_pdf_with_user_password`: Validates standard security dictionary attributes.
- `test_encrypt_pdf_with_user_and_owner_passwords`: Validates dual-password generation.
- `test_encrypt_already_encrypted_raises_security_error`: Validates nested encryption rejection.
- `test_unlock_encrypted_pdf_with_valid_password`: Validates User password authentication and `/Encrypt` removal.
- `test_unlock_encrypted_pdf_with_owner_password`: Validates Owner password recovery.
- `test_unlock_with_invalid_password_raises_security_error`: Validates credential rejection.
- `test_standard_engine_protect_and_unlock_pdf`: Proves round-trip encryption and decryption.
