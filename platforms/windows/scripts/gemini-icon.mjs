/**
 * The picture of the application, made with the browser of Gemini (POC_027A).
 *
 * The picture is made by Gemini Web, so the icon of the program is a
 * picture of a person and not a drawing of code.  The browser runs
 * without a window, and it uses the profile of the account that pays for
 * the images.
 *
 * Usage:
 *   node scripts/gemini-icon.mjs --prompt "<text>" --out "<file.png>"
 *                                 [--headless] [--timeout <ms>]
 *                                 [--user-data-dir "<dir>"]
 *
 * The result is one line of JSON on the standard output.
 */

import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const require = createRequire(import.meta.url);

const DEFAULT_TIMEOUT_MS = 240000;
const PROFILE_DIR =
  process.env.CLAUDIAN_EDGE_USER_DATA_DIR ??
  path.join(
    process.env.LOCALAPPDATA ?? process.env.HOME ?? '',
    'Microsoft',
    'Edge-CBProfile',
  );

/** The arguments of the run. */
function parseArgs(argv) {
  const out = {
    prompt: '',
    outPath: '',
    timeoutMs: DEFAULT_TIMEOUT_MS,
    headless: false,
    userDataDir: PROFILE_DIR,
    logDir: '',
  };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === '--prompt') out.prompt = argv[i + 1] ?? '';
    else if (a === '--out') out.outPath = argv[i + 1] ?? '';
    else if (a === '--timeout') out.timeoutMs = Number(argv[i + 1]) || DEFAULT_TIMEOUT_MS;
    else if (a === '--user-data-dir') out.userDataDir = argv[i + 1] ?? out.userDataDir;
    else if (a === '--log-dir') out.logDir = argv[i + 1] ?? '';
    else if (a === '--headless') out.headless = true;
  }
  return out;
}

/** The result of the run, as one line of JSON. */
function emit(value) {
  process.stdout.write(`${JSON.stringify(value)}\n`);
  // The run failed, so the caller that looks at the number of the
  // program knows that there is no picture.
  if (value && value.ok === false) {
    process.exitCode = 1;
  }
}

/** The failure of the run, with the picture that shows it. */
async function fail(code, message, page, logDir) {
  let screenshot = '';
  if (page) {
    try {
      mkdirSync(logDir, { recursive: true });
      screenshot = path.join(logDir, `gemini-icon-error-${Date.now()}.png`);
      await page.screenshot({ path: screenshot, timeout: 5000 });
    } catch {
      screenshot = '';
    }
  }
  const error = { code, message };
  if (screenshot) error.screenshot = screenshot;
  return { ok: false, error };
}

/** Where the program of Edge is. */
function findEdge() {
  const roots = [
    process.env['PROGRAMFILES(X86)'],
    process.env.PROGRAMFILES,
    process.env.LOCALAPPDATA,
  ].filter(Boolean);
  for (const root of roots) {
    const candidate = path.join(root, 'Microsoft', 'Edge', 'Application', 'msedge.exe');
    if (existsSync(candidate)) return candidate;
  }
  return null;
}

/** The places where playwright can be. */
function playwrightPaths() {
  const paths = [process.env.CLAUDIAN_PLAYWRIGHT_PATH, 'playwright'].filter(Boolean);
  const appData = process.env.APPDATA;
  if (appData) {
    paths.push(path.join(appData, 'npm', 'node_modules', 'playwright'));
  }
  const local = process.env.LOCALAPPDATA;
  if (local) {
    paths.push(path.join(local, 'npm', 'node_modules', 'playwright'));
  }
  return paths;
}

/** The ratio button, which is only there in the picture mode. */
async function hasRatioButton(page) {
  return (
    (await page
      .locator('button[aria-label*="スペクト比"], button:has-text("アスペクト比")')
      .count()
      .catch(() => 0)) > 0
  );
}

/**
 * The picture mode of Gemini.
 *
 * The entry of the picture in the navigation opens it.  The page may
 * still show the chat, so the mode is entered again when the ratio
 * button is not there yet.
 */
async function enterImageMode(page) {
  const entry = page.locator('gem-nav-list-item:has-text("画像") a').first();
  if ((await entry.count().catch(() => 0)) === 0) return false;
  await entry.click({ force: true, timeout: 8000 }).catch(() => {});
  for (let i = 0; i < 20; i += 1) {
    if (await hasRatioButton(page)) return true;
    await page.waitForTimeout(500);
  }
  return false;
}

/**
 * The picture that Gemini made, as the bytes of a file.
 *
 * The picture of the answer is a blob of the page, so it is drawn on a
 * canvas and read from there.  Only a picture that appeared after the
 * prompt is taken, so the picture of an older chat is never used.
 */
async function collectImage(page, known) {
  const deadline = Date.now() + 180000;
  while (Date.now() < deadline) {
    const data = await page.evaluate((before) => {
      const nodes = Array.from(document.querySelectorAll('img.image'));
      const fresh = nodes.filter((node) => !before.includes(node.currentSrc || node.src || ''));
      const node = fresh.find((item) => item.naturalWidth) || fresh[0];
      if (!node || !node.naturalWidth) return null;
      const canvas = document.createElement('canvas');
      canvas.width = node.naturalWidth;
      canvas.height = node.naturalHeight;
      const context = canvas.getContext('2d');
      context.drawImage(node, 0, 0);
      const bytes = canvas.toDataURL('image/png').split(',')[1] ?? '';
      if (!bytes) return null;
      return { bytes, width: node.naturalWidth, height: node.naturalHeight };
    }, known);
    if (data) {
      const bytes = Buffer.from(data.bytes, 'base64');
      if (bytes.length > 8192) {
        return { bytes, mimeType: 'image/png' };
      }
    }
    await page.waitForTimeout(2000);
  }
  return null;
}

