import fs from "node:fs";
import { expect, Page, test } from "@playwright/test";
import { choose, fixture, inspect, office, processAndDownload, signUpFor } from "./helpers";

const setting = (page: Page, name: string) => page.locator(`#setting-${name}`);
const marker = (page: number) => `PAGE${page}-MARKER`;
const REPORT = fixture("report.pdf");

const blocked: string[] = [];

test.beforeEach(({ page }) => {
  blocked.length = 0;
  page.on("console", (message) => {
    if (/Content Security Policy/i.test(message.text())) blocked.push(message.text());
  });
});

/** The content security policy must not block anything that our own pages need. */
test.afterEach(() => expect(blocked).toEqual([]));

test("merge-pdf joins two files in the chosen order", async ({ page }) => {
  await signUpFor(page, "merge-pdf");
  await choose(page, REPORT, fixture("tamil.pdf"));
  await page.getByRole("button", { name: "Move tamil.pdf up" }).click();
  const result = inspect(await processAndDownload(page));
  expect(result.problems).toEqual([]);
  expect(result.texts).toHaveLength(5);
  [1, 2, 1, 2, 3].forEach((number, i) => expect(result.texts[i]).toContain(marker(number)));
  await expect(page.getByTestId("job-result")).toContainText("Pages5");
});

test("split-pdf returns one file per range", async ({ page }) => {
  await signUpFor(page, "split-pdf");
  await choose(page, REPORT);
  await setting(page, "ranges").fill("1-2, 3");
  expect(inspect(await processAndDownload(page)).entries).toHaveLength(2);
});

test("remove-pages leaves nothing of the page in the file", async ({ page }) => {
  await signUpFor(page, "remove-pages");
  await choose(page, fixture("links.pdf"));
  await setting(page, "pages").fill("2");
  const result = inspect(await processAndDownload(page), "", [marker(1), marker(2), marker(3)]);
  expect(result.texts).toHaveLength(2);
  expect(result.found).toEqual([marker(1), marker(3)]);
});

test("extract-pages keeps only the chosen page", async ({ page }) => {
  await signUpFor(page, "extract-pages");
  await choose(page, REPORT);
  await setting(page, "pages").fill("3");
  const result = inspect(await processAndDownload(page));
  expect(result.texts).toHaveLength(1);
  expect(result.texts[0]).toContain(marker(3));
});

test("organize-pages puts the pages in the new order", async ({ page }) => {
  await signUpFor(page, "organize-pages");
  await choose(page, fixture("object_streams.pdf"));
  await setting(page, "order").fill("3, 1, 2");
  const result = inspect(await processAndDownload(page));
  [3, 1, 2].forEach((number, i) => expect(result.texts[i]).toContain(marker(number)));
});

test("rotate-pdf turns only the chosen page", async ({ page }) => {
  await signUpFor(page, "rotate-pdf");
  await choose(page, REPORT);
  await setting(page, "pages").fill("2");
  expect(inspect(await processAndDownload(page)).rotations).toEqual([0, 90, 0]);
});

test("crop-pdf makes the page smaller", async ({ page }) => {
  await signUpFor(page, "crop-pdf");
  await choose(page, REPORT);
  const before = inspect(REPORT).boxes[0];
  const after = inspect(await processAndDownload(page)).boxes[0];
  expect(after.map((v, i) => v - before[i])).toEqual([36, 36, -36, -36]);
});

test("page-numbers writes a number on every page", async ({ page }) => {
  await signUpFor(page, "page-numbers");
  await choose(page, REPORT);
  const { texts } = inspect(await processAndDownload(page));
  texts.forEach((text, i) => expect(text).toContain(`Page ${i + 1} of 3`));
});

test("watermark writes the text on every page", async ({ page }) => {
  await signUpFor(page, "watermark");
  await choose(page, REPORT);
  await setting(page, "text").fill("CONFIDENTIAL");
  const result = inspect(await processAndDownload(page));
  const before = inspect(REPORT);
  result.texts.forEach((text, i) => {
    expect(text).toContain("CONFIDENTIAL");
    expect(result.dark[i]).toBeGreaterThan(before.dark[i]);
  });
});

