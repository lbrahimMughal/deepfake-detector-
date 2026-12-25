import { test, expect } from "@playwright/test";
import { existsSync } from "node:fs";
import path from "node:path";

for (const kind of ["image", "video"] as const) {
  test(`known AI-edited ${kind} uses actual inference and exports PDF`, async ({
    page,
  }) => {
    const fixture = path.resolve(
      `../../data/demo/${kind === "image" ? "ai_edited_portrait.png" : "ai_edited_static.mp4"}`,
    );
    test.skip(
      !existsSync(fixture),
      "Optional generated edited fixture is absent; see docs/demo.md.",
    );
    await page.goto("/");
    if (kind === "video")
      await page.getByRole("button", { name: "Video", exact: true }).click();
    await page
      .getByRole("button", { name: "Use AI-edited demo", exact: true })
      .click();
    await expect(
      page.getByText(path.basename(fixture), { exact: true }),
    ).toBeVisible();
    await page
      .getByRole("button", { name: `Analyze ${kind}`, exact: true })
      .click();
    await page.waitForURL("**/analysis/**");
    await expect(
      page.getByText("Analysis complete", { exact: true }),
    ).toBeVisible({ timeout: 45000 });
    await expect(page.locator(".face-result .score").first()).toHaveText(
      /^0\.\d{4}|1\.0000$/,
    );
    if (kind === "video")
      await expect(page.locator(".timeline-entry")).toHaveCount(3);
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download PDF report" }).click();
    expect(await (await downloading).failure()).toBeNull();
  });
}
