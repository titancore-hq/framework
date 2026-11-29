import assert from "node:assert/strict";
import { mkdir, readdir } from "node:fs/promises";
import path from "node:path";

import { expect, test } from "@playwright/test";

const viewportWidths = [320, 375, 768, 1024, 1280, 1440, 1920, 2560];
const sampleRoutes = [
  "./",
  "./getting-started/installation",
  "./architecture/",
  "./foundation/",
  "./config/",
  "./testing/",
  "./development/roadmap",
];
const testPort = process.env.TITANSPAN_DOCS_TEST_PORT ?? "4321";
const screenshotDirectory = path.join(process.cwd(), "screenshots");

test.beforeEach(async ({ page }) => {
  // The theme decorates the repository link with external GitHub metadata.
  await page.route("https://api.github.com/repos/titanspan/framework**", (route) =>
    route.fulfill({ json: {} }),
  );
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  page.on("response", (response) => {
    if (response.status() >= 400 && new URL(response.url()).origin === `http://127.0.0.1:${testPort}`) {
      errors.push(`${response.status()} ${response.url()}`);
    }
  });
  page.setDefaultTimeout(10_000);
  page.__browserErrors = errors;
});

test.afterEach(async ({ page }) => {
  expect(page.__browserErrors).toEqual([]);
});

test("all requested widths render key pages in both themes", async ({ page }) => {
  test.setTimeout(180_000);
  for (const theme of ["light", "dark"]) {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto("./", { waitUntil: "domcontentloaded" });
    await setTheme(page, theme);
    if (theme === "light") {
      await expect(
        page.getByText("Engineer beyond limits.", { exact: true }),
      ).toBeVisible();
    }
    for (const width of viewportWidths) {
      await page.setViewportSize({ width, height: 1000 });
      for (const route of sampleRoutes) {
        const response = await page.goto(route, { waitUntil: "domcontentloaded" });
        expect(response?.status()).toBe(200);
        await expect(page.locator("main h1")).toBeVisible();
        await expect.poll(() => page.evaluate(() => document.body.dataset.mdColorScheme)).toBe(theme === "light" ? "default" : "slate");
        expect(
          await page.evaluate(() => document.documentElement.scrollWidth),
          `${width}px ${theme} ${route} should not overflow horizontally`,
        ).toBeLessThanOrEqual(width + 1);
        await expectAssetsUseBasePath(page);
      }
    }
  }
});

test("mobile navigation, nested sidebar, keyboard use, and search work", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("./getting-started/installation", {
    waitUntil: "domcontentloaded",
  });

  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toHaveClass(/md-skip/);
  await page.keyboard.press("Enter");
  expect(new URL(page.url()).hash).toBe("#__skip");

  await page.locator('label.md-header__button[for="__drawer"]').click();
  await expect(page.locator("#__drawer")).toBeChecked();
  const sidebar = page.locator('nav[aria-label="Navigation"]');
  const architecture = sidebar.locator("label.md-nav__link").filter({
    hasText: /^\s*Architecture\s*$/,
  });
  await architecture.focus();
  await expect(architecture).toBeFocused();
  await page.keyboard.press("Enter");
  const foundationLink = sidebar.getByRole("link", { name: "Application foundation" });
  await foundationLink.focus();
  await expect(foundationLink).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/foundation\/$/);

  await page.setViewportSize({ width: 1440, height: 1000 });
  await expect(sidebar.getByRole("link", { name: "Application foundation" })).toBeVisible();
  await page.getByRole("button", { name: /^Search/ }).click();
  const searchBox = page.locator('input[type="search"], input[placeholder^="Search"]').first();
  await expect(searchBox).toBeVisible();
  await searchBox.fill("application lifecycle");
  await expect(page.locator("dialog[open]")).toContainText(
    "Application foundation",
  );

  await page.goto("./foundation/#lifecycle");
  await expect(page.locator("#lifecycle")).toHaveCount(1);
  await expect(page.getByRole("link", { name: "Edit this page" })).toHaveAttribute(
    "href",
    "https://github.com/titanspan/framework/edit/main/docs/foundation/index.md",
  );
});

test("legacy clean and directory-index URLs resolve under the Pages base", async ({ page }) => {
  for (const route of [
    "./architecture/",
    "./architecture",
    "./architecture.html",
    "./foundation/",
    "./foundation",
    "./foundation.html",
    "./config/",
    "./testing/",
    "./getting-started/installation",
    "./404.html",
  ]) {
    const response = await page.goto(route, { waitUntil: "domcontentloaded" });
    expect(response?.status(), route).toBe(200);
    await expect(page.locator("main h1")).toBeVisible();
  }
  await expectAssetsUseBasePath(page);
});

