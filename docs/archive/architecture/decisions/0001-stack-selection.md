# ADR 0001: Core Technology Stack & Platform Architecture Selection

**Date:** 2026-10-18  
**Status:** Accepted  
**Deciders:** Principal Software Architect, Senior Full-Stack Engineer, Mobile Lead

---

## 1. Context and Problem Statement

Startup-PDF requires a cross-platform architecture that delivers:
1. An offline-first mobile application capable of executing high-performance PDF manipulation directly on-device.
2. An online website workspace accessible from any modern desktop browser.
3. An optional, decoupled processing backend for complex format conversions and asynchronous workloads.
4. Compliance with strict privacy principles and open-source licensing without viral copyleft contamination.

---

## 2. Alternatives Considered

### 2.1 Mobile Framework
- **Option A (Chosen): Flutter (Dart)**
  - *Pros:* High-performance rendering engine (Impeller/Skia), direct C/C++ FFI interop for PDFium bindings, single unified codebase for Android and iOS, mature ecosystem.
  - *Cons:* Binary size overhead compared to pure native Swift/Kotlin.
- **Option B: React Native**
  - *Cons:* Bridge overhead for heavy binary buffer streaming; FFI support less direct than Dart FFI.
- **Option C: Separate Native iOS (Swift) & Android (Kotlin)**
  - *Cons:* Doubles development overhead for 33 planned tools; requires implementing PDF manipulation logic twice.

### 2.2 Web Framework
- **Option A (Chosen): Next.js 14+ (App Router, TypeScript, Tailwind CSS)**
  - *Pros:* React Server Components for SEO public pages; client components for interactive PDF workspace; strict TypeScript safety; ecosystem standard.
  - *Cons:* Server runtime requirements for dynamic SSR (can be statically exported if needed).
- **Option B: Pure Client SPA (Vite + React)**
  - *Cons:* Poor SEO for public product landing and documentation pages.

### 2.3 Backend Framework
- **Option A (Chosen): FastAPI (Python 3.11+)**
  - *Pros:* Native asynchronous I/O; first-class Pydantic v2 validation; automatic OpenAPI 3.1 contract generation; superior ecosystem for document processing, OCR (`ocrmypdf`), and AI integration (`google-genai`).
  - *Cons:* Higher memory footprint than Go or Rust.
- **Option B: Node.js (NestJS / Express)**
  - *Cons:* Limited high-quality open-source document manipulation and OCR libraries compared to Python ecosystem.
- **Option C: Go (Golang)**
  - *Cons:* Excellent raw concurrency, but limited mature native PDF editing and OCR bindings compared to Python's C++ bindings (`pikepdf`, QPDF, Tesseract).

---

## 3. Decision Outcome

**Chosen Stack:**
- **Mobile:** Flutter + Dart + Riverpod + GoRouter + PDFium FFI.
- **Website:** Next.js + TypeScript + Tailwind CSS + Zod.
- **Backend:** FastAPI + Python 3.11 + Pydantic v2 + `pikepdf` (QPDF) + Tesseract 5.
- **Contracts:** OpenAPI 3.1 + JSON Schemas.

---

## 4. Consequences and Trade-Offs

- **Positive:** Maximum architectural independence between mobile and web; zero dependencies on backend for offline mobile users; seamless type safety through OpenAPI and Zod schemas.
- **Negative:** Requires maintaining toolchain expertise across Dart, TypeScript, and Python; iOS compilation requires macOS CI runners while developers on Windows can compile Android and web targets.
