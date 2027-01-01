import { describe, expect, it } from "vitest";
import {
  describeAction,
  describeActionWithPath,
  outputFor,
} from "../components/actionText";

describe("the output of a key", () => {
  it("says what a command does", () => {
    expect(describeAction({ type: "command", label: "Obsidian.exe" })).toBe(
      "Obsidian.exe"
    );
  });

  it("says where a click lands", () => {
    expect(describeAction({ type: "click", x: 10, y: 20 })).toBe("(10, 20)");
  });

  it("says the keys of a shortcut", () => {
    expect(describeAction({ type: "hotkey", keys: ["ctrl", "c"] })).toBe(
      "Ctrl + C"
    );
  });

  it("says the text that is typed", () => {
    expect(describeAction({ type: "text", text: "hello" })).toBe("hello");
  });

  it("says the direction of the wheel", () => {
    expect(describeAction({ type: "mouse_wheel", delta: 1 })).toBe("▲");
    expect(describeAction({ type: "mouse_wheel", delta: -1 })).toBe("▼");
  });

  it("says the profile the key switches to", () => {
    expect(
      describeAction({ type: "preset_cycle" }, "プリセット切替", "obsidian")
    ).toBe("プリセット切替 → obsidian");
  });

  it("says the AI glasses Live action and mode", () => {
    expect(
      describeAction({
        type: "glass_live_toggle",
        mode: "toggle",
        label: "AIグラス Live 通話",
      })
    ).toBe("AIグラス Live 通話 (ON/OFF)");
    expect(
      describeAction({
        type: "glass_live_toggle",
        mode: "start",
        label: "AIグラス Live 通話",
      })
    ).toBe("AIグラス Live 通話 (ON)");
    expect(
      describeAction({
        type: "glass_live_toggle",
        mode: "wakeup_toggle",
        label: "AIグラス Live 通話",
      })
    ).toBe("AIグラス Live 通話 (Hi, MiuMiu)");
  });

  it("says nothing when there is no action", () => {
    expect(describeAction(undefined)).toBe("");
  });
});

describe("the words of an action with its program", () => {
  it("says the program it opens", () => {
    expect(
      describeActionWithPath(
        { type: "command", label: "Obsidian.exe" },
        "C:/apps/Obsidian.exe"
      )
    ).toBe("Obsidian.exe (C:/apps/Obsidian.exe)");
  });

  it("says the same words when there is no program", () => {
    expect(
      describeActionWithPath({ type: "command", label: "Obsidian.exe" })
    ).toBe("Obsidian.exe");
  });

  it("says nothing when there is no action", () => {
    expect(describeActionWithPath(undefined)).toBe("");
  });
});

describe("the output of a key in the history", () => {
  it("is found by the name of the key", () => {
    const bindings = {
      power: [{ type: "command", label: "Obsidian.exe" }],
    };
    expect(outputFor(bindings, "power")).toBe("Obsidian.exe");
  });

  it("takes the first action of the key", () => {
    const bindings = {
      up: [{ type: "click", x: 1, y: 2 }, { type: "text", text: "later" }],
    };
    expect(outputFor(bindings, "up")).toBe("(1, 2)");
  });

  it("is empty when the key has nothing", () => {
    expect(outputFor({}, "power")).toBe("");
    expect(outputFor({ power: [] }, "power")).toBe("");
  });
});
