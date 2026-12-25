import { test, expect } from "@playwright/test";
import path from "node:path";

test("real queued MP4 can be reviewed by timestamp and face", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Video", exact: true }).click();
  await page
    .locator('input[type="file"]')
    .setInputFiles(path.resolve("../../data/demo/portrait_control.mp4"));
  await page
    .getByRole("button", { name: "Analyze video", exact: true })
    .click();
  await page.waitForURL("**/analysis/**");
  await expect(
    page.getByText("Analysis complete", { exact: true }),
  ).toBeVisible({ timeout: 45000 });
  await expect(
    page.getByRole("heading", { name: "Sampled frame timeline" }),
  ).toBeVisible();
  const entries = page.locator(".timeline-entry");
  await expect(entries).toHaveCount(3);
  await entries.nth(2).click();
  await expect(
    page.getByRole("heading", { name: "Frame 3 · 00:02.00" }),
  ).toBeVisible();
  await expect(
    page.getByAltText("Frame 3 face 1 classifier crop"),
  ).toBeVisible();
  await expect
    .poll(() =>
      page
        .locator(".video-panel video")
        .evaluate((el) => (el as HTMLVideoElement).currentTime),
    )
    .toBeCloseTo(2, 1);
  await page.screenshot({
    path: path.resolve("../../data/demo/frontend-video.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.reload();
  await expect(page.locator(".timeline-entry")).toHaveCount(3);
});

test("included video loads without personal files", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Video", exact: true }).click();
  await page
    .getByRole("button", { name: "No file? Use included control video" })
    .click();
  await expect(
    page.getByText("portrait_control.mp4", { exact: true }),
  ).toBeVisible();
});