test("all rendered documentation links and anchors resolve", async ({ page }) => {
  test.setTimeout(180_000);
  const routes = await collectRenderedRoutes(path.resolve("../.cache/zensical-site"));
  const internalTargets = new Map();
  const testPort = process.env.TITANSPAN_DOCS_TEST_PORT ?? "4321";
  const base = new URL(`http://127.0.0.1:${testPort}/framework/`);

  await page.goto("./");
  const navigation = await page
    .locator('nav[aria-label="Navigation"] a.md-nav__link[href]')
    .evaluateAll((links) => links
      .map((link) => new URL(link.href))
      .filter((url) => url.origin === window.location.origin && !url.hash)
      .map((url) => url.pathname));
  expect(navigation.sort()).toEqual(
    routes.filter((route) => route !== "/framework/404/").sort(),
  );

  for (const route of routes) {
    await page.goto(route, { waitUntil: "domcontentloaded" });
    const links = await page.locator("a[href]").evaluateAll((elements) =>
      elements.map((element) => element.href),
    );
    for (const link of links) {
      const target = new URL(link);
      if (
        target.origin !== base.origin ||
        !target.pathname.startsWith(`${base.pathname}`)
      ) {
        continue;
      }
      target.hash = "";
      const key = target.href;
      if (!internalTargets.has(key)) internalTargets.set(key, new Set());
      const fragment = new URL(link).hash.slice(1);
      if (fragment) internalTargets.get(key).add(decodeURIComponent(fragment));
    }
  }

  for (const [target, fragments] of internalTargets) {
    const response = await page.request.get(target);
    expect(response.status(), target).toBe(200);
    if (fragments.size === 0) continue;
    const html = await response.text();
    for (const fragment of fragments) {
      const escaped = fragment.replace(/[.*+?^${}()|[\\]\\]/g, "\\$&");
      expect(
        html,
        `${target} should contain the anchor #${fragment}`,
      ).toMatch(new RegExp(`\\bid=["']${escaped}["']`));
    }
  }
});

test("captures representative pages in light and dark modes", async ({ page }) => {
  await mkdir(screenshotDirectory, { recursive: true });
  const captures = [
    { route: "./", name: "home", width: 1440 },
    { route: "./foundation/", name: "foundation", width: 1440 },
    { route: "./config/", name: "configuration", width: 768 },
    { route: "./testing/", name: "mobile-testing", width: 375 },
  ];

  for (const capture of captures) {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto("./", { waitUntil: "domcontentloaded" });
    for (const theme of ["light", "dark"]) {
      await page.setViewportSize({ width: 1440, height: 1000 });
      await setTheme(page, theme);
      await page.setViewportSize({ width: capture.width, height: 1000 });
      await page.goto(capture.route, { waitUntil: "domcontentloaded" });
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({
        path: path.join(
          screenshotDirectory,
          `${capture.name}-${capture.width}-${theme}.png`,
        ),
        fullPage: true,
      });
    }
  }
});

async function setTheme(page, theme) {
  const scheme = theme === "light" ? "default" : "slate";
  if (await page.locator("body").getAttribute("data-md-color-scheme") !== scheme) {
    await page.locator('label[title="Switch to ' + theme + ' mode"]').click();
  }
  await expect.poll(() => page.evaluate(() => document.body.dataset.mdColorScheme)).toBe(theme === "light" ? "default" : "slate");
}

async function expectAssetsUseBasePath(page) {
  expect(new URL(await page.locator('link[rel="icon"]').evaluate((icon) => icon.href)).pathname)
    .toBe("/framework/assets/titanspan-mark.png");
  const unbased = await page.evaluate(() => {
    const attrs = [
      ["a", "href"],
      ["img", "src"],
      ["script", "src"],
      ["link[rel=stylesheet]", "href"],
    ];
    return attrs.flatMap(([selector, attribute]) =>
      Array.from(document.querySelectorAll(selector))
        .map((element) => element.getAttribute(attribute))
        .filter(
          (value) =>
            value?.startsWith("/") &&
            value !== "/framework" &&
            !value.startsWith("/framework/"),
        ),
    );
  });
  assert.deepEqual(unbased, []);
}

async function collectRenderedRoutes(directory, relative = "") {
  const entries = await readdir(path.join(directory, relative), {
    withFileTypes: true,
  });
  const routes = [];
  for (const entry of entries) {
    const child = path.join(relative, entry.name);
    if (entry.isDirectory() && !entry.name.startsWith("_")) {
      routes.push(...(await collectRenderedRoutes(directory, child)));
    } else if (entry.isFile() && entry.name === "index.html") {
      const suffix = relative ? `${relative.split(path.sep).join("/")}/` : "";
      routes.push(`/framework/${suffix}`);
    }
  }
  return routes;
}
