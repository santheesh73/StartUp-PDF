import { z } from "zod";

export const JobStatusSchema = z.enum([
  "queued",
  "processing",
  "succeeded",
  "failed",
  "cancelled",
  "expired",
  // Legacy aliases for backward compatibility
  "pending",
  "completed",
]);

export type JobStatus = z.infer<typeof JobStatusSchema>;

export const JobFileDescriptorSchema = z.object({
  fileId: z.string().uuid(),
  filename: z.string().min(1),
  sizeBytes: z.number().int().nonnegative().optional(),
  contentType: z.string().optional(),
});

export type JobFileDescriptor = z.infer<typeof JobFileDescriptorSchema>;

export const FileUploadResponseSchema = z.object({
  fileId: z.string().uuid(),
  filename: z.string().min(1),
  sizeBytes: z.number().int().positive(),
  contentType: z.string().default("application/pdf"),
  expiresAt: z.string(),
  uploadedAt: z.string(),
});

export type FileUploadResponse = z.infer<typeof FileUploadResponseSchema>;

export const JobRequestSchema = z.object({
  toolId: z.string().regex(/^[a-z0-9-]+$/),
  parameters: z.record(z.unknown()).default({}),
  files: z.array(JobFileDescriptorSchema).min(1, "At least one input file is required"),
  idempotencyKey: z.string().optional(),
  correlationId: z.string().optional(),
});

export type JobRequest = z.infer<typeof JobRequestSchema>;

export const JobResultSchema = z.object({
  outputFileId: z.string().uuid(),
  filename: z.string().min(1),
  sizeBytes: z.number().int().nonnegative(),
  downloadUrl: z.string().min(1),
  mimeType: z.string().optional(),
  expiresAt: z.string().datetime().optional().nullable(),
  metadata: z.record(z.unknown()).optional(),
});

export type JobResult = z.infer<typeof JobResultSchema>;

export const JobErrorDetailSchema = z.object({
  code: z.string().min(1),
  message: z.string().min(1),
  details: z.record(z.unknown()).optional(),
  retryable: z.boolean().default(false),
  correlationId: z.string().optional(),
});

export type JobErrorDetail = z.infer<typeof JobErrorDetailSchema>;

export const JobResponseSchema = z.object({
  jobId: z.string().uuid(),
  toolId: z.string().min(1),
  status: JobStatusSchema,
  progressPercent: z.number().int().min(0).max(100).default(0),
  createdAt: z.string(),
  completedAt: z.string().nullable().optional(),
  result: JobResultSchema.nullable().optional(),
  error: JobErrorDetailSchema.nullable().optional(),
});

export type JobResponse = z.infer<typeof JobResponseSchema>;

export const JobResultResponseSchema = z.object({
  jobId: z.string().uuid(),
  status: z.enum(["succeeded", "completed"]),
  result: JobResultSchema,
});

export type JobResultResponse = z.infer<typeof JobResultResponseSchema>;
