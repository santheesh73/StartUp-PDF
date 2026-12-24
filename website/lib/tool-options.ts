/**
 * What each tool asks the user for. The names of the fields are the parameter names of the
 * server, so a tool without its own `parameters` function sends the visible fields as they are.
 */

import { parsePageRanges } from "./validation";

export type FieldValue = string | boolean;
export type Values = Record<string, FieldValue>;

export interface Field {
  name: string;
  label: string;
  kind:
    | "text"
    | "textarea"
    | "password"
    | "number"
    | "select"
    | "checkbox"
    | "pages"
    | "drawing"
    | "image";
  value: FieldValue;
  hint?: string;
  options?: { value: string; label: string }[];
  min?: number;
  max?: number;
  maxLength?: number;
  required?: boolean;
  showIf?: (values: Values) => boolean;
}

export interface ToolOptions {
  minFiles?: number;
  maxFiles?: number;
  /** Names for the positions of the files, such as original and revised. */
  fileLabels?: string[];
  fields: Field[];
  /** Tools whose settings need more than simple fields. */
  editor?: "edit" | "forms";
  check?: (values: Values) => string | null;
  parameters?: (values: Values) => Record<string, unknown>;
}

const MAX_FILES = 10; // The same as MAX_FILES_PER_JOB on the server

const pages = (label = "Pages"): Field => ({
  name: "pages",
  label,
  kind: "pages",
  value: "",
  hint: "Leave empty for all pages, or enter pages such as 1-3, 5. You can also enter odd or even.",
});

const somePages = (label: string, name = "pages"): Field => ({
  name,
  label,
  kind: "pages",
  value: "",
  required: true,
  hint: "For example 1-3, 5. You can also enter odd or even.",
});

const language = (showIf?: Field["showIf"]): Field => ({
  name: "language",
  label: "Language of the document",
  kind: "select",
  value: "eng",
  options: [
    { value: "eng", label: "English" },
    { value: "tam", label: "Tamil" },
    { value: "tam+eng", label: "Tamil and English" },
  ],
  showIf,
});

/** Asked again for every document, and never filled in beforehand. */
const consent: Field = {
  name: "userConsent",
  label: "I agree that the text of this document is sent to an AI provider",
  kind: "checkbox",
  value: false,
  required: true,
};

/** The same as LANGUAGES on the server. */
export const LANGUAGES = [
  "Bengali", "Dutch", "English", "French", "German", "Greek", "Gujarati", "Hindi", "Italian",
  "Kannada", "Malayalam", "Marathi", "Polish", "Portuguese", "Punjabi", "Russian", "Spanish",
  "Tamil", "Telugu", "Turkish", "Ukrainian", "Vietnamese",
];

const imagePage: Field[] = [
  {
    name: "pageSize",
    label: "Page size",
    kind: "select",
    value: "fit",
    options: [
      { value: "fit", label: "Same shape as the image" },
      { value: "a4", label: "A4" },
      { value: "letter", label: "US Letter" },
    ],
  },
  { name: "margin", label: "Margin (points)", kind: "number", value: "0", min: 0, max: 200 },
];

const PERMISSIONS: [string, string][] = [
  ["canPrint", "Allow printing"],
  ["canCopy", "Allow copying of text and images"],
  ["canModify", "Allow changes to the content"],
  ["canAnnotate", "Allow comments"],
  ["canFillForms", "Allow filling in forms"],
  ["canAssemble", "Allow adding, deleting and rotating pages"],
];

const lines = (value: FieldValue): string[] =>
  String(value)
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

/** Read areas such as "1, 72, 100, 200, 20" (page, left, top, width, height). */
export function parseAreas(
  value: FieldValue
): { page: number; x: number; y: number; width: number; height: number }[] | null {
  const areas = lines(value).map((line) => {
    const parts = line.split(/[,;\s]+/).filter(Boolean);
    const [page, x, y, width, height] = parts.map(Number);
    const valid =
      parts.length === 5 &&
      [page, x, y, width, height].every(Number.isFinite) &&
      Number.isInteger(page) &&
      page > 0 &&
      x >= 0 &&
      y >= 0 &&
      width > 0 &&
      height > 0;
    return valid ? { page, x, y, width, height } : null;
  });
  return areas.some((area) => area === null) ? null : (areas as NonNullable<(typeof areas)[0]>[]);
}

