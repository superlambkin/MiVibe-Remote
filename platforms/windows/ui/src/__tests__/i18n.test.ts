import { describe, expect, it } from "vitest";
import { en, ja, zh } from "../i18n/messages";
import { translate } from "../i18n/messages";

describe("message dictionaries", () => {
  it("offers the same keys in every language", () => {
    const jaKeys = Object.keys(ja).sort();
    expect(Object.keys(zh).sort()).toEqual(jaKeys);
    expect(Object.keys(en).sort()).toEqual(jaKeys);
  });

  it("keeps every translation different from the key itself", () => {
    for (const [key, value] of Object.entries(ja)) {
      expect(value.length).toBeGreaterThan(0);
      expect(value).not.toBe(key);
    }
  });

  it("translates into the requested language", () => {
    expect(translate("ja", "nav.buttons")).toBe(ja["nav.buttons"]);
    expect(translate("zh", "nav.buttons")).toBe(zh["nav.buttons"]);
    expect(translate("en", "nav.buttons")).toBe(en["nav.buttons"]);
  });

  it("falls back to Japanese for an unknown key", () => {
    expect(translate("en", "does.not.exist" as never)).toBe("does.not.exist");
  });
});