test("compress-pdf reports the size that it reached", async ({ page }) => {
  await signUpFor(page, "compress-pdf");
  await choose(page, REPORT);
  const file = await processAndDownload(page);
  expect(fs.statSync(file).size).toBeLessThanOrEqual(fs.statSync(REPORT).size);
  expect(inspect(file).texts).toHaveLength(3);
  await expect(page.getByTestId("job-result")).toContainText("Saved");
});

test("repair-pdf recovers damaged files and names what is lost", async ({ page }) => {
  await signUpFor(page, "repair-pdf");
  await choose(page, fixture("damaged_xref.pdf"));
  const result = inspect(await processAndDownload(page));
  expect(result.problems).toEqual([]);
  result.texts.forEach((text, i) => expect(text).toContain(marker(i + 1)));
  await page.getByRole("button", { name: "Process another file" }).click();

  await choose(page, fixture("truncated.pdf"));
  const { texts } = inspect(await processAndDownload(page));
  expect(texts[0]).toContain(marker(1));
  expect(texts[2]).toBe("");
  await expect(page.getByLabel("Notes about the result")).toContainText("3");
});

test("protect-pdf encrypts and unlock-pdf opens the result again", async ({ page }) => {
  await signUpFor(page, "protect-pdf");
  await choose(page, REPORT);
  await setting(page, "password").fill("e2e secret");
  await setting(page, "confirm").fill("something else");
  await expect(page.getByText("The two passwords are not the same.")).toBeVisible();
  await setting(page, "confirm").fill("e2e secret");
  await expect(page.locator("main")).not.toContainText("e2e secret");
  const protectedFile = await processAndDownload(page);
  const result = inspect(protectedFile, "e2e secret");
  expect([result.locked, result.revision]).toEqual([true, 6]);

  await page.goto("/tools/unlock-pdf");
  await choose(page, protectedFile);
  await setting(page, "password").fill("wrong");
  await page.getByRole("button", { name: /^Start / }).click();
  await expect(page.locator('[data-error-code="WRONG_PASSWORD"]')).toBeVisible();
  await page.getByRole("button", { name: "Change settings and try again" }).click();
  await expect(page.getByTestId("chosen-file")).toHaveCount(1);
  await setting(page, "password").fill("e2e secret");
  const unlocked = inspect(await processAndDownload(page));
  expect(unlocked.locked).toBe(false);
  expect(unlocked.texts[0]).toContain(marker(1));
});

test("redact-pdf removes the text from the whole file", async ({ page }) => {
  const secret = inspect(REPORT).texts[1].match(/Account (\S+) is/)![1];
  await signUpFor(page, "redact-pdf");
  await choose(page, REPORT);
  await setting(page, "terms").fill(secret);
  await expect(page.getByRole("button", { name: /^Start / })).toBeDisabled();
  await setting(page, "confirmed").check();
  const result = inspect(await processAndDownload(page), "", [secret, marker(1)]);
  expect(result.found).toEqual([marker(1)]);
  expect(result.texts.join()).not.toContain(secret);
  await expect(page.getByLabel("Notes about the result")).toContainText(/image/i);
});

test("redact-pdf fails when the text is not in the document", async ({ page }) => {
  await signUpFor(page, "redact-pdf");
  await choose(page, REPORT);
  await setting(page, "terms").fill("not in this file");
  await setting(page, "confirmed").check();
  await page.getByRole("button", { name: /^Start / }).click();
  await expect(page.locator('[data-error-code="NO_MATCHES_FOUND"]')).toBeVisible();
});

test("sign-pdf adds a digital signature that the website can check", async ({ page }) => {
  await signUpFor(page, "sign-pdf");
  await choose(page, REPORT);
  await setting(page, "mode").selectOption("digital");
  await setting(page, "signerName").fill("E2E Signer");
  const signed = await processAndDownload(page);
  expect(Object.values(inspect(signed).fields).map(([type]) => type)).toContain("/Sig");
  await page.getByRole("button", { name: "Process another file" }).click();

  // The check of the website finds the signature and does not call the identity verified
  await choose(page, signed);
  await page.getByRole("button", { name: "Check signatures" }).click();
  await expect(page.getByText("The signed content was not changed. The identity is not verified.")).toBeVisible();
});

