# Offline Multi-Format Image Conversion Architecture
## Technical Specification for JPG to PDF and PDF to JPG Local Workflows

**Document ID:** ENG-CONV-007  
**Project:** Startup-PDF  
**Phase:** 5 of 14 — PDF Editing, Image Conversion, Compression & Scan Improvements  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Engineering Team  
**Status:** APPROVED & VERIFIED  

---

## 1. Architectural Overview & Objectives

Phase 5 delivers high-performance, offline, bi-directional image/PDF conversion:
1. **JPG to PDF (`jpg-to-pdf`)**: Combines one or multiple images (JPEG, PNG, BMP) into a standardized multi-page PDF document.
2. **PDF to JPG (`pdf-to-jpg`)**: Renders and extracts PDF pages into high-fidelity JPEG images packaged individually or in a batch.

### Architectural Constraints
- **Zero Cloud Reliance**: All parsing, decoding, compression, and compilation occur on-device in pure Dart.
- **Memory-Efficient Pass-Through**: For JPEG inputs, the raw DCT compressed stream is embedded directly into PDF `/XObject /Subtype /Image` without raster decompression or re-encoding, achieving near-zero latency and minimal memory overhead.
- **Pure Dart Baseline JPEG Encoder**: For outputs and non-JPEG inputs, a full baseline ITU-T T.81 JPEG encoder generates valid JFIF streams.
- **Non-Destructive Processing**: Input documents and images remain strictly untouched.

---

## 2. Image Inspection & Direct Pass-Through (`ImageDecoder`)

### 2.1 JPEG Header Inspection (ITU-T T.81 / JFIF)
Instead of allocating megabytes for raw pixel bitmaps, `ImageDecoder.inspect` scans byte markers:
- Header check: Starts with SOI marker `0xFF, 0xD8`.
- Chunk parsing: Iterates over markers (`0xFF, marker`).
- SOF0/SOF2 marker detection (`0xFF, 0xC0` to `0xFF, 0xC2`):
  - Byte offset + 3: Precision (bits per component, typically 8).
  - Byte offset + 4, 5: Image height ($H = (\text{byte}_4 \ll 8) | \text{byte}_5$).
  - Byte offset + 6, 7: Image width ($W = (\text{byte}_6 \ll 8) | \text{byte}_7$).
  - Byte offset + 8: Number of color components (1 for grayscale, 3 for YCbCr/RGB).

### 2.2 PNG Header Inspection (W3C PNG Spec)
- Signature check: `0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A`.
- Reads `IHDR` chunk:
  - Width: 4 bytes big-endian.
  - Height: 4 bytes big-endian.
  - Bit depth & color type: 8-bit RGB/RGBA.

### 2.3 Direct DCT Embedding in PDF
When embedding a standard JPEG into a PDF page:
```ps
<objId> 0 obj
<<
  /Type /XObject
  /Subtype /Image
  /Width 1920
  /Height 1080
  /ColorSpace /DeviceRGB
  /BitsPerComponent 8
  /Filter /DCTDecode
  /Length 245120
>>
stream
<raw jpeg file bytes without alteration>
endstream
endobj
```
This bypasses memory-heavy image decoding and eliminates generational compression loss.

---

## 3. Pure Dart Baseline JPEG Encoder (`JpegEncoder`)

To export PDF pages or scanned camera frames to JPG without third-party native C++ dependencies, Startup-PDF includes a pure Dart standard baseline ITU-T T.81 JPEG encoder:

### 3.1 Pipeline Stages
1. **Color Conversion**: Transforms RGB pixels into $YC_bC_r$ color space:
   $$Y = 0.299R + 0.587G + 0.114B$$
   $$C_b = -0.1687R - 0.3313G + 0.5B + 128$$
   $$C_r = 0.5R - 0.4187G - 0.0813B + 128$$
2. **$8 \times 8$ Block Partitioning & Level Shifting**: Pixels shifted by $-128$.
3. **Discrete Cosine Transform (DCT)**: 2D FDCT converts spatial samples into frequency coefficients:
   $$F(u, v) = \frac{1}{4} C(u) C(v) \sum_{x=0}^7 \sum_{y=0}^7 f(x, y) \cos\left[\frac{(2x+1)u\pi}{16}\right] \cos\left[\frac{(2y+1)v\pi}{16}\right]$$
4. **Quantization**: Divides frequency coefficients by standard ITU-T luminance and chrominance quantization tables scaled by user quality factor ($1 \le Q \le 100$).
5. **Zig-Zag Reordering**: Converts $8 \times 8$ matrix into a 64-element 1D array ordered by ascending frequency.
6. **DC Differential & AC Run-Length Encoding**: Computes difference from previous block DC coefficient and compresses zero-run sequences.
7. **Huffman Entropy Coding**: Encodes symbols with standard ITU-T baseline luminance/chrominance DC and AC Huffman trees.
8. **Byte Stuffing**: Appends `0x00` after any `0xFF` byte generated during entropy bitstream writing.
9. **JFIF Markers**: Generates standard SOI (`0xFF, 0xD8`), APP0 (`0xFF, 0xE0`), DQT (`0xFF, 0xDB`), SOF0 (`0xFF, 0xC0`), DHT (`0xFF, 0xC4`), SOS (`0xFF, 0xDA`), and EOI (`0xFF, 0xD9`).

---

## 4. Multi-Image Page Layout & Scaling

The `jpg-to-pdf` pipeline formats images onto pages according to user-selected configurations:
- **Standard Page Sizes**:
  - `A4`: $595.28 \times 841.89 \text{ pt}$ ($210 \times 297 \text{ mm}$).
  - `Letter`: $612.00 \times 792.00 \text{ pt}$ ($8.5 \times 11 \text{ in}$).
  - `Fit to Image`: Page dimensions match image pixel dimensions exactly at $72 \text{ DPI}$.
- **Auto Orientation**: Compares image aspect ratio ($W/H$) against standard page dimensions, automatically selecting Landscape orientation when $W > H$ to maximize visual area.
- **Margin Insets**: Centers image within allowable printable rect ($W - 2M, H - 2M$) while preserving aspect ratio.
- **Content Stream Rendering**: Emits graphics state `q W 0 0 H X Y cm /Im1 Do Q` to place image indirect object into page coordinates.

---

## 5. Deep Output Validation Record

1. **PDF Output Validation**:
   - Verification re-reads the output file, validates `%PDF-` header, object cross-reference table, `/Catalog` dictionary, `/Pages` tree, and confirms page count equals the number of processed input images.
2. **JPEG Output Validation**:
   - Validates that the generated bytes begin with SOI (`0xFF, 0xD8`) and terminate with EOI (`0xFF, 0xD9`).
   - Parses the SOF marker to ensure valid positive width and height matching requested DPI.
