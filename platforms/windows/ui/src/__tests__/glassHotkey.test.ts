import { describe, expect, it } from "vitest";
import { toGlassHotkey } from "../glassHotkey";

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
    expect(toGlassHotkey(["1"]).spec).toBe("1");
    expect(toGlassHotkey(["enter"]).spec).toBe("enter");
    expect(toGlassHotkey(["esc"]).spec).toBe("esc");
  });

  it("refuses a key the glasses do not know", () => {
    const result = toGlassHotkey(["volume_up"]);
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });

  it("refuses a set without a key", () => {
    const result = toGlassHotkey(["leftctrl"]);
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });

  it("refuses an empty set", () => {
    const result = toGlassHotkey([]);
    expect(result.spec).toBe("");
    expect(result.error).not.toBe("");
  });
});
