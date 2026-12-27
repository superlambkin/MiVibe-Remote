import { mkdir, writeFile, cp, rm } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

// Writes dist/mock.html, a standalone entry point that opens the built
// application with the mock data set.  It needs no Python process.
const here = dirname(fileURLToPath(import.meta.url));
const dist = join(here, "..", "dist");

const html = `<!doctype html>
<html lang="ja">
  <head>
    <meta charset="UTF-8" />
    <title>MiVibe Remote (mock)</title>
    <script>
      // Keep the mock flag while redirecting into the built application.
      window.location.replace("./index.html?mock=1" + window.location.hash);
    </script>
    <style>
      body {
        margin: 0;
        background: #070910;
        color: #9aa8bb;
        font-family: "Segoe UI Variable Text", "Yu Gothic UI", sans-serif;
        display: grid;
        place-items: center;
        height: 100vh;
      }
    </style>
  </head>
  <body>Opening the mock…</body>
</html>
`;

await writeFile(join(dist, "mock.html"), html, "utf-8");

// A copy of the build that can be shared on its own.
const mockDir = join(here, "..", "..", "mock-ui");
await rm(mockDir, { recursive: true, force: true });
await mkdir(mockDir, { recursive: true });
await cp(dist, mockDir, { recursive: true });
await writeFile(join(mockDir, "mock.html"), html, "utf-8");

console.log("mock entry written: dist/mock.html and ../../mock-ui/mock.html");
