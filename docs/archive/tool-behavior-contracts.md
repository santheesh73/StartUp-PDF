# Startup-PDF — Tool Behavior & Cross-Platform Contracts
## Standardized Operation Semantics for Mobile, Web, and Backend

**Document ID:** DOC-CON-008  
**Project:** Startup-PDF  
**Date:** 2026-10-22  

---

## 1. Page Indexing & Selection Semantics

### 1.1 User-Facing Indexing Standard
All user interfaces (Mobile Flutter views, Next.js web workspace components, error messages, and documentation) MUST use **1-based page numbering**:
- The first page of any document is always `1`.
- A 5-page document spans pages `1` through `5`.

### 1.2 Internal Engine Conversion
Any underlying engine or library that uses 0-based indexing (such as Python zero-indexed arrays or native memory offsets) MUST perform the conversion at the adapter boundary:
```
adapter_index = user_page_number - 1
```
Never expose 0-based indexing in error messages or UI elements.

### 1.3 Canonical Page Range Syntax
The following grammar is supported across Mobile, Website, and Backend:

| Expression | Meaning | Example (5-page doc) |
|---|---|---|
| `"all"` | Selects every page in natural order | `[1, 2, 3, 4, 5]` |
| `"odd"` | Selects odd-numbered pages | `[1, 3, 5]` |
| `"even"` | Selects even-numbered pages | `[2, 4]` |
| Single Page | Individual page | `"3"` &rarr; `[3]` |
| Contiguous Range | Inclusive range from Start to End | `"2-4"` &rarr; `[2, 3, 4]` |
| Mixed Lists | Comma- or semicolon-separated tokens | `"1, 3-4; 5"` &rarr; `[1, 3, 4, 5]` |
| Permutation | Explicit custom ordering | `"4, 2, 1, 3"` &rarr; `[4, 2, 1, 3]` |

### 1.4 Range Validation Rules
- Out of bounds (`page > totalPages` or `page < 1`) MUST be rejected with a clear error:
  `Page {p} exceeds document total of {N} pages.`
- Inverted ranges (`5-2`) MUST either be rejected or normalized to `[2, 3, 4, 5]` depending on tool specification.
- Removing all pages in `remove-pages` MUST be rejected: a valid PDF cannot have 0 pages.

---

## 2. Operation-Specific Behavioral Contracts

### 2.1 Rotate PDF (`rotate-pdf`)
- **Supported Angles:** 90°, 180°, 270° clockwise.
- **Modulo Invariant:** Rotations accumulate: `(current_rotation + angle) % 360`.
- **Targeting:** Applies to `"all"` pages or a specified page range.
- **Output Invariant:** Total page count is preserved exactly; only `/Rotate` attributes change.

### 2.2 Remove Pages (`remove-pages`)
- **Input:** Single PDF document.
- **Parameters:** `pages` to remove (e.g., `"2, 4"` or `"odd"`).
- **Validation:** Cannot remove all pages. At least 1 page must remain.
- **Output Invariant:** Output page count = `original_page_count - removed_count`. Unremoved pages preserve their relative order.

### 2.3 Extract Pages (`extract-pages`)
- **Input:** Single PDF document.
- **Parameters:** `pages` to extract (e.g., `"1, 3-5"`).
- **Validation:** Selected pages must be non-empty and within `1..totalPages`.
- **Output Invariant:** Output page count = count of selected pages in the specified order.

### 2.4 Organize/Reorder Pages (`organize-pages`)
- **Input:** Single PDF document.
- **Parameters:** `order` (a complete permutation of `1..totalPages`, e.g., `[3, 1, 2]` for a 3-page document).
- **Validation:** The sequence must contain every page number from `1` to `N` exactly once.
- **Output Invariant:** Output page count = `original_page_count`; page contents are re-indexed to the new sequence.

---

## 3. Cross-Cutting Invariants

### 3.1 Non-Destructive Source Preservation
- Operations MUST treat input files as read-only.
- Original files MUST NOT be modified, renamed, or deleted during processing or error cleanup.

### 3.2 Safe Output Naming
- Output filenames are sanitized to prevent directory traversal (`../`) and illegal character injection.
- Format defaults: `{original_name}_processed.pdf` or `{tool_id}_{short_hash}.pdf`.

### 3.3 Post-Transformation Verification
A generated file is only deemed successful if:
1. File exists and is readable.
2. File size > 64 bytes.
3. First bytes contain the `%PDF-` magic header.
4. Trailing bytes contain the `%%EOF` marker.
5. Re-opening/re-parsing by the engine confirms expected page count and structure.