/** The pictures that are on the page now. */
async function knownPictures(page) {
  return page.evaluate(() =>
    Array.from(document.querySelectorAll('img.image')).map(
      (node) => node.currentSrc || node.src || '',
    ),
  );
}

/**
 * A new chat, so the pictures of the other chats are not in the way.
 */
async function startNewChat(page) {
  const entry = page.locator('gem-nav-list-item:has-text("チャットを新規作成")').first();
  if ((await entry.count().catch(() => 0)) === 0) {
    // The name of the entry changes with the language of the page, so
    // the chat is not started when it is not found.  The pictures that
    // were on the page are remembered, so an older picture is not
    // taken for the new one.
    return false;
  }
  await entry.click({ force: true, timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(3000);
  return true;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const logDir = args.logDir || path.join(process.env.TEMP ?? '.', 'mivibe-icon-logs');
  if (!args.prompt) {
    emit(await fail('SCRIPT_ERROR', '--prompt がありません', null, logDir));
    return;
  }
  if (!args.outPath) {
    emit(await fail('SCRIPT_ERROR', '--out がありません', null, logDir));
    return;
  }

  let chromium;
  for (const candidate of playwrightPaths()) {
    try {
      ({ chromium } = require(candidate));
      break;
    } catch {
      /* 次の候補へ */
    }
  }
  if (!chromium) {
    emit(await fail('PLAYWRIGHT_NOT_FOUND', 'playwright が見つかりません', null, logDir));
    return;
  }

  const edge = findEdge();
  if (!edge) {
    emit(await fail('EDGE_NOT_FOUND', 'msedge.exe が見つかりません', null, logDir));
    return;
  }

  let browser;
  let page;
  try {
    const context = await chromium.launchPersistentContext(args.userDataDir, {
      executablePath: edge,
      headless: args.headless,
      args: ['--no-first-run', '--window-size=1400,1000'],
    });
    browser = context;
    page = context.pages()[0] ?? (await context.newPage());
    await page.goto('https://gemini.google.com/app', {
      waitUntil: 'domcontentloaded',
      timeout: 60000,
    });
    await page.waitForTimeout(4000);

    // A new chat, so the pictures of the other chats are not taken for
    // the new one.
    await startNewChat(page);

    // The picture mode is chosen with the entry of the picture in the
    // navigation.  The ratio button appears only in that mode, so it is
    // the mark that the mode is on.
    await enterImageMode(page);
    if (!(await hasRatioButton(page))) {
      emit(await fail('IMAGE_MODE_UNAVAILABLE', '画像モードへ切り替えられません', page, logDir));
      return;
    }

    const input = page.locator('[role="textbox"][aria-label*="プロンプト"]').first();
    if ((await input.count().catch(() => 0)) === 0) {
      const other = page.locator('rich-textarea .ql-editor').first();
      if ((await other.count().catch(() => 0)) === 0) {
        emit(await fail('PROMPT_NOT_FOUND', '入力欄が見つかりません', page, logDir));
        return;
      }
    }
    const field = (await input.count().catch(() => 0)) > 0 ? input : page.locator('rich-textarea .ql-editor').first();

    // The pictures that are on the page now are remembered, so only a
    // picture that appears after the prompt is taken.
    const known = await knownPictures(page);

    await field.click({ force: true });
    // The text is set at once, because typing it letter by letter takes
    // a long time with a long prompt.
    await field.evaluate((node, text) => {
      node.focus();
      node.textContent = text;
      node.dispatchEvent(new InputEvent('input', { bubbles: true }));
    }, args.prompt);
    await page.waitForTimeout(800);
    await page.keyboard.press('Enter');

    const deadline = Date.now() + args.timeoutMs;
    let image = null;
    while (Date.now() < deadline && !image) {
      image = await collectImage(page, known);
      if (!image) {
        // The server may refuse the request, so the reason is read
        // before the wait is over.
        const reason = await page.evaluate(() => {
          const text = document.body.innerText || '';
          for (const mark of [
            "hard time fulfilling",
            "can help you with something else",
            'Failed Image Generation Request',
            'Failed ',
          ]) {
            if (text.includes(mark)) return mark;
          }
          return '';
        });
        if (reason) {
          emit(
            await fail(
              'GENERATION_FAILED_BY_GEMINI',
              `Gemini が生成を拒みました: ${reason}`,
              page,
              logDir,
            ),
          );
          return;
        }
        await page.waitForTimeout(2000);
      }
    }
    if (!image) {
      emit(await fail('GENERATION_TIMEOUT', '画像が生成されませんでした', page, logDir));
      return;
    }

    mkdirSync(path.dirname(args.outPath), { recursive: true });
    writeFileSync(args.outPath, image.bytes);
    emit({
      ok: true,
      file: args.outPath,
      bytes: image.bytes.length,
      mimeType: image.mimeType,
    });
  } catch (exc) {
    emit(await fail('SCRIPT_ERROR', String(exc?.message ?? exc), page, logDir));
  } finally {
    try {
      await browser?.close();
    } catch {
      /* the browser is closed anyway */
    }
  }
}

await main();
