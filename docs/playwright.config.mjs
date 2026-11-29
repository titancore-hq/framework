import { mkdir, symlink } from "node:fs/promises";
import { fileURLToPath } from "node:url";

import { defineConfig } from "@playwright/test";

const testPort = process.env.TITANSPAN_DOCS_TEST_PORT ?? "4321";
const baseURL = `http://127.0.0.1:${testPort}/framework/`;

const preview = fileURLToPath(new URL("../.cache/docs-preview/", import.meta.url));
const site = fileURLToPath(new URL("../.cache/zensical-site/", import.meta.url));
await mkdir(preview, { recursive: true });
try {
  await symlink(site, `${preview}/framework`, "junction");
} catch (error) {
  if (error.code !== "EEXIST") throw error;
}

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 120_000,
  expect: { timeout: 10_000 },
  workers: 1,
  reporter: "list",
  outputDir: "./test-results",
  use: {
    baseURL,
    viewport: { width: 1440, height: 1000 },
    colorScheme: "light",
    reducedMotion: "reduce",
    trace: "retain-on-failure",
  },
  webServer: {
    command: `uv run --locked python -m http.server ${testPort} --bind 127.0.0.1 --directory "${preview}"`,
    url: baseURL,
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
