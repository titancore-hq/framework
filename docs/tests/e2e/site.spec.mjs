import assert from "node:assert/strict";
import { mkdir, readdir } from "node:fs/promises";
import path from "node:path";

import { expect, test } from "@playwright/test";

const viewportWidths = [320, 375, 768, 1024, 1280, 1440, 1920, 2560];
const testPort = process.env.TITANCORE_DOCS_TEST_PORT ?? "4322";
const sampleRoutes = [
  "./",
  "./getting-started/installation",
  "./architecture/",
  "./foundation/",
  "./config/",
  "./testing/",
  "./development/roadmap",
];
const screenshotDirectory = path.join(process.cwd(), "screenshots");

test.beforeEach(async ({ page }) => {
  const errors = [];
  const localOrigin = `http://127.0.0.1:${testPort}`;
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    const source = message.location().url;
    if (
      message.type() === "error" &&
      source &&
      new URL(source).origin === localOrigin
    ) {
      errors.push(message.text());
    }
  });
  page.on("response", (response) => {
    if (
      response.status() >= 400 &&
      new URL(response.url()).origin === `http://127.0.0.1:${testPort}`
    ) {
      errors.push(`${response.status()} ${response.url()}`);
    }
  });
  page.setDefaultTimeout(10_000);
  page.__browserErrors = errors;
});

test.afterEach(async ({ page }) => {
  expect(page.__browserErrors).toEqual([]);
});

for (const theme of ["light", "dark"]) {
  test(`all requested widths render key pages in ${theme} theme`, async ({
    page,
  }) => {
    test.setTimeout(180_000);
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto("./", { waitUntil: "domcontentloaded" });
    await setTheme(page, theme);
    if (theme === "light") {
      await expect(
        page.getByRole("heading", {
          name: /^Engineer beyond\s+limits\.$/,
        }),
      ).toBeVisible();
      const primaryNavigation = page.getByRole("navigation", {
        name: "Primary navigation",
      });
      for (const [name, href] of [
        ["Home", "/framework/"],
        ["Getting started", "/framework/getting-started/installation/"],
        ["Framework foundation", "/framework/foundation/"],
        ["Contributors", "/framework/development/agent-workflow/"],
      ]) {
        await expect(
          primaryNavigation.getByRole("link", { name, exact: true }),
        ).toHaveAttribute("href", new URL(href, page.url()).href);
      }
    }
    for (const width of viewportWidths) {
      await page.setViewportSize({ width, height: 1000 });
      for (const route of sampleRoutes) {
        const response = await page.goto(route, {
          waitUntil: "domcontentloaded",
        });
        expect(response?.status()).toBe(200);
        await expect(page.locator("main h1")).toBeVisible();
        const colorScheme = theme === "light" ? "default" : "slate";
        await expect
          .poll(() => page.evaluate(() => document.body.dataset.mdColorScheme))
          .toBe(colorScheme);
        expect(
          await page.evaluate(() => document.documentElement.scrollWidth),
          `${width}px ${theme} ${route} should not overflow horizontally`,
        ).toBeLessThanOrEqual(width + 1);
        await expectAssetsUseBasePath(page);
      }
    }
  });
}

test("landing animation stays mounted after returning from documentation", async ({
  page,
}) => {
  await page.goto("./", { waitUntil: "domcontentloaded" });
  await expect(page.locator("#hero canvas")).toHaveCount(1);

  await page
    .getByRole("navigation", { name: "Primary navigation" })
    .getByRole("link", { name: "Getting started", exact: true })
    .click();
  await expect(page).toHaveURL(/\/framework\/getting-started\/installation\/$/);

  await page.goBack({ waitUntil: "domcontentloaded" });
  await expect(page.locator(".ts-home")).toBeAttached();
  await expect(page.locator("#hero")).toHaveCount(1);
  await expect(page.locator("#hero canvas")).toHaveCount(1);
});

test("landing animation initializes when reached from documentation", async ({
  page,
}) => {
  await page.goto("./getting-started/installation", {
    waitUntil: "domcontentloaded",
  });
  await page.locator(".md-header__button.md-logo").click();
  await expect(page.locator(".ts-home")).toBeAttached();
  await expect(page.locator("#hero canvas")).toHaveCount(1);
});

