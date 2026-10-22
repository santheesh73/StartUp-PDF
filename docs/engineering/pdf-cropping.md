# Offline PDF Visual Margin & Bounding Box Cropping Architecture
## Technical Specification for ISO 32000-1 Page Bounding Box (`/CropBox`) Adjustment

**Document ID:** ENG-CROP-006  
**Project:** Startup-PDF  
**Phase:** 5 of 14 — PDF Editing, Image Conversion, Compression & Scan Improvements  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Engineering Team  
**Status:** APPROVED & VERIFIED  

---

## 1. Architectural Overview & Design Objectives

PDF page geometry is governed by the ISO 32000-1 Page Boundary specification. The **Crop PDF (`crop-pdf`)** tool enables users to trim unwanted white space, eliminate scanning margins, or frame specific content areas offline on mobile devices.

### Key Objectives
- **Pure Local Execution**: Operates 100% offline using `DartPdfEngine` and `PdfDocumentManipulator`.
- **Non-Destructive File Invariance**: Source documents are opened read-only; new output files receive adjusted page box definitions.
- **ISO 32000-1 Conformance**: Strictly updates `/CropBox` (and optionally `/MediaBox`) arrays to well-formed 4-element rectangles `[llx, lly, urx, ury]`.
- **Security & Redaction Warning**: Clearly informs users that cropping modifies visible viewing boundaries, but does not sanitize or delete vectors outside the crop area (which requires the Redact tool).

---

## 2. ISO 32000-1 Page Boundary Box Hierarchy

PDF defines five boundary rectangles for each page:
1. **`/MediaBox`**: Defines the physical boundaries of the medium upon which the page is printed or displayed.
2. **`/CropBox`**: Defines the region to which page contents are clipped when displayed or printed. Defaults to `/MediaBox` if omitted.
3. **`/BleedBox`**: Region clipped in production printing environments.
4. **`/TrimBox`**: Intended dimensions of the finished page after trimming.
5. **`/ArtBox`**: Extent of the page's meaningful content.

When a viewer renders a PDF page, the clipping boundary is determined by `/CropBox`.

---

## 3. Margin Trimming & Geometry Calculations

### 3.1 Input Parameters
The user or UI supplies four margin trim values in points ($1 \text{ pt} = 1/72 \text{ inch}$):
- `leftMargin`: Points to inset from the left edge.
- `rightMargin`: Points to inset from the right edge.
- `topMargin`: Points to inset from the top edge.
- `bottomMargin`: Points to inset from the bottom edge.

### 3.2 Coordinate Transform Algorithm
1. Read existing page `/CropBox` or `/MediaBox`:
   $$\text{Box} = [x_{\min}, y_{\min}, x_{\max}, y_{\max}]$$
   where $W = x_{\max} - x_{\min}$ and $H = y_{\max} - y_{\min}$.
2. Validate and clamp margins to ensure non-degenerate geometry:
   $$\text{maxHorizontalTrim} = W - 20\text{ pt}$$
   $$\text{maxVerticalTrim} = H - 20\text{ pt}$$
   $$\text{clampedLeft} = \max(0, \min(\text{leftMargin}, \text{maxHorizontalTrim}))$$
   $$\text{clampedRight} = \max(0, \min(\text{rightMargin}, W - \text{clampedLeft} - 10\text{ pt}))$$
   $$\text{clampedBottom} = \max(0, \min(\text{bottomMargin}, \text{maxVerticalTrim}))$$
   $$\text{clampedTop} = \max(0, \min(\text{topMargin}, H - \text{clampedBottom} - 10\text{ pt}))$$
3. Compute the new `/CropBox` rectangle in PDF user space:
   $$x_{\text{new\_min}} = x_{\min} + \text{clampedLeft}$$
   $$y_{\text{new\_min}} = y_{\min} + \text{clampedBottom}$$
   $$x_{\text{new\_max}} = x_{\max} - \text{clampedRight}$$
   $$y_{\text{new\_max}} = y_{\max} - \text{clampedTop}$$
4. Inject `/CropBox [x_{\text{new\_min}}, y_{\text{new\_min}}, x_{\text{new\_max}}, y_{\text{new\_max}}]` into the page dictionary.
5. Re-index and serialize via `PdfWriter`.

---

## 4. Crucial Security Distinction: Cropping vs. Redaction

### 4.1 Threat Model & Disclosure
Users frequently mistake visual cropping for content deletion. If confidential data (e.g. social security numbers, private notes) resides in margins, visual cropping only hides that data from default viewer windows:
- **Visual Crop**: The underlying content stream (`/Contents`) and all glyph coordinates remain untouched. A user opening the file in Adobe Acrobat Pro or extracting text via CLI can still recover the cropped content.
- **Redaction**: Permanently parses and removes the vector instructions and text glyphs from the content stream.

### 4.2 In-App Disclaimer
The `CropPdfScreen` UI explicitly renders a persistent warning banner:
> **Notice**: Cropping adjusts the visible viewing area (`/CropBox`). Content outside the cropped area remains in the file. To permanently purge sensitive data, use the Redact tool.

---

## 5. UI Implementation & Interactive Preview

The `CropPdfScreen` provides:
- Live document page aspect ratio preview container with dashed crop guides.
- Four interactive margin sliders (Top, Bottom, Left, Right) with real-time numeric point and millimeter readouts.
- Page scope selection: "Apply to all pages" or "Apply to current page".
- Standard validation and error prevention preventing negative or self-intersecting crop boxes.
- Output generation, deep ISO 32000-1 validation, and non-destructive output delivery.