test("compare-pdf reports the differences", async ({ page }) => {
  await signUpFor(page, "compare-pdf");
  await choose(page, REPORT, fixture("embedded_font.pdf"));
  const result = inspect(await processAndDownload(page));
  expect(result.problems).toEqual([]);
  expect(result.texts.length).toBeGreaterThan(0);
  await expect(page.getByTestId("job-result")).toContainText("Similarity");
});

test("pdf-to-jpg returns one image per page", async ({ page }) => {
  await signUpFor(page, "pdf-to-jpg");
  await choose(page, REPORT);
  const { entries } = inspect(await processAndDownload(page));
  expect(entries).toHaveLength(3);
  entries.forEach((name) => expect(name).toMatch(/\.jpe?g$/));
});

for (const [toolId, title] of [
  ["jpg-to-pdf", "jpg-to-pdf makes a page of an image"],
  ["scan-to-pdf", "scan-to-pdf makes a page of a photo"],
] as const) {
  test(title, async ({ page }) => {
    await signUpFor(page, toolId);
    const image = test.info().outputPath("photo.png");
    await page.locator("body").screenshot({ path: image });
    await choose(page, image);
    const result = inspect(await processAndDownload(page));
    expect(result.problems).toEqual([]);
    expect(result.dark).toHaveLength(1);
    expect(result.dark[0]).toBeGreaterThan(0.001);
  });
}

test("ocr-pdf makes the words of a scan searchable", async ({ page }) => {
  await signUpFor(page, "ocr-pdf");
  await choose(page, fixture("scan.pdf"));
  expect(inspect(fixture("scan.pdf")).texts.join("").trim()).toBe("");
  const { texts } = inspect(await processAndDownload(page));
  expect(texts[0]).toContain("INVOICE");
  expect(texts[1]).toContain("Delivery");
});

test("pdf-to-pdfa returns a file that names its level", async ({ page }) => {
  await signUpFor(page, "pdf-to-pdfa");
  await choose(page, REPORT);
  expect(inspect(await processAndDownload(page)).pdfa).toBe("2B");
});

test("edit-pdf adds text and a drawing", async ({ page }) => {
  await signUpFor(page, "edit-pdf");
  await choose(page, REPORT);
  await page.locator("#page-select").fill("2");
  await page.locator("#edit-text").fill("Added in the browser");
  await page.getByRole("button", { name: "Add text to page 2" }).click();
  await page.getByRole("button", { name: "Highlight and draw" }).click();
  await page.getByRole("button", { name: "Draw by hand" }).click();
  const box = (await page.locator("#edit-drawing").boundingBox())!;
  await page.mouse.move(box.x + 20, box.y + 20);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width - 20, box.y + box.height - 20, { steps: 8 });
  await page.mouse.up();
  await page.getByRole("button", { name: "Add to page 2" }).click();
  const before = inspect(REPORT);
  const result = inspect(await processAndDownload(page));
  expect(result.texts[1]).toContain("Added in the browser");
  expect(result.dark[1]).toBeGreaterThan(before.dark[1]);
  expect(result.dark[0]).toBe(before.dark[0]);
});

test("pdf-forms fills text, checkbox and dropdown fields", async ({ page }) => {
  await signUpFor(page, "pdf-forms");
  await choose(page, fixture("form.pdf"));
  await page.getByRole("button", { name: "Upload and read the form" }).click();
  await page.getByLabel(/^full_name/).fill("Test Person");
  await page.getByLabel(/^agree/).check();
  await page.getByLabel(/^country/).selectOption("Norway");
  const { fields } = inspect(await processAndDownload(page));
  expect(fields.full_name[1]).toBe("Test Person");
  expect(fields.agree[1]).not.toMatch(/^(\/Off)?$/);
  expect(fields.country[1]).toBe("Norway");
});

test("word-to-pdf converts a document with Tamil text", async ({ page }) => {
  await signUpFor(page, "word-to-pdf");
  await choose(page, office("docx"));
  const result = inspect(await processAndDownload(page));
  expect(result.problems).toEqual([]);
  expect(result.texts).toHaveLength(2);
  expect(result.texts[0]).toContain("Quarterly report");
  expect(result.texts[0]).toMatch(/[\u0b80-\u0bff]{3}/);
  expect(result.texts[1]).toContain("Second page");
});

