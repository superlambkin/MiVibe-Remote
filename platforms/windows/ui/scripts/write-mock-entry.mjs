import { mkdir, writeFile, cp, rm } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

// The standalone mock is one HTML file with the application, the styles and
// the sample data inside it.  The client switches to the sample data set
// automatically when the page is opened from the file system, so a double
// click is all it takes.
const here = dirname(fileURLToPath(import.meta.url));
const dist = join(here, "..", "dist-single");

const notice = `<!--
  MyMiVibeRemote mock build.  Open this file directly: the application
  detects the file:// protocol and switches to the sample data set.
-->`;

const mockDir = join(here, "..", "..", "mock-ui");
await rm(mockDir, { recursive: true, force: true });
await mkdir(mockDir, { recursive: true });
await cp(dist, mockDir, { recursive: true });

const indexPath = join(mockDir, "index.html");
const original = await readFile(indexPath, "utf-8");
await writeFile(indexPath, notice + "\n" + original, "utf-8");

import { readFile } from "node:fs/promises";

console.log("standalone mock written to mock-ui/index.html");
