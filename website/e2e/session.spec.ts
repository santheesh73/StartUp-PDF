import { expect, test } from "@playwright/test";
import { choose, fixture, PASSWORD, signUpFor } from "./helpers";

test("sign-in survives a reload, and sign-out ends it", async ({ page, context }) => {
  const email = await signUpFor(page, "merge-pdf");
  await page.reload();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();

  const cookies = await context.cookies("http://localhost:8000/api/v1/auth");
  expect(cookies).toHaveLength(1);
  expect(cookies[0]).toMatchObject({ httpOnly: true, secure: true, sameSite: "Strict" });
  const stored = await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }));
  expect(stored).not.toContain(cookies[0].value);
  expect(stored).not.toContain(email);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("banner").getByRole("button", { name: "Sign in" })).toBeVisible();
  expect(await context.cookies("http://localhost:8000/api/v1/auth")).toHaveLength(0);

  await page.goto("/sign-in?next=/tools/ocr-pdf");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("not-the-password");
  await page.locator("form").getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("form").getByRole("alert")).toBeVisible();
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.locator("form").getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/tools\/ocr-pdf$/);
});

test("a visitor without a session is sent to the sign-in page", async ({ page }) => {
  await page.goto("/tools/repair-pdf");
  await choose(page, fixture("report.pdf"));
  await page.getByRole("button", { name: /^Start / }).click();
  await expect(page).toHaveURL(/\/sign-in\?next=%2Ftools%2Frepair-pdf$/);
});

test("nothing is uploaded before the user starts", async ({ page }) => {
  await signUpFor(page, "redact-pdf");
  const uploads: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST") uploads.push(request.url());
  });
  await choose(page, fixture("report.pdf"));
  await page.locator("#setting-terms").fill("anything");
  await page.waitForTimeout(500);
  expect(uploads).toEqual([]);
});
