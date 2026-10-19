# Startup-PDF Design System

**Document ID:** DES-SYS-001  
**Project:** Startup-PDF  
**Phase:** 2 of 14 — Shared Product Contracts, Tool Catalog, Design System & API Boundaries  
**Date:** 2026-10-18  

---

## 1. Design Philosophy & Visual Direction

Startup-PDF embraces a **restrained, professional, high-clarity** design aesthetic:
- **Clean & Functional:** Built on an intentional neutral grayscale foundation (zinc/slate).
- **One Restrained Accent:** Crimson/Red (`#E53935` / `#DC2626`) reserved strictly for primary calls-to-action and brand identification.
- **Accessible Contrast:** Meets WCAG 2.1 AA standards (minimum 4.5:1 text contrast ratio) across both light and dark modes.
- **Minimal Decoration:** No heavy glowing cards, neon gradients, or artificial AI-dashboard decorations. Borders are subtle 1px solids; elevations are disciplined.
- **Clear Document States:** Distinct, unambiguous visual indicators for file upload, progress, completion, and error states.

---

## 2. Shared Design Tokens

### 2.1 Color Tokens
| Token | Light Value | Dark Value | Purpose |
|:---|:---:|:---:|:---|
| `color-bg-canvas` | `#FFFFFF` | `#09090B` | Primary page background |
| `color-bg-surface` | `#F4F4F5` | `#18181B` | Card, container, and drop-zone background |
| `color-bg-elevated` | `#FFFFFF` | `#27272A` | Modals, flyouts, and floating dialogs |
| `color-border-subtle` | `#E4E4E7` | `#27272A` | Standard divider and card border |
| `color-border-strong` | `#A1A1AA` | `#52525B` | Active input or hover border |
| `color-text-primary` | `#09090B` | `#FAFAFA` | Primary titles, body text, and headings |
| `color-text-secondary` | `#71717A` | `#A1A1AA` | Supporting labels, subtitles, hints |
| `color-text-muted` | `#A1A1AA` | `#71717A` | Disabled text, subtle footers |
| `color-accent-default` | `#DC2626` | `#EF4444` | Primary brand accent and action button |
| `color-accent-hover` | `#B91C1C` | `#DC2626` | Interactive hover state for accent |
| `color-state-success` | `#16A34A` | `#22C55E` | Succeeded job, valid file, verified badge |
| `color-state-warning` | `#D97706` | `#F59E0B` | Consent required, file size advisory |
| `color-state-error` | `#DC2626` | `#EF4444` | Validation failure, rejected file, job error |
| `color-state-info` | `#2563EB` | `#3B82F6` | Informational callouts and tooltips |

### 2.2 Typography Scale
| Token | Font Size | Line Height | Weight | Usage |
|:---|:---:|:---:|:---:|:---|
| `type-display` | 32px / 2rem | 1.2 | Bold (700) | Landing hero headlines |
| `type-h1` | 24px / 1.5rem | 1.3 | SemiBold (600) | Workspace & tool titles |
| `type-h2` | 20px / 1.25rem | 1.4 | SemiBold (600) | Section headers, card titles |
| `type-h3` | 16px / 1rem | 1.4 | Medium (500) | Group headers, dialog titles |
| `type-body` | 14px / 0.875rem | 1.5 | Regular (400) | Primary document text, descriptions |
| `type-caption` | 12px / 0.75rem | 1.4 | Regular (400) | Timestamps, file size notes, metadata |
| `type-mono` | 13px / 0.8125rem | 1.5 | Regular (400) | File hashes, IDs, error codes |

### 2.3 Spacing Scale
| Token | Value | Tailwind Class | Flutter Value |
|:---|:---:|:---:|:---:|
| `space-xxs` | 2px | `0.5` | `2.0` |
| `space-xs` | 4px | `1` | `4.0` |
| `space-sm` | 8px | `2` | `8.0` |
| `space-md` | 16px | `4` | `16.0` |
| `space-lg` | 24px | `6` | `24.0` |
| `space-xl` | 32px | `8` | `32.0` |
| `space-2xl` | 48px | `12` | `48.0` |

### 2.4 Border Radius
| Token | Value | Usage |
|:---|:---:|:---|
| `radius-sm` | 4px | Badges, tags, small controls |
| `radius-md` | 8px | Buttons, inputs, dropdown items |
| `radius-lg` | 12px | Cards, drop-zones, containers |
| `radius-xl` | 16px | Modals, floating sheets |
| `radius-full` | 9999px | Circular avatars, pills |

### 2.5 Focus & Elevation
- **Focus Rings:** 2px solid ring with 2px offset (`ring-2 ring-red-500 ring-offset-2`).
- **Elevation:**
  - Flat: No shadow, 1px border (`border border-zinc-200 dark:border-zinc-800`).
  - Overlay: `shadow-md` for dropdowns, `shadow-xl` for modal dialogs.