const isDigital = (v: Values) => v.mode === "digital";
const isVisible = (v: Values) => !isDigital(v) || v.visible === true;
const isCustom = (v: Values) => v.profile === "custom";

export const TOOL_OPTIONS: Record<string, ToolOptions> = {
  "merge-pdf": { minFiles: 2, maxFiles: MAX_FILES, fields: [] },
  "split-pdf": {
    fields: [
      {
        name: "ranges",
        label: "Page ranges",
        kind: "pages",
        value: "",
        hint: "Each range becomes one file, for example 1-3, 4-6. Leave empty for one file per page.",
      },
    ],
  },
  "remove-pages": { fields: [somePages("Pages to delete")] },
  "extract-pages": { fields: [somePages("Pages to keep")] },
  "organize-pages": {
    fields: [
      {
        name: "order",
        label: "New order of all pages",
        kind: "text",
        value: "",
        required: true,
        hint: "Every page number once, for example 3, 1, 2 for a document with three pages.",
      },
    ],
    check: (v) =>
      /^\s*\d+(\s*[,;\s]\s*\d+)*\s*$/.test(String(v.order))
        ? null
        : "Enter page numbers with commas between them, such as 3, 1, 2.",
  },
  "compress-pdf": {
    fields: [
      {
        name: "profile",
        label: "Compression",
        kind: "select",
        value: "recommended",
        options: [
          { value: "high_quality", label: "High quality (images up to 300 DPI)" },
          { value: "recommended", label: "Recommended (images up to 150 DPI)" },
          { value: "maximum", label: "Smallest file (images up to 100 DPI)" },
          { value: "custom", label: "Custom" },
        ],
      },
      {
        name: "targetDpi",
        label: "Highest image resolution (DPI)",
        kind: "number",
        value: "150",
        min: 72,
        max: 600,
        showIf: isCustom,
      },
      {
        name: "imageQuality",
        label: "Image quality (10 to 100)",
        kind: "number",
        value: "75",
        min: 10,
        max: 100,
        showIf: isCustom,
      },
      {
        name: "stripMetadata",
        label: "Remove the document information, such as title and author",
        kind: "checkbox",
        value: false,
      },
    ],
  },
  "repair-pdf": { fields: [] },
  "jpg-to-pdf": { maxFiles: MAX_FILES, fields: imagePage },
  "scan-to-pdf": {
    maxFiles: MAX_FILES,
    fields: [
      ...imagePage,
      {
        name: "ocr",
        label: "Recognize the text, so that it can be searched",
        kind: "checkbox",
        value: false,
      },
      language((v) => v.ocr === true),
    ],
  },
  "pdf-to-jpg": {
    fields: [
      pages(),
      {
        name: "dpi",
        label: "Resolution",
        kind: "select",
        value: "150",
        options: [
          { value: "96", label: "Screen (96 DPI)" },
          { value: "150", label: "Standard (150 DPI)" },
          { value: "300", label: "Print (300 DPI)" },
        ],
      },
      { name: "quality", label: "Image quality (20 to 95)", kind: "number", value: "85", min: 20, max: 95 },
    ],
  },
  "rotate-pdf": {
    fields: [
      {
        name: "angle",
        label: "Rotation",
        kind: "select",
        value: "90",
        options: [
          { value: "90", label: "90° clockwise" },
          { value: "180", label: "180°" },
          { value: "270", label: "90° counterclockwise" },
        ],
      },
      pages(),
    ],
  },
  "page-numbers": {
    fields: [
      {
        name: "position",
        label: "Position",
        kind: "select",
        value: "bottom-center",
        options: ["Bottom", "Top"].flatMap((v) =>
          ["center", "left", "right"].map((h) => ({
            value: `${v.toLowerCase()}-${h}`,
            label: `${v} ${h}`,
          }))
        ),
      },
      {
        name: "format",
        label: "Text",
        kind: "text",
        value: "Page {n} of {total}",
        required: true,
        maxLength: 100,
        hint: "{n} becomes the page number and {total} the number of the last page.",
      },
      { name: "startNumber", label: "First number", kind: "number", value: "1", min: 0, max: 1000000 },
      { name: "fontSize", label: "Text size (points)", kind: "number", value: "12", min: 6, max: 72 },
      pages(),
    ],
    check: (v) => (String(v.format).includes("{n}") ? null : "The text must contain {n}."),
  },
  watermark: {
    fields: [
      { name: "text", label: "Watermark text", kind: "text", value: "", required: true, maxLength: 200 },
      {
        name: "opacity",
        label: "Strength",
        kind: "select",
        value: "0.3",
        options: [
          { value: "0.15", label: "Light" },
          { value: "0.3", label: "Medium" },
          { value: "0.6", label: "Strong" },
        ],
      },
      { name: "rotation", label: "Angle (degrees)", kind: "number", value: "45", min: -360, max: 360 },
      { name: "fontSize", label: "Text size (points)", kind: "number", value: "48", min: 8, max: 144 },
      pages(),
    ],
  },
  "crop-pdf": {
    fields: [
      ...["Top", "Right", "Bottom", "Left"].map(
        (side): Field => ({
          name: side.toLowerCase(),
          label: `${side} (points)`,
          kind: "number",
          value: "36",
          min: 0,
          max: 14400,
        })
      ),
      { ...pages(), hint: `${pages().hint} 72 points are one inch.` },
    ],
  },
  "edit-pdf": { fields: [], editor: "edit" },
  "pdf-forms": { fields: [], editor: "forms" },
  "protect-pdf": {
    fields: [
      { name: "password", label: "Password", kind: "password", value: "", required: true },
      { name: "confirm", label: "Repeat the password", kind: "password", value: "", required: true },
      ...PERMISSIONS.map(
        ([name, label]): Field => ({ name, label, kind: "checkbox", value: true })
      ),
      {
        name: "ownerPassword",
        label: "Owner password (optional)",
        kind: "password",
        value: "",
        hint: "Needed to change the permissions later. It must differ from the password.",
        showIf: (v) => PERMISSIONS.some(([name]) => v[name] === false),
      },
    ],
    check: (v) => {
      if (v.password !== v.confirm) return "The two passwords are not the same.";
      if (v.ownerPassword && v.ownerPassword === v.password)
        return "The owner password must differ from the password.";
      return null;
    },
    parameters: (v) => ({
      password: v.password,
      ...(v.ownerPassword ? { ownerPassword: v.ownerPassword } : {}),
      permissions: Object.fromEntries(PERMISSIONS.map(([name]) => [name, v[name] === true])),
    }),
  },
  "unlock-pdf": {
    fields: [
      {
        name: "password",
        label: "Password of the document",
        kind: "password",
        value: "",
        hint: "Leave empty if the document opens without a password but limits what you can do.",
      },
    ],
    parameters: (v) => ({ password: v.password }),
  },
  "redact-pdf": {
    fields: [
      {
        name: "terms",
        label: "Text to remove",
        kind: "textarea",
        value: "",
        hint: "One entry per line. Every place where the text appears is removed.",
      },
      {
        name: "areas",
        label: "Areas to remove",
        kind: "textarea",
        value: "",
        hint:
          "One area per line: page, distance from the left, distance from the top, width, height. " +
          "In points (72 points are one inch), for example 1, 72, 100, 200, 20.",
      },
      {
        name: "sanitizeMetadata",
        label: "Also remove the document information, such as title and author",
        kind: "checkbox",
        value: true,
      },
      {
        name: "confirmed",
        label: "I understand that redaction cannot be undone and that I must check the result",
        kind: "checkbox",
        value: false,
        required: true,
      },
    ],
    check: (v) => {
      const areas = parseAreas(v.areas);
      if (areas === null) return "Each area needs five numbers, such as 1, 72, 100, 200, 20.";
      if (!areas.length && !lines(v.terms).length)
        return "Enter the text or the areas to remove.";
      return null;
    },
    parameters: (v) => ({
      terms: lines(v.terms),
      regions: parseAreas(v.areas),
      sanitizeMetadata: v.sanitizeMetadata,
    }),
  },
  "sign-pdf": {
    fields: [
      {
        name: "mode",
        label: "Kind of signature",
        kind: "select",
        value: "visual",
        options: [
          { value: "visual", label: "Visible signature (a picture on the page)" },
          { value: "digital", label: "Digital signature (shows if the document was changed)" },
        ],
      },
      { name: "signerName", label: "Name of the signer", kind: "text", value: "", required: true, maxLength: 256 },
      {
        name: "certPem",
        label: "Certificate (PEM, optional)",
        kind: "textarea",
        value: "",
        hint: "Without a certificate, a self-signed one is created. Readers then show that the identity is not verified.",
        showIf: isDigital,
      },
      {
        name: "keyPem",
        label: "Private key (PEM)",
        kind: "textarea",
        value: "",
        hint: "The key is sent to our server, stored encrypted and deleted when the job ends.",
        showIf: (v) => isDigital(v) && Boolean(v.certPem),
      },
      {
        name: "keyPassword",
        label: "Password of the private key (optional)",
        kind: "password",
        value: "",
        showIf: (v) => isDigital(v) && Boolean(v.certPem),
      },
      { name: "reason", label: "Reason (optional)", kind: "text", value: "", showIf: isDigital },
      { name: "location", label: "Place (optional)", kind: "text", value: "", showIf: isDigital },
      {
        name: "visible",
        label: "Also show the signature on the page",
        kind: "checkbox",
        value: false,
        showIf: isDigital,
      },
      {
        name: "signatureType",
        label: "Look of the signature",
        kind: "select",
        value: "typed",
        options: [
          { value: "typed", label: "Name in handwriting style" },
          { value: "drawn", label: "Draw it" },
          { value: "image", label: "Use an image" },
        ],
        showIf: isVisible,
      },
      {
        name: "drawing",
        label: "Your signature",
        kind: "drawing",
        value: "",
        required: true,
        showIf: (v) => isVisible(v) && v.signatureType === "drawn",
      },
      {
        name: "image",
        label: "Image of your signature",
        kind: "image",
        value: "",
        required: true,
        showIf: (v) => isVisible(v) && v.signatureType === "image",
      },
      { name: "pageNumber", label: "Page", kind: "number", value: "1", min: 1, max: 100000, showIf: isVisible },
      { name: "x", label: "From the left (points)", kind: "number", value: "72", min: 0, max: 20000, showIf: isVisible },
      { name: "y", label: "From the top (points)", kind: "number", value: "72", min: 0, max: 20000, showIf: isVisible },
      { name: "width", label: "Width (points)", kind: "number", value: "180", min: 10, max: 20000, showIf: isVisible },
      { name: "height", label: "Height (points)", kind: "number", value: "60", min: 8, max: 20000, showIf: isVisible },
    ],
    check: (v) =>
      isDigital(v) && v.certPem && !v.keyPem ? "Enter the private key of the certificate." : null,
    parameters: (v) => {
      const image = { drawn: v.drawing, image: v.image }[String(v.signatureType)];
      return {
        mode: v.mode,
        signerName: v.signerName,
        ...(isDigital(v)
          ? Object.fromEntries(
              ["certPem", "keyPem", "keyPassword", "reason", "location"]
                .filter((name) => v[name])
                .map((name) => [name, v[name]])
            )
          : {}),
        ...(isVisible(v)
          ? {
              visualSignature: {
                signerName: v.signerName,
                signatureType: v.signatureType,
                ...(image ? { imageBase64: image } : {}),
                ...Object.fromEntries(
                  ["pageNumber", "x", "y", "width", "height"].map((name) => [name, Number(v[name])])
                ),
              },
            }
          : {}),
      };
    },
  },
  "compare-pdf": {
    minFiles: 2,
    maxFiles: 2,
    fileLabels: ["Original", "New version"],
    fields: [],
  },
  "ocr-pdf": { fields: [language(), pages()] },
  "pdf-to-pdfa": {
    fields: [
      {
        name: "conformanceLevel",
        label: "PDF/A level",
        kind: "select",
        value: "PDF/A-2b",
        options: [
          { value: "PDF/A-2b", label: "PDF/A-2b (recommended)" },
          { value: "PDF/A-1b", label: "PDF/A-1b (oldest, no transparency)" },
          { value: "PDF/A-3b", label: "PDF/A-3b" },
        ],
      },
    ],
  },
  "word-to-pdf": { fields: [] },
  "powerpoint-to-pdf": { fields: [] },
  "excel-to-pdf": {
    fields: [
      {
        name: "sheets",
        label: "Sheets",
        kind: "textarea",
        value: "",
        hint: "Names of the sheets to convert, one per line. Leave empty for all sheets.",
      },
      {
        name: "fitColumnsToPage",
        label: "Make wide sheets fit on the page",
        kind: "checkbox",
        value: true,
      },
      { name: "showGridlines", label: "Print the grid lines", kind: "checkbox", value: false },
    ],
    parameters: (v) => ({
      ...(lines(v.sheets).length > 0 && { sheets: lines(v.sheets) }),
      fitColumnsToPage: v.fitColumnsToPage,
      showGridlines: v.showGridlines,
    }),
  },
  "html-to-pdf": {
    fields: [
      {
        name: "pageSize",
        label: "Page size",
        kind: "select",
        value: "A4",
        options: [
          { value: "A4", label: "A4" },
          { value: "Letter", label: "US Letter" },
        ],
      },
      { name: "landscape", label: "Landscape", kind: "checkbox", value: false },
    ],
  },
  "pdf-to-word": { fields: [] },
  "pdf-to-powerpoint": { fields: [] },
  "pdf-to-excel": { fields: [] },
  "pdf-to-markdown": { fields: [] },
  "ai-summarizer": {
    fields: [
      {
        name: "maxWords",
        label: "Longest summary (words)",
        kind: "number",
        value: "250",
        min: 50,
        max: 1000,
      },
      consent,
    ],
  },
  "translate-pdf": {
    fields: [
      {
        name: "targetLanguage",
        label: "Translate into",
        kind: "select",
        value: "Tamil",
        options: LANGUAGES.map((name) => ({ value: name, label: name })),
      },
      consent,
    ],
  },
};