test("mobile navigation, nested sidebar, keyboard use, and search work", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("./getting-started/installation", {
    waitUntil: "domcontentloaded",
  });

  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toHaveAttribute("class", /md-skip/);
  await page.keyboard.press("Enter");
  expect(new URL(page.url()).hash).toBe("#__skip");

  await page.goto("./getting-started/installation", {
    waitUntil: "domcontentloaded",
  });
  const menuButton = page.locator('label.md-header__button[for="__drawer"]');
  await menuButton.click();
  const sidebar = page.locator(".md-sidebar--primary");
  await expect(
    sidebar.getByRole("link", { name: "Installation" }),
  ).toBeVisible();
  await expect(page.locator("#__drawer")).toBeChecked();

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("./foundation/", { waitUntil: "domcontentloaded" });
  const desktopSidebar = page.locator(".md-sidebar--primary");
  const foundationLink = desktopSidebar.getByRole("link", {
    name: "Application foundation",
    exact: true,
  });
  await expect(foundationLink).toBeVisible();
  await expect(
    desktopSidebar.getByRole("link", {
      name: "Configuration",
      exact: true,
    }),
  ).toBeVisible();
  expect(
    await foundationLink.evaluate(
      (element) => element.scrollWidth <= element.clientWidth,
    ),
  ).toBe(true);

  const searchButton = page.getByRole("button", { name: "Search" });
  await expect(searchButton).toBeEnabled();
  await searchButton.click();
  const searchBox = page.locator('input[placeholder="Search"]');
  await expect(searchBox).toBeVisible();
  await searchBox.fill("application lifecycle");
  await expect(
    page.getByRole("link", { name: "Application foundation" }).first(),
  ).toBeVisible();

  await page.goto("./foundation/#lifecycle", { waitUntil: "domcontentloaded" });
  await expect(page.locator("#lifecycle")).toHaveCount(1);
  expect(new URL(page.url()).pathname).toBe("/framework/foundation/");
  await expect(
    page.getByRole("link", { name: "Edit this page" }),
  ).toHaveAttribute(
    "href",
    "https://github.com/titancore-hq/framework/edit/main/docs/content/foundation/index.md",
  );
});

test("legacy clean and directory-index URLs resolve under the Pages base", async ({
  page,
}) => {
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

test("all rendered documentation links and anchors resolve", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const routes = await collectRenderedRoutes(path.join(process.cwd(), "site"));
  const internalTargets = new Map();
  const base = new URL(`http://127.0.0.1:${testPort}/framework/`);

  for (const route of routes) {
    await page.goto(route, { waitUntil: "domcontentloaded" });
    const links = await page
      .locator("a[href]")
      .evaluateAll((elements) => elements.map((element) => element.href));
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
      expect(html, `${target} should contain the anchor #${fragment}`).toMatch(
        new RegExp(`\\bid=["']${escaped}["']`),
      );
    }
  }
});

test("captures representative pages in light and dark modes", async ({
  page,
}) => {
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
  const colorScheme = theme === "light" ? "default" : "slate";
  const currentScheme = await page.evaluate(
    () => document.body.dataset.mdColorScheme,
  );
  if (currentScheme !== colorScheme) {
    const toggleName =
      colorScheme === "slate" ? "Switch to dark mode" : "Switch to light mode";
    const toggle = page.getByTitle(toggleName);
    if (await toggle.isVisible()) {
      await toggle.click();
    } else {
      const currentUrl = page.url();
      await page.goto("./foundation/", { waitUntil: "domcontentloaded" });
      await page.getByTitle(toggleName).click();
      await page.goto(currentUrl, { waitUntil: "domcontentloaded" });
    }
  }
  await expect
    .poll(() => page.evaluate(() => document.body.dataset.mdColorScheme))
    .toBe(colorScheme);
}

async function expectAssetsUseBasePath(page) {
  const iconHref = await page.locator('link[rel*="icon"]').getAttribute("href");
  expect(iconHref).not.toBeNull();
  expect(new URL(iconHref, page.url()).pathname).toBe(
    "/framework/assets/titancore-mark.png",
  );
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
