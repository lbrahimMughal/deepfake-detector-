import { test, expect } from "@playwright/test";
import path from "node:path";

test("real portrait upload, saved results and history", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "New analysis" }),
  ).toBeVisible();
  await page
    .locator('input[type="file"]')
    .setInputFiles(path.resolve("../../data/demo/astronaut.png"));
  await page
    .getByRole("button", { name: "Analyze image", exact: true })
    .click();
  await page.waitForURL("**/analysis/**");
  await expect(
    page.getByText("Analysis complete", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Manipulation score · uncalibrated", { exact: true }),
  ).toBeVisible();
  await expect(page.getByAltText("Classifier crop for face 1")).toBeVisible();
  const downloading = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download PDF report" }).click();
  const download = await downloading;
  expect(download.suggestedFilename()).toMatch(/^analysis-.*\.pdf$/);
  expect(await download.failure()).toBeNull();
  await page.screenshot({
    path: path.resolve("../../data/demo/frontend-analysis.png"),
    fullPage: true,
  });
  await page.getByText("Technical details and reproducibility").click();
  await expect(
    page.getByText(
      "88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5",
      { exact: true },
    ),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByText("Analysis complete", { exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "History", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Analysis history" }),
  ).toBeVisible();
  await expect(
    page.getByText("astronaut.png", { exact: true }).first(),
  ).toBeVisible();
});

test("included demo is available and mobile layout does not overflow", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page
    .getByRole("button", { name: "No file? Use included portrait" })
    .click();
  await expect(page.getByText("astronaut.png", { exact: true })).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});

test("no-face upload stays inconclusive", async ({ page }) => {
  await page.goto("/");
  await page
    .locator('input[type="file"]')
    .setInputFiles(path.resolve("../../data/demo/no_face.png"));
  await page
    .getByRole("button", { name: "Analyze image", exact: true })
    .click();
  await page.waitForURL("**/analysis/**");
  await expect(
    page.getByText("No analyzable face", { exact: true }).first(),
  ).toBeVisible();
  await expect(
    page.getByText("Manipulation score · uncalibrated", { exact: true }),
  ).toHaveCount(0);
});

test("poor-quality face stays inconclusive without a prediction", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .locator('input[type="file"]')
    .setInputFiles(path.resolve("../../data/demo/small_face.png"));
  await page
    .getByRole("button", { name: "Analyze image", exact: true })
    .click();
  await page.waitForURL("**/analysis/**");
  await expect(
    page.getByText("Insufficient visual quality", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Not analyzed", { exact: true }).first(),
  ).toBeVisible();
  await expect(page.locator(".face-result .score")).toHaveCount(0);
});

test("corrupted image produces useful upload error", async ({ page }) => {
  await page.goto("/");
  await page
    .locator('input[type="file"]')
    .setInputFiles(path.resolve("../../data/demo/corrupt.png"));
  await page
    .getByRole("button", { name: "Analyze image", exact: true })
    .click();
  await expect(page.locator('.upload-panel [role="alert"]')).toContainText(
    "Cannot decode image",
  );
  await expect(
    page.getByRole("button", { name: "Analyze image", exact: true }),
  ).toBeEnabled();
});

test("multiple detected faces retain independent selectable results", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .locator('input[type="file"]')
    .setInputFiles(path.resolve("../../data/demo/multiple_faces.png"));
  await page
    .getByRole("button", { name: "Analyze image", exact: true })
    .click();
  await page.waitForURL("**/analysis/**");
  await expect(page.locator(".face-result")).toHaveCount(2);
  await page.locator(".face-result").nth(1).click();
  await expect(
    page.getByRole("heading", { name: "Face 2 details" }),
  ).toBeVisible();
  await expect(page.getByLabel("Face 2 detection bounding box")).toBeVisible();
});