const NO_OPTIONS: ToolOptions = { fields: [] };

export function toolOptions(toolId: string): ToolOptions {
  return TOOL_OPTIONS[toolId] ?? NO_OPTIONS;
}

export function initialValues(options: ToolOptions): Values {
  return Object.fromEntries(options.fields.map((field) => [field.name, field.value]));
}

export function visibleFields(options: ToolOptions, values: Values): Field[] {
  return options.fields.filter((field) => !field.showIf || field.showIf(values));
}

export function fieldError(field: Field, value: FieldValue): string | null {
  if (field.kind === "checkbox") return field.required && !value ? "Please confirm this." : null;
  const text = String(value).trim();
  if (!text) {
    return field.required || field.kind === "number" ? `${field.label}: please fill this in.` : null;
  }
  if (field.kind === "number") {
    const number = Number(text);
    const { min = -Infinity, max = Infinity } = field;
    if (!Number.isFinite(number) || number < min || number > max) {
      return `${field.label}: enter a number from ${min} to ${max}.`;
    }
  }
  if (field.kind === "pages" && !["odd", "even"].includes(text.toLowerCase())) {
    const parsed = parsePageRanges(text);
    if (!parsed.valid) return parsed.error ?? "Enter pages such as 1-3, 5.";
  }
  return null;
}

