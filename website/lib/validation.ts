/**
 * Startup-PDF Client-Side Validation Utilities.
 *
 * Implements strict client-side checks for file attributes, PDF signatures,
 * operation parameters, and filename sanitization.
 */

import { getToolById } from "./catalog";

export const MAX_UPLOAD_SIZE_BYTES = 50 * 1024 * 1024; // 50MB (mirrors backend settings)

export interface FileValidationResult {
  valid: boolean;
  error?: string;
}

/**
 * Validate that an uploaded file satisfies size, naming, and format invariants.
 */
export function validatePdfFile(
  file: File | Blob,
  options: { maxSizeBytes?: number; filename?: string } = {}
): FileValidationResult {
  const maxSize = options.maxSizeBytes ?? MAX_UPLOAD_SIZE_BYTES;

  if (file.size === 0) {
    return { valid: false, error: "Uploaded file is empty (0 bytes)." };
  }

  if (file.size > maxSize) {
    const mbLimit = Math.round(maxSize / (1024 * 1024));
    return {
      valid: false,
      error: `File size exceeds the server limit of ${mbLimit}MB.`,
    };
  }

  const name =
    options.filename || (typeof File !== "undefined" && file instanceof File ? file.name : "");

  if (name) {
    const lowerName = name.toLowerCase();
    if (!lowerName.endsWith(".pdf")) {
      return {
        valid: false,
        error: `Invalid file extension for "${name}". Only .pdf documents are supported.`,
      };
    }
  }

  if (file.type && file.type !== "application/pdf" && file.type !== "application/x-pdf") {
    return {
      valid: false,
      error: `Invalid MIME type "${file.type}". Expected application/pdf.`,
    };
  }

  return { valid: true };
}

/**
 * Verify that binary buffer contains the ISO 32000-1 %PDF- magic byte header.
 */
export function isPdfSignatureValid(buffer: ArrayBuffer | Uint8Array): boolean {
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  if (bytes.length < 5) return false;

  // Search within first 1024 bytes for %PDF- (ASCII: 37, 80, 68, 70, 45)
  const searchLimit = Math.min(bytes.length - 4, 1024);
  for (let i = 0; i <= searchLimit; i++) {
    if (
      bytes[i] === 0x25 && // %
      bytes[i + 1] === 0x50 && // P
      bytes[i + 2] === 0x44 && // D
      bytes[i + 3] === 0x46 && // F
      bytes[i + 4] === 0x2d // -
    ) {
      return true;
    }
  }

  return false;
}

/**
 * Sanitize untrusted filenames returned from user input or download headers.
 */
