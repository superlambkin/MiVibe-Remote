import { describe, expect, it } from "vitest";
import { checkGlassHotkey, toGlassHotkey } from "../glassHotkey";

describe("the hotkey of the glasses", () => {
  it("puts the modifiers in front", () => {
    const result = toGlassHotkey(["leftctrl", "leftalt", "g"]);
    expect(result.spec).toBe("ctrl+alt+g");
    expect(result.error).toBe("");
  });

  it("joins the two sides of a modifier", () => {
    expect(toGlassHotkey(["rightctrl", "g"]).spec).toBe("ctrl+g");
    expect(toGlassHotkey(["rightalt", "rightshift", "v"]).spec).toBe("alt+shift+v");
    expect(toGlassHotkey(["leftwin", "s"]).spec).toBe("win+s");
  });

  it("keeps the key of the letter", () => {
    expect(toGlassHotkey(["f9"]).spec).toBe("f9");
    expect(toGlassHotkey(["ctrl", "1"]).spec).toBe("ctrl+1");
    expect(toGlassHotkey(["ctrl", "enter"]).spec).toBe("ctrl+enter");
    expect(toGlassHotkey(["ctrl", "esc"]).spec).toBe("ctrl+esc");
  });

  it("refuses a key the glasses do not know", () => {
    const result = toGlassHotkey(["volume_up"]);
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });

  it("needs a modifier beside a key that is typed", () => {
    // A single letter would become a hotkey of the whole Windows, and
    // the letter would not reach any other program.
    const result = toGlassHotkey(["a"]);
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });

  it("needs a modifier beside the space and the enter", () => {
    expect(toGlassHotkey(["space"]).spec).toBe("");
    expect(toGlassHotkey(["enter"]).spec).toBe("");
  });

  it("takes a function key without a modifier", () => {
    expect(toGlassHotkey(["f9"]).spec).toBe("f9");
  });

  it("refuses a set without a key", () => {
    const result = toGlassHotkey(["leftctrl"]);
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });

  it("checks the text the user typed", () => {
    expect(checkGlassHotkey("ctrl+alt+g").spec).toBe("ctrl+alt+g");
    expect(checkGlassHotkey("ctrl+alt+g").error).toBe("");
  });

  it("refuses a text with two keys", () => {
    // The glasses would stop listening when they read such a text.
    const result = checkGlassHotkey("ctrl+a b");
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });

  it("refuses a text without a modifier", () => {
    const result = checkGlassHotkey("a");
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });

  it("refuses an empty text", () => {
    expect(checkGlassHotkey("").spec).toBe("");
    expect(checkGlassHotkey("   ").error).not.toBe("");
  });

  it("refuses an empty set", () => {
    const result = toGlassHotkey([]);
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });
});
