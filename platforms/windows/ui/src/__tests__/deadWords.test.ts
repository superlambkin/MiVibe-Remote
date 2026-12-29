import { describe, expect, it } from "vitest";
import { en, ja, zh } from "../i18n/messages";

/**
 * The sources of the screen, read by the build itself.
 */
const SOURCES: Record<string, string> = import.meta.glob("../**/*.{ts,tsx}", {
  query: "?raw",
  import: "default",
  eager: true,
});

/**
 * The words of the screen are looked up by their key, so a word that
 * nothing uses is a word that is never seen.  The keys that are made up
 * while the screen runs (the doctor sends its own key) are not checked.
 */
function isMadeUp(key: string): boolean {
  // The doctor and the server send their own key, and the words of the
  // tabs and of the kinds are made up while the screen runs.
  return (
    key.startsWith("doctor.") ||
    key.startsWith("api.error.") ||
    key.startsWith("glass.tab") ||
    key.startsWith("glass.kind")
  );
}

function theSourceOfTheScreen(): string {
  const texts: string[] = [];
  for (const [path, text] of Object.entries(SOURCES)) {
    // The dictionary itself and the tests do not use the words.
    if (path.includes("i18n/messages.ts")) continue;
    if (path.includes("__tests__/")) continue;
    texts.push(text);
  }
  return texts.join("\n");
}

describe("the words of the screen", () => {
  it("are all used somewhere", () => {
    const source = theSourceOfTheScreen();
    const dead = Object.keys(ja).filter(
      (key) => !isMadeUp(key) && !source.includes(`"${key}"`)
    );
    expect(dead).toEqual([]);
  });

  it("are the same in every language", () => {
    expect(Object.keys(zh).sort()).toEqual(Object.keys(ja).sort());
    expect(Object.keys(en).sort()).toEqual(Object.keys(ja).sort());
  });
});
