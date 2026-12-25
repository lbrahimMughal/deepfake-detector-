import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";

test("configured limits reject oversized files and clear a previous selection", async ({
  page,
}) => {
  await page.route("**/api/v1/capabilities", async (route) => {
    const response = await route.fetch();
    const capabilities = await response.json();
    // Only configuration is varied. No inference response is intercepted or fabricated.
    capabilities.image.max_upload_bytes = 1024;
    capabilities.video.max_duration_seconds = 7;
    await route.fulfill({ response, json: capabilities });
  });
  await page.goto("/");
  const input = page.locator('input[type="file"]');
  await expect(input).toBeEnabled();
  await expect(
    page.getByText("JPG, JPEG, PNG · up to 0.001 MB", { exact: true }),
  ).toBeVisible();
  await input.setInputFiles({
    name: "small.png",
    mimeType: "image/png",
    buffer: Buffer.from("small file selection"),
  });
  await expect(
    page.getByRole("button", { name: "Analyze image", exact: true }),
  ).toBeEnabled();
  await input.setInputFiles(path.resolve("../../data/demo/astronaut.png"));
  await expect(page.locator('.upload-panel [role="alert"]')).toContainText(
    "configured 0.001 MB",
  );
  await expect(
    page.getByRole("button", { name: "Analyze image", exact: true }),
  ).toBeDisabled();
  await expect(page.getByText("small.png", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Video", exact: true }).click();
  await expect(page.getByText(/MP4 · up to .* MB and 7 s/)).toBeVisible();
});

test("settings connection can recover after a network failure", async ({
  page,
}) => {
  let online = false;
  await page.route("**/api/v1/capabilities", async (route) => {
    if (!online) await route.abort("connectionfailed");
    else await route.continue();
  });
  await page.goto("/");
  const retry = page.getByRole("button", {
    name: "Retry connection",
    exact: true,
  });
  await expect(retry).toBeVisible();
  await page.getByRole("button", { name: "Video", exact: true }).click();
  await expect(retry).toBeVisible();
  await expect(page.locator('input[type="file"]')).toBeDisabled();
  online = true;
  await retry.click();
  await expect(page.locator('input[type="file"]')).toBeEnabled();
  await expect(page.locator('.upload-panel [role="alert"]')).toHaveCount(0);
});

test("saved analysis recovers after a retrieval connection outage", async ({
  page,
  request,
}) => {
  const uploaded = await request.post(
    "http://127.0.0.1:8000/api/v1/analyze/image",
    {
      multipart: {
        file: {
          name: "astronaut.png",
          mimeType: "image/png",
          buffer: readFileSync(path.resolve("../../data/demo/astronaut.png")),
        },
      },
    },
  );
  expect(uploaded.ok()).toBeTruthy();
  const record = await uploaded.json();
  let online = false;
  await page.route(`**/api/v1/analysis/${record.id}`, async (route) => {
    if (!online) await route.abort("connectionfailed");
    else await route.continue();
  });
  await page.goto(`/analysis/${record.id}`);
  await expect(
    page.getByRole("heading", { name: "Analysis unavailable" }),
  ).toBeVisible();
  online = true;
  await page
    .getByRole("button", { name: "Retry connection", exact: true })
    .click();
  await expect(
    page.getByText("Analysis complete", { exact: true }),
  ).toBeVisible();
});
