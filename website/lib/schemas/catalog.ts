import { z } from "zod";

export const ToolCategorySchema = z.enum([
  "organize",
  "optimize",
  "convert-to-pdf",
  "convert-from-pdf",
  "edit",
  "security",
  "scan",
  "ai",
]);

export type ToolCategory = z.infer<typeof ToolCategorySchema>;

export const ExecutionModeSchema = z.enum([
  "local",
  "browser",
  "server",
  "hybrid",
]);

export type ExecutionMode = z.infer<typeof ExecutionModeSchema>;

export const ToolAvailabilitySchema = z.enum([
  "planned",
  "in_development",
  "available",
  "temporarily_unavailable",
]);

export type ToolAvailability = z.infer<typeof ToolAvailabilitySchema>;

export const PlatformStatusSchema = z.object({
  server: ToolAvailabilitySchema,
  website: ToolAvailabilitySchema,
  mobile: ToolAvailabilitySchema,
});

export const ToolSummarySchema = z.object({
  id: z.string().regex(/^[a-z0-9-]+$/),
  name: z.string().min(1),
  displayName: z.string().optional(),
  category: ToolCategorySchema,
  icon: z.string().optional(),
  route: z.string().min(1),
  executionModes: z.array(ExecutionModeSchema).min(1),
  requiresNetwork: z.boolean().default(false),
  status: ToolAvailabilitySchema,
  platformStatus: PlatformStatusSchema,
});

export type ToolSummary = z.infer<typeof ToolSummarySchema>;

export const ToolItemSchema = ToolSummarySchema.extend({
  description: z.string(),
  inputTypes: z.array(z.string()).min(1),
  outputTypes: z.array(z.string()).min(1),
  supportsBatch: z.boolean().default(false),
  preservesOriginal: z.boolean().default(true),
  requiresPassword: z.boolean().default(false),
  requiresUserConfirmation: z.boolean().default(false),
  capabilities: z.array(z.string()).default([]),
  availability: ToolAvailabilitySchema,
  limitations: z.array(z.string()).default([]),
  candidateEngines: z.array(z.string()).optional(),
  licensingAndSecurityNotes: z.string().optional(),
  acceptanceCriteria: z.array(z.string()).optional(),
});

export type ToolItem = z.infer<typeof ToolItemSchema>;

export const ToolListResponseSchema = z.object({
  count: z.number().int().nonnegative(),
  tools: z.array(ToolSummarySchema),
});

export type ToolListResponse = z.infer<typeof ToolListResponseSchema>;

export const HealthResponseSchema = z.object({
  status: z.enum(["healthy", "degraded", "unhealthy"]),
  version: z.string(),
  timestamp: z.string(),
  engines: z.record(z.string(), z.string()),
});

export type HealthResponse = z.infer<typeof HealthResponseSchema>;

export const ErrorResponseSchema = z.object({
  code: z.string(),
  error: z.string().optional(),
  message: z.string(),
  details: z.record(z.string(), z.unknown()).optional().default({}),
  correlationId: z.string().nullish(),
  retryable: z.boolean().optional().default(false),
});

export type ErrorResponse = z.infer<typeof ErrorResponseSchema>;