/** The first problem with the settings, or null if the tool can start. */
export function settingsError(options: ToolOptions, values: Values): string | null {
  for (const field of visibleFields(options, values)) {
    const error = fieldError(field, values[field.name]);
    if (error) return error;
  }
  return options.check?.(values) ?? null;
}

export function toParameters(options: ToolOptions, values: Values): Record<string, unknown> {
  if (options.parameters) return options.parameters(values);
  const result: Record<string, unknown> = {};
  for (const field of visibleFields(options, values)) {
    const value = values[field.name];
    if (field.kind === "number" || (field.kind === "select" && String(value).trim() !== "" && !Number.isNaN(Number(value)))) {
      result[field.name] = Number(value);
    } else if (typeof value === "boolean" || value.trim()) {
      result[field.name] = typeof value === "boolean" ? value : value.trim();
    }
  }
  return result;
}

/** The chosen settings for the review. Secrets and pictures are not repeated. */
export function describeSettings(
  options: ToolOptions,
  values: Values
): { label: string; value: string }[] {
  return visibleFields(options, values).flatMap((field) => {
    const value = values[field.name];
    if (field.name === "confirm" || field.name === "confirmed") return [];
    if (field.kind === "checkbox") return [{ label: field.label, value: value ? "Yes" : "No" }];
    if (!value) return field.kind === "pages" ? [{ label: field.label, value: "All" }] : [];
    const hidden = field.kind === "password" || /pem$/i.test(field.name);
    if (hidden || field.kind === "drawing" || field.kind === "image") {
      return [{ label: field.label, value: "Entered" }];
    }
    const option = field.options?.find((o) => o.value === value);
    return [{ label: field.label, value: option?.label ?? String(value) }];
  });
}
