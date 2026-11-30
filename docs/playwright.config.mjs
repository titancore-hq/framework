import { defineConfig } from "@playwright/test";

const testPort = process.env.TITANSPAN_DOCS_TEST_PORT ?? "4322";
const baseURL = `http://127.0.0.1:${testPort}/framework/`;

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 120_000,
  expect: { timeout: 10_000 },
  fullyParallel: true,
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
    command:
      `uv run --project .. --locked --no-sync zensical serve ` +
      `--config-file zensical.toml --dev-addr 127.0.0.1:${testPort}`,
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 30_000,
  },
});
