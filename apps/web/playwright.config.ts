import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";
export default defineConfig({
  testDir: "./tests",
  use: {
    channel:
      process.env.PLAYWRIGHT_CHANNEL ||
      (process.platform === "win32" &&
      existsSync("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
        ? "msedge"
        : undefined),
    baseURL: "http://127.0.0.1:3000",
    viewport: { width: 1365, height: 900 },
  },
  timeout: 60000,
  workers: 1,
});