export function sanitizeFilename(name: string, fallback = "document_processed.pdf"): string {
  if (!name || typeof name !== "string") return fallback;

  // Strip path traversal sequences and leading slashes
  let sanitized = name
    .replace(/^.*[\\/]/, "")
    .replace(/\.\.+[/\\]/g, "")
    // Remove control characters (ASCII 0-31 and 127)
    .replace(/[\x00-\x1f\x7f]/g, "")
    // Remove illegal file characters on Windows/Linux
    .replace(/[<>:"/\\|?*]/g, "_")
    .trim();

  if (!sanitized || sanitized === "." || sanitized === "..") {
    sanitized = fallback;
  }

  if (!/\.[a-z0-9]{2,5}$/i.test(sanitized)) {
    sanitized = `${sanitized}.pdf`;
  }

  return sanitized;
}

/**
 * Parse page range string (e.g., "1, 3-5, 8") into a sorted, deduplicated array of 1-based page numbers.
 */
export function parsePageRanges(
  input: string,
  maxPages?: number
): { valid: boolean; pages?: number[]; error?: string } {
  const trimmed = input.trim();
  if (!trimmed || trimmed.toLowerCase() === "all") {
    return { valid: true, pages: undefined };
  }

  const lower = trimmed.toLowerCase();
  if (lower === "odd") {
    if (!maxPages || maxPages < 1) {
      return { valid: false, error: 'Cannot evaluate "odd" keyword without document page count.' };
    }
    const oddPages: number[] = [];
    for (let i = 1; i <= maxPages; i += 2) oddPages.push(i);
    return { valid: true, pages: oddPages };
  }

  if (lower === "even") {
    if (!maxPages || maxPages < 1) {
      return { valid: false, error: 'Cannot evaluate "even" keyword without document page count.' };
    }
    if (maxPages < 2) {
      return { valid: false, error: 'Document has only 1 page; no even pages exist.' };
    }
    const evenPages: number[] = [];
    for (let i = 2; i <= maxPages; i += 2) evenPages.push(i);
    return { valid: true, pages: evenPages };
  }

  const parts = trimmed.split(/[,;\s]+/).filter(Boolean);
  const pagesSet = new Set<number>();

  for (const part of parts) {
    if (part.includes("-")) {
      const [startStr, endStr] = part.split("-");
      const start = parseInt(startStr, 10);
      const end = parseInt(endStr, 10);

      if (isNaN(start) || isNaN(end) || start < 1 || end < start) {
        return {
          valid: false,
          error: `Invalid page range expression: "${part}". Expected format "start-end" with positive integers.`,
        };
      }

      if (maxPages && end > maxPages) {
        return {
          valid: false,
          error: `Page range ${part} exceeds document total of ${maxPages} pages.`,
        };
      }

      for (let p = start; p <= end; p++) {
        pagesSet.add(p);
      }
    } else {
      const p = parseInt(part, 10);
      if (isNaN(p) || p < 1) {
        return {
          valid: false,
          error: `Invalid page number: "${part}". Expected positive integer.`,
        };
      }

      if (maxPages && p > maxPages) {
        return {
          valid: false,
          error: `Page ${p} exceeds document total of ${maxPages} pages.`,
        };
      }

      pagesSet.add(p);
    }
  }

  const pages = Array.from(pagesSet).sort((a, b) => a - b);
  if (pages.length === 0) {
    return { valid: false, error: "No valid page numbers parsed from input." };
  }

  return { valid: true, pages };
}

/**
 * Validate rotate-pdf tool parameters.
 */
export function validateRotationParameters(parameters: Record<string, unknown>): {
  valid: boolean;
  error?: string;
  angle?: number;
  pages?: "all" | number[];
} {
  const rawAngle = parameters.angle ?? 90;
  const angle = Number(rawAngle);

  if (isNaN(angle) || angle % 90 !== 0) {
    return {
      valid: false,
      error: `Invalid rotation angle "${rawAngle}". Rotation must be a multiple of 90 degrees (e.g. 90, 180, 270).`,
    };
  }

  const normalizedAngle = ((angle % 360) + 360) % 360;

  let pages: "all" | number[] = "all";
  if (parameters.pages !== undefined && parameters.pages !== "all") {
    if (Array.isArray(parameters.pages)) {
      const validNumbers = parameters.pages.every(
        (p) => typeof p === "number" && Number.isInteger(p) && p > 0
      );
      if (!validNumbers) {
        return {
          valid: false,
          error: "Selected pages must be positive integers.",
        };
      }
      pages = (parameters.pages as number[]).sort((a, b) => a - b);
    } else if (typeof parameters.pages === "string") {
      const parsed = parsePageRanges(parameters.pages);
      if (!parsed.valid) {
        return { valid: false, error: parsed.error };
      }
      pages = parsed.pages ?? "all";
    } else {
      return {
        valid: false,
        error: "Pages parameter must be 'all', an array of numbers, or a range string.",
      };
    }
  }

  return {
    valid: true,
    angle: normalizedAngle,
    pages,
  };
}

/**
 * Validate page permutation order for organize-pages tool.
 * Every page from 1 to totalPages must appear exactly once.
 */
export function parsePermutation(
  input: string | number[],
  totalPages: number
): { valid: boolean; order?: number[]; error?: string } {
  if (totalPages < 1) {
    return { valid: false, error: "Document must contain at least 1 page." };
  }

  let numbers: number[];
  if (Array.isArray(input)) {
    numbers = input.map(Number);
  } else if (typeof input === "string") {
    const tokens = input.trim().split(/[,;\s]+/).filter(Boolean);
    numbers = tokens.map((t) => parseInt(t, 10));
  } else {
    return { valid: false, error: "Permutation must be a comma-separated string or array of page numbers." };
  }

  if (numbers.some(isNaN)) {
    return { valid: false, error: "Permutation contains non-numeric page values." };
  }

  if (numbers.length !== totalPages) {
    return {
      valid: false,
      error: `Expected exactly ${totalPages} pages in permutation sequence, got ${numbers.length}.`,
    };
  }

  const seen = new Set<number>();
  for (const n of numbers) {
    if (n < 1 || n > totalPages) {
      return {
        valid: false,
        error: `Page ${n} in permutation is out of bounds (1..${totalPages}).`,
      };
    }
    if (seen.has(n)) {
      return {
        valid: false,
        error: `Duplicate page number ${n} in permutation sequence. Each page must appear exactly once.`,
      };
    }
    seen.add(n);
  }

  return { valid: true, order: numbers };
}

/**
 * Validate page removal or extraction parameters.
 */
export function validatePageSelectionParameters(
  parameters: Record<string, unknown>,
  totalPages?: number
): { valid: boolean; pages?: number[]; error?: string } {
  const rawPages = parameters.pages;
  if (rawPages === undefined || rawPages === null) {
    return { valid: false, error: "Missing required 'pages' parameter." };
  }

  if (Array.isArray(rawPages)) {
    const nums = rawPages.map(Number);
    if (nums.some((n) => isNaN(n) || n < 1)) {
      return { valid: false, error: "All page numbers must be positive integers." };
    }
    if (totalPages && nums.some((n) => n > totalPages)) {
      return { valid: false, error: `One or more pages exceed document total of ${totalPages}.` };
    }
    return { valid: true, pages: Array.from(new Set(nums)).sort((a, b) => a - b) };
  }

  if (typeof rawPages === "string") {
    return parsePageRanges(rawPages, totalPages);
  }

  return { valid: false, error: "Invalid 'pages' format. Expected range string or array of integers." };
}

/** The file types that a tool accepts, from the catalog. */
export function acceptedExtensions(toolId: string): string[] {
  const types = getToolById(toolId)?.inputTypes.filter((type) => type.startsWith(".")) ?? [];
  return types.length ? types : [".pdf"];
}

/**
 * Validate input file for tool execution, handling both PDF and conversion formats.
 */
export function validateToolFile(
  file: File | Blob,
  toolId: string,
  options: { maxSizeBytes?: number; filename?: string } = {}
): FileValidationResult {
  const name =
    options.filename || (typeof File !== "undefined" && file instanceof File ? file.name : "");
  const lowerName = name.toLowerCase();

  const allowed = acceptedExtensions(toolId);
  if (allowed.length === 1 && allowed[0] === ".pdf") {
    return validatePdfFile(file, options);
  }

  const maxSize = options.maxSizeBytes ?? MAX_UPLOAD_SIZE_BYTES;
  if (file.size === 0) {
    return { valid: false, error: "Uploaded file is empty (0 bytes)." };
  }
  if (file.size > maxSize) {
    const mbLimit = Math.round(maxSize / (1024 * 1024));
    return {
      valid: false,
      error: `File size exceeds the server limit of ${mbLimit}MB.`,
    };
  }

  if (name && !allowed.some((ext) => lowerName.endsWith(ext))) {
    return {
      valid: false,
      error: `Invalid file extension for "${name}". Allowed formats for ${toolId}: ${allowed.join(", ")}`,
    };
  }

  return { valid: true };
}


