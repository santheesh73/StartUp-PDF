import { z } from "zod";

export const JobFileDescriptorSchema = z.object({
  fileId: z.string().uuid(),
  filename: z.string().min(1),
  sizeBytes: z.number().int().nonnegative().optional(),
  contentType: z.string().optional(),
});

export const JobRequestSchema = z.object({
  toolId: z.string().regex(/^[a-z0-9-]+$/),
  parameters: z.record(z.unknown()).default({}),
  files: z.array(JobFileDescriptorSchema).min(1, "At least one input file is required"),
});

export type JobRequest = z.infer<typeof JobRequestSchema>;
export type JobFileDescriptor = z.infer<typeof JobFileDescriptorSchema>;

export const JobResponseSchema = z.object({
  jobId: z.string().uuid(),
  toolId: z.string(),
  status: z.enum(["pending", "processing", "completed", "failed", "cancelled"]),
  progressPercent: z.number().int().min(0).max(100).default(0),
  createdAt: z.string(),
  completedAt: z.string().nullable().optional(),
  result: z
    .object({
      outputFileId: z.string(),
      filename: z.string(),
      sizeBytes: z.number().int(),
      downloadUrl: z.string(),
      mimeType: z.string().optional(),
      metadata: z.record(z.unknown()).optional(),
    })
    .nullable()
    .optional(),
  error: z
    .object({
      code: z.string(),
      message: z.string(),
      details: z.record(z.unknown()).optional(),
    })
    .nullable()
    .optional(),
});

export type JobResponse = z.infer<typeof JobResponseSchema>;
