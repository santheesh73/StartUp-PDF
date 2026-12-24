# Offline Page Numbering & Vector Watermarking Architecture & Implementation
## Technical Specification for Header/Footer Page Numbers and Semi-Transparent Rotated Watermarks

**Document ID:** ENG-EDIT-005  
**Project:** Startup-PDF  
**Phase:** 5 of 14 — PDF Editing, Image Conversion, Compression & Scan Improvements  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Engineering Team  
**Status:** APPROVED & VERIFIED  

---

## 1. Architectural Overview & Design Objectives

Phase 5 introduces local offline PDF modification capabilities for document identification, pagination, and intellectual property stamping:
1. **Page Numbers (`page-numbers`)**: Header and footer page numbering with customizable formats, fonts, margins, alignments, and page selections.
2. **Watermark (`watermark` / `watermark-pdf`)**: Rotated semi-transparent text watermarks overlaid diagonally or horizontally across document pages.

### Design Principles
- **100% Offline Processing**: Pure Dart implementation within `DartPdfEngine` and `PdfDocumentManipulator` with zero cloud or network dependencies.
- **Non-Destructive Overlays**: Source documents remain unmodified; annotations and numbering are appended as new content stream layers over existing page vectors without overwriting existing graphics.
- **ISO 32000-1 Structural Conformance**: Output documents include valid Type 1 `/Helvetica` font references, properly paired graphics state operators (`q ... Q`), and extended graphic states (`/ExtGState`) for transparency.
- **Deep Output Verification**: Every generated artifact is reopened and parsed to verify header, trailer, catalog, page count, and stream integrity before returning success.

---

## 2. Page Numbering Technical Specification (`page-numbers`)

### 2.1 Content Stream Operator Sequence
Page numbering overlays text at computed coordinates based on page media dimensions and user margin options:

```ps
q                          % Push graphics state
BT                         % Begin text object
/F1 10.0 Tf                % Select font /F1 (Helvetica), size 10.0pt
0 0 0 rg                   % Set non-stroking color (RGB black)
297.64 36.00 Td            % Position text at (x, y) relative to page origin
(Page 1 of 5) Tj           % Paint text string
ET                         % End text object
Q                          % Pop graphics state
```

### 2.2 Formatting & Template Variables
The numbering engine parses format strings dynamically:
- `{n}`: Replaced with the 1-based page number.
- `{total}`: Replaced with the total document page count.
- Supported patterns: `"Page {n} of {total}"`, `"{n} / {total}"`, `"{n}"`, `"Doc #{n}"`.
- Optional start offset and range filters (e.g., apply to all pages, odd pages, even pages, or specific ranges).

### 2.3 Coordinate & Alignment Calculation
Let page width be $W$, page height be $H$, margin be $M$, font size be $S$, and estimated text width be $L \approx \text{chars} \times S \times 0.55$:

- **Vertical Placement**:
  - `Header`: $Y = H - M - S$
  - `Footer`: $Y = M$
- **Horizontal Placement**:
  - `Left`: $X = M$
  - `Center`: $X = \max\left(M, \frac{W - L}{2}\right)$
  - `Right`: $X = \max\left(M, W - M - L\right)$

### 2.4 Resource Dictionary Injection
For each target page:
1. Ensure the page dictionary contains `/Resources << >>`.
2. Within `/Resources`, ensure `/Font << >>` exists.
3. Inject `/F1` pointing to indirect object representing standard Type 1 `/Helvetica`:
   ```ps
   << /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>
   ```
4. Append the new numbering content stream object reference to the page's `/Contents` array.

---

## 3. Vector Watermarking Technical Specification (`watermark`)

### 3.1 Content Stream Operator Sequence with Transparency
Watermarks require rotation and alpha transparency so underlying text remains readable:

```ps
q                          % Push graphics state
/GS1 gs                    % Apply extended graphics state (alpha transparency)
0.5 0.5 0.5 rg             % Medium gray fill color
306.00 396.00 0 0 cm       % Translate to page center (tx, ty)
0.7071 0.7071 -0.7071 0.7071 0 0 cm % Rotate by 45 degrees (cos, sin, -sin, cos)
BT                         % Begin text object
/F1 42.0 Tf                % Large font size
-120.00 -14.00 Td          % Offset by half text dimensions to center text at origin
(CONFIDENTIAL) Tj          % Paint watermark string
ET                         % End text object
Q                          % Pop graphics state
```

### 3.2 Extended Graphics State (`/ExtGState`)
To achieve non-blocking transparency without rasterization:
1. Define an indirect `/ExtGState` object:
   ```ps
   << /Type /ExtGState /ca 0.25 /CA 0.25 >>
   ```
   where `/ca` sets non-stroking alpha and `/CA` sets stroking alpha.
2. In the target page's `/Resources`, inject `/ExtGState << /GS1 <ref> >>`.

### 3.3 Geometry Transformation Matrix
Let center coordinates be $(x_c, y_c) = (W/2, H/2)$ and angle be $\theta$ radians:
- Translation matrix: $T = \begin{bmatrix} 1 & 0 & 0 \\ 0 & 1 & 0 \\ x_c & y_c & 1 \end{bmatrix}$
- Rotation matrix: $R = \begin{bmatrix} \cos\theta & \sin\theta & 0 \\ -\sin\theta & \cos\theta & 0 \\ 0 & 0 & 1 \end{bmatrix}$
- Combined transformation applied via standard PDF `cm` operator:
  `a b c d e f cm` where $a = \cos\theta, b = \sin\theta, c = -\sin\theta, d = \cos\theta, e = x_c, f = y_c$.

---

## 4. UI Components & Parameter Configuration

### 4.1 Page Numbers Screen (`PageNumbersScreen`)
- Live format selector (`Page X of Y`, `X of Y`, `X`, custom).
- Position controls: Segmented headers (Header vs Footer) and alignments (Left, Center, Right).
- Margin sliders ($10\text{pt}$ to $72\text{pt}$, default $36\text{pt}$).
- Font size selector ($8\text{pt}$ to $18\text{pt}$, default $10\text{pt}$).
- Page range filter input with validation.

### 4.2 Watermark Screen (`WatermarkScreen`)
- Live interactive rotated preview container.
- Text input with presets ("CONFIDENTIAL", "DRAFT", "COPY", "INTERNAL ONLY").
- Opacity slider ($5\%$ to $90\%$, default $25\%$).
- Rotation angle slider ($-90^\circ$ to $+90^\circ$, default $45^\circ$).
- Font size selector ($20\text{pt}$ to $72\text{pt}$, default $42\text{pt}$).

---

## 5. Security & Verification Record

1. **Non-Destructive Guarantee**: Original document is read into memory; output is written to a newly allocated file path in `${outputDir}`.
2. **Resource Integrity**: Existing font dictionaries and graphics states are merged without overwriting existing object references.
3. **Stream Isolation**: Appending new stream objects to `/Contents` guarantees zero mutation of existing vector and image streams.
