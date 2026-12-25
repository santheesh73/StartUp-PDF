import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

/**
 * Runs the production build of the website against the real API and the real worker.
 * Build the website first with NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1.
 * PYTHON names the interpreter that has the backend installed.
 */
const backend = path.resolve(__dirname, "../backend");
const python = process.env.PYTHON ?? "python";
const storage = path.resolve(__dirname, "test-results/storage");
const env = {
  ...(process.env as Record<string, string>),
  STORAGE_DIR: storage,
  TEMP_STORAGE_DIR: `${storage}/temp`,
  DB_PATH: `${storage}/e2e.db`,
  AUTH_REQUIRED: "true",
  AUTH_SECRET_KEY: "e2e-only-access-key-0123456789-abcdef",
  JOB_SECRETS_KEY: "e2e-only-secrets-key-9876543210-fedcba",
  CORS_ORIGINS: '["http://localhost:3000"]',
  // Every test signs up its own user from the same address
  RATE_LIMIT_AUTH_PER_MIN: "1000",
};

export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  expect: { timeout: 45_000 },
  fullyParallel: true,
  workers: 3,
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  use: { ...devices["Desktop Chrome"], baseURL: "http://localhost:3000", trace: "off" },
  webServer: [
    {
      command: `${python} -m uvicorn app.main:app --port 8000`,
      cwd: backend,
      env,
      url: "http://localhost:8000/api/v1/health/live",
      reuseExistingServer: false,
    },
    {
      command: `${python} -m app.worker`,
      cwd: backend,
      env,
      reuseExistingServer: false,
    },
    {
      command: "npm run start",
      url: "http://localhost:3000",
      reuseExistingServer: false,
    },
  ],
});