test("powerpoint-to-pdf makes one page per slide", async ({ page }) => {
  await signUpFor(page, "powerpoint-to-pdf");
  await choose(page, office("pptx"));
  const result = inspect(await processAndDownload(page));
  expect(result.texts).toHaveLength(2);
  expect(result.texts[0]).toContain("First slide");
  expect(result.texts[1]).toContain("Second slide");
});

test("excel-to-pdf converts only the chosen sheet", async ({ page }) => {
  await signUpFor(page, "excel-to-pdf");
  await choose(page, office("xlsx"));
  await setting(page, "sheets").fill("Costs");
  const result = inspect(await processAndDownload(page));
  expect(result.texts).toHaveLength(1);
  expect(result.texts[0]).toContain("Rent");
  expect(result.texts[0]).toContain("1500"); // The sum, calculated by the server
  expect(result.texts[0]).not.toContain("Hidden plan");
});

test("html-to-pdf prints a page and reports blocked files", async ({ page }) => {
  const file = test.info().outputPath("page.html");
  fs.writeFileSync(
    file,
    `<h1>Printed page</h1><img src="http://127.0.0.1:8000/api/v1/health/live">
     <script>document.body.textContent = "changed"</script>`
  );
  await signUpFor(page, "html-to-pdf");
  await choose(page, file);
  await setting(page, "landscape").check();
  const result = inspect(await processAndDownload(page));
  expect(result.texts[0]).toContain("Printed page");
  expect(result.boxes[0][2]).toBeGreaterThan(result.boxes[0][3]);
  await expect(page.getByTestId("job-result")).toContainText("were not loaded");
});

test("pdf-to-word returns an editable document", async ({ page }) => {
  await signUpFor(page, "pdf-to-word");
  await choose(page, REPORT);
  const file = await processAndDownload(page);
  expect(file).toMatch(/\.docx$/);
  const { entries, office: text } = inspect(file);
  expect(entries).toContain("word/document.xml");
  [1, 2, 3].forEach((number) => expect(text).toContain(marker(number)));
  await expect(page.getByTestId("job-result")).toContainText("layout is approximate");
});

test("pdf-to-powerpoint returns one slide per page", async ({ page }) => {
  await signUpFor(page, "pdf-to-powerpoint");
  await choose(page, REPORT);
  const { entries } = inspect(await processAndDownload(page));
  expect(entries.filter((name) => /^ppt\/slides\/slide\d+\.xml$/.test(name))).toHaveLength(3);
  await expect(page.getByTestId("job-result")).toContainText("slides are images");
});

test("pdf-to-excel returns table cells", async ({ page }) => {
  await signUpFor(page, "pdf-to-excel");
  await choose(page, office("table.pdf"));
  const { office: text } = inspect(await processAndDownload(page));
  expect(text).toBe("Item|Qty|Price\nApple|3|1.5\nPear|12|2.25");
});

test("pdf-to-excel fails when there is no table", async ({ page }) => {
  await signUpFor(page, "pdf-to-excel");
  await choose(page, fixture("tamil.pdf"));
  await page.getByRole("button", { name: /^Start / }).click();
  await expect(page.locator('[data-error-code="NO_TABLES_FOUND"]')).toBeVisible();
});

test("pdf-to-markdown returns headings and tables", async ({ page }) => {
  await signUpFor(page, "pdf-to-markdown");
  await choose(page, office("table.pdf"));
  const file = await processAndDownload(page);
  expect(file).toMatch(/\.md$/);
  const text = fs.readFileSync(file, "utf8");
  expect(text).toContain("# Price list");
  expect(text).toContain("| Apple | 3 | 1.5 |");
});

for (const tool of ["ai-summarizer", "translate-pdf"]) {
  test(`${tool} is not offered without an AI provider`, async ({ page }) => {
    await signUpFor(page, tool);
    await expect(page.getByRole("button", { name: /^Start / })).toHaveCount(0);
  });
}
