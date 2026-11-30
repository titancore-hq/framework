import { createServer } from "node:http";
import { extname, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { readFile, stat } from "node:fs/promises";

const siteRoot = resolve(
  fileURLToPath(new URL("../site", import.meta.url)),
);
const testPort = Number(process.env.TITANSPAN_DOCS_TEST_PORT ?? "4322");
const basePath = "/framework";
const contentTypes = new Map([
  [".css", "text/css; charset=utf-8"],
  [".html", "text/html; charset=utf-8"],
  [".js", "text/javascript; charset=utf-8"],
  [".json", "application/json; charset=utf-8"],
  [".mjs", "text/javascript; charset=utf-8"],
  [".png", "image/png"],
  [".svg", "image/svg+xml"],
  [".txt", "text/plain; charset=utf-8"],
  [".woff", "font/woff"],
  [".woff2", "font/woff2"],
  [".xml", "application/xml; charset=utf-8"],
]);

createServer(async (request, response) => {
  if (request.method !== "GET" && request.method !== "HEAD") {
    response.writeHead(405, { Allow: "GET, HEAD" }).end();
    return;
  }

  let requestUrl;
  try {
    requestUrl = new URL(request.url ?? "/", "http://127.0.0.1");
    requestUrl.pathname = decodeURIComponent(requestUrl.pathname);
  } catch {
    response.writeHead(400).end();
    return;
  }

  const pathname = requestUrl.pathname;
  if (
    pathname !== basePath &&
    !pathname.startsWith(`${basePath}/`)
  ) {
    response.writeHead(404).end();
    return;
  }

  const relativePath = pathname.slice(basePath.length) || "/";
  let filePath = resolve(siteRoot, `.${relativePath}`);
  if (!isWithinSite(filePath)) {
    response.writeHead(403).end();
    return;
  }

  try {
    const info = await stat(filePath);
    if (info.isDirectory()) {
      if (pathname !== basePath && !pathname.endsWith("/")) {
        response
          .writeHead(308, {
            Location: `${pathname}/${requestUrl.search}`,
          })
          .end();
        return;
      }
      filePath = resolve(filePath, "index.html");
    }
  } catch {
    if (extname(filePath)) {
      response.writeHead(404).end();
      return;
    }
    filePath = resolve(filePath, "index.html");
  }

  if (!isWithinSite(filePath)) {
    response.writeHead(403).end();
    return;
  }

  try {
    const contents = await readFile(filePath);
    response.writeHead(200, {
      "Cache-Control": "no-store",
      "Content-Length": contents.length,
      "Content-Type":
        contentTypes.get(extname(filePath)) ?? "application/octet-stream",
    });
    response.end(request.method === "HEAD" ? undefined : contents);
  } catch {
    response.writeHead(404).end();
  }
}).listen(testPort, "127.0.0.1");

function isWithinSite(filePath) {
  return filePath === siteRoot || filePath.startsWith(`${siteRoot}${sep}`);
}
