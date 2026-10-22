# Offline Lossless and Near-Lossless PDF Compression Architecture
## Technical Specification for Stream Deflation, Structural Optimization, and Metadata Pruning

**Document ID:** ENG-COMP-008  
**Project:** Startup-PDF  
**Phase:** 5 of 14 — PDF Editing, Image Conversion, Compression & Scan Improvements  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Engineering Team  
**Status:** APPROVED & VERIFIED  

---

## 1. Architectural Overview & Objectives

PDF files produced by word processors, scanners, and export utilities frequently contain uncompressed text streams, duplicate font descriptors, verbose metadata trees, and orphaned indirect objects. The **Compress PDF (`compress-pdf`)** tool reduces file size locally on mobile devices without degrading vector graphics or text legibility.

### Core Tenets
- **100% Offline Processing**: Uses pure Dart `ZLibCodec(level: 9).encode(...)` and structural graph pruning in `PdfDocumentManipulator`.
- **Zero Cloud or Network Requirements**: Executes on-device within strict memory bounds.
- **Structural Integrity**: Reconstructs a clean, contiguous cross-reference table and minimizes trailer footprint.
- **Safety Fallback**: If optimization does not reduce file size (e.g. for already densely compressed documents), the pipeline gracefully preserves the original data.

---

## 2. Optimization Pipeline & Algorithmic Stages

```
[Input Document]
       │
       ▼
1. Parse Document & Index Indirect Objects (PdfParser)
       │
       ▼
2. Reachability Graph Traversal (Root: /Catalog, /Info)
       │
       ▼
3. Orphan Object Purging (Unreferenced fonts, streams, metadata)
       │
       ▼
4. Stream Inspection & Deflation (zlib level: 9)
       │
       ▼
5. Compact Serialization & Clean XRef Rebuild (PdfWriter)
       │
       ▼
6. Deep ISO 32000-1 Verification & Size Comparison
       │
       ▼
[Optimized Output Document]
```

### 2.1 Reachability Graph Traversal & Orphan Purging
1. Initialize queue with `/Catalog` and `/Info` object IDs.
2. Traverse all referenced objects, dictionaries, arrays, and stream objects recursively.
3. Mark all encountered object IDs in a reachability bitset.
4. Filter out unreferenced metadata objects, orphaned annotations, and abandoned revisions.

### 2.2 Stream Inspection & Re-Compression
PDF streams store page vector instructions, font programs, and embedded rasters:
- **Uncompressed Streams**: Streams lacking a `/Filter` dictionary entry are compressed using RFC 1951 Deflate (`ZLibCodec(level: 9).encode(streamBytes)`). The `/Filter /FlateDecode` attribute is added, and `/Length` is updated to the compressed length.
- **Pre-Compressed Flate Streams**: For existing `/FlateDecode` streams compressed with fast or low-level algorithms, the stream is inflated and re-compressed at maximum compression level (`level: 9`). If re-compression reduces byte length by more than 5%, the smaller stream is retained.
- **Direct Image Streams**: Lossy image streams (e.g. `/DCTDecode`) are preserved intact to prevent generational degradation unless downsampling is explicitly requested.

### 2.3 Cross-Reference Rebuilding & Clean Serialization
Many PDFs have bloated incremental updates with multiple redundant xref sections. The compression serializer:
1. Re-indexes reachable indirect objects into continuous $1 \dots N$ object numbers.
2. Remaps all internal references (`PdfIndirectRef`).
3. Emits standard single-section cross-reference table (`xref 0 N+1`).
4. Generates a minimal `/Trailer` referencing the unified `/Size` and `/Root`.

---

## 3. Compression Presets & Control Parameters

The pipeline supports three distinct optimization presets:
1. **Low Compression (Fast / Lossless)**:
   - Stream deflation of uncompressed streams only.
   - Clean xref rebuild and orphan object removal.
   - 0% risk of image quality alteration.
2. **Medium Compression (Recommended / Balanced)**:
   - Maximum level 9 zlib deflation across all text and vector streams.
   - Full reachability pruning.
   - Preserves 100% of image pixel fidelity.
3. **High Compression (Maximum Size Reduction)**:
   - Maximum level 9 zlib deflation on all streams.
   - Metadata sanitization (purges creation dates, producer tags, XML metadata packets).
   - Pruning of redundant embedded standard fonts.

---

## 4. UI Comparison Feedback (`CompressPdfScreen`)

The user interface delivers clear feedback:
- Visual preset selection cards with clear trade-off descriptions.
- Pre-execution file size badge with formatted units (KB, MB).
- Post-execution comparison card displaying:
  - Original size vs. Compressed size.
  - Absolute saved bytes.
  - Percentage reduction badge (e.g., "-38%").
- Direct "View Output" and "Share" action buttons.

---

## 5. Deep Output Validation Record

Every generated compressed PDF is subjected to deep post-processing validation:
1. File exists and byte length is positive.
2. Valid `%PDF-` header magic bytes.
3. Valid parsed `/Catalog` object.
4. Page count matches source document page count exactly.
5. All page content streams successfully inflate and execute without syntax errors.
