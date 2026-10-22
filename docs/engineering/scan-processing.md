# Offline Mobile Document Scanner & Image Enhancement Architecture
## Technical Specification for Camera Acquisition, Binarization Filters, and PDF Compilation

**Document ID:** ENG-SCAN-009  
**Project:** Startup-PDF  
**Phase:** 5 of 14 — PDF Editing, Image Conversion, Compression & Scan Improvements  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Engineering Team  
**Status:** APPROVED & VERIFIED  

---

## 1. Architectural Overview & Objectives

The **Scan to PDF (`scan-to-pdf`)** tool provides a mobile-first scanning pipeline that captures document pages from mobile camera sensors or gallery pickers, applies real-time document enhancement filters (contrast, grayscale, Otsu black & white binarization), and compiles the pages into a clean, standardized ISO 32000-1 PDF document.

### Core Architectural Principles
- **100% Offline Processing**: Pure Dart image enhancement algorithms (`ScanProcessor`) with zero remote computer vision APIs.
- **Privacy First**: Scanned camera frames and temporary processing buffers exist solely in transient sandbox memory and scratch disk space, purged immediately upon completion.
- **Pure Dart Image Enhancement**: Eliminates heavy OpenCV or native FFI overhead by implementing rotation, normalization, contrast enhancement, and adaptive binarization directly in Dart.
- **Non-Destructive Originals**: Input image files and raw camera shots remain unmodified.

---

## 2. Image Enhancement Engine (`ScanProcessor`)

The `ScanProcessor` provides four deterministic document filters:

### 2.1 Rotation Transforms
Camera captures frequently have differing orientations relative to document reading direction:
- Computes $90^\circ, 180^\circ, 270^\circ$ coordinate maps:
  - $90^\circ \text{ CW}$: $(x, y) \to (H - 1 - y, x)$, new dimensions $H \times W$.
  - $180^\circ$: $(x, y) \to (W - 1 - x, H - 1 - y)$, dimensions $W \times H$.
  - $270^\circ \text{ CW}$: $(x, y) \to (y, W - 1 - x)$, new dimensions $H \times W$.

### 2.2 Grayscale Conversion (ITU-R BT.601)
Transforms color pixels into uniform luminance:
$$Y = 0.299R + 0.587G + 0.114B$$
Stores output as single-channel 8-bit luminance byte arrays.

### 2.3 Brightness & Contrast Adjustment
Enhances faded ink or dimly lit document captures:
- Given contrast factor $C \in [-1.0, 1.0]$ and brightness offset $B \in [-1.0, 1.0]$:
  $$F = \frac{259(C + 1)}{255(1 - C)}$$
  $$V_{\text{out}} = \text{clamp}_0^{255}\left(F \times (V_{\text{in}} - 128) + 128 + B \times 255\right)$$

### 2.4 Otsu's Optimal Binarization Filter (Black & White Document Mode)
Produces ultra-crisp, high-contrast black-and-white scans suitable for receipts, contracts, and text documents:
1. Computes 256-bin grayscale histogram $h[i]$.
2. Computes total pixel count $N = \sum h[i]$ and total intensity sum $S = \sum i \cdot h[i]$.
3. Iterates over all possible thresholds $t \in [0, 255]$:
   - Background weight $\omega_0 = \sum_{i=0}^t h[i] / N$.
   - Foreground weight $\omega_1 = 1 - \omega_0$.
   - Background mean $\mu_0 = \sum_{i=0}^t i \cdot h[i] / (N \cdot \omega_0)$.
   - Foreground mean $\mu_1 = (S - \sum_{i=0}^t i \cdot h[i]) / (N \cdot \omega_1)$.
   - Between-class variance $\sigma_B^2(t) = \omega_0 \omega_1 (\mu_0 - \mu_1)^2$.
4. Selects threshold $T = \arg\max \sigma_B^2(t)$.
5. Applies hard threshold:
   $$\text{Pixel}(x, y) = \begin{cases} 0 \text{ (Black)}, & \text{if } Y(x, y) < T \\ 255 \text{ (White)}, & \text{if } Y(x, y) \ge T \end{cases}$$

---

## 3. Pure Dart Baseline JPEG Assembly

After filtering:
1. Enhanced image frames are encoded into standard baseline JPEG streams using `JpegEncoder.encodeRgb`.
2. Encoded frames are passed to `PdfDocumentManipulator.createPdfFromImages`.
3. Standard ISO 32000-1 PDF page structures are created with matching `/MediaBox` dimensions and `/Filter /DCTDecode` image XObjects.
4. Output file is verified for exact page count, header, xref table, and catalog integrity.

---

## 4. UI Architecture (`ScanToPdfScreen`)

The scanning screen facilitates multi-page document capture:
- **Frame Queue**: Grid/list of captured document pages with real-time thumbnails.
- **Per-Page Controls**:
  - Rotate ($90^\circ$ clockwise step).
  - Filter mode toggle (Original Color, Enhanced Grayscale, Crisp B&W Document).
  - Delete / Re-order pages.
- **Capture Source**: Camera trigger, photo gallery multi-select, or generated sample capture.
- **Compilation Bar**: Displays total page count and triggers one-tap PDF compilation.
- **Non-Destructive Handling**: Raw image files in device photo library are never mutated.

---

## 5. Security & Privacy Assurance

1. **Local Frame Lifecycle**: Camera frames are stored in app-private temporary cache and completely purged following compilation.
2. **Zero Telemetry / Zero Cloud**: No image bytes, frame coordinates, or metadata ever leave the device.
3. **Deep Validation**: Output document is parsed before returning success to ensure no corrupt or blank pages are produced.
