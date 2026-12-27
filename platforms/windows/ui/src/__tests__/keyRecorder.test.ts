import { describe, expect, it } from "vitest";
import { keyTokensFromCode, describeTokens } from "../components/keyRecorder";

describe("keyTokensFromCode", () => {
  it("maps the left and the right control separately", () => {
    expect(keyTokensFromCode(["ControlLeft", "ArrowRight"])).toEqual([
      "leftctrl",
      "right",
    ]);
    expect(keyTokensFromCode(["ControlRight", "ArrowRight"])).toEqual([
      "rightctrl",
      "right",
    ]);
  });

  it("maps the arrows", () => {
    expect(keyTokensFromCode(["ArrowLeft"])).toEqual(["left"]);
    expect(keyTokensFromCode(["ArrowUp"])).toEqual(["up"]);
    expect(keyTokensFromCode(["ArrowDown"])).toEqual(["down"]);
  });

  it("maps the named keys", () => {
    expect(keyTokensFromCode(["Enter"])).toEqual(["enter"]);
    expect(keyTokensFromCode(["Escape"])).toEqual(["esc"]);
    expect(keyTokensFromCode(["Space"])).toEqual(["space"]);
    expect(keyTokensFromCode(["Backspace"])).toEqual(["backspace"]);
    expect(keyTokensFromCode(["Tab"])).toEqual(["tab"]);
    expect(keyTokensFromCode(["Delete"])).toEqual(["delete"]);
    expect(keyTokensFromCode(["Home"])).toEqual(["home"]);
    expect(keyTokensFromCode(["End"])).toEqual(["end"]);
  });

  it("maps the letters and the digits", () => {
    expect(keyTokensFromCode(["KeyA"])).toEqual(["a"]);
    expect(keyTokensFromCode(["Digit7"])).toEqual(["7"]);
  });

  it("maps the function keys", () => {
    expect(keyTokensFromCode(["F5"])).toEqual(["f5"]);
    expect(keyTokensFromCode(["F12"])).toEqual(["f12"]);
  });

  it("maps the volume keys", () => {
    expect(keyTokensFromCode(["AudioVolumeUp"])).toEqual(["volume_up"]);
    expect(keyTokensFromCode(["AudioVolumeMute"])).toEqual(["volume_mute"]);
  });

  it("keeps several modifiers with the main key", () => {
    expect(
      keyTokensFromCode(["ControlLeft", "ShiftLeft", "KeyK"])
    ).toEqual(["leftctrl", "leftshift", "k"]);
  });

  it("ignores a combination without a main key", () => {
    expect(keyTokensFromCode(["ControlLeft", "ShiftLeft"])).toEqual([]);
  });

  it("ignores an unknown code", () => {
    expect(keyTokensFromCode(["Unidentified"])).toEqual([]);
  });
});

describe("describeTokens", () => {
  it("shows the left control with its side", () => {
    expect(describeTokens(["leftctrl", "right"])).toBe("Left Ctrl + Right");
  });

  it("shows a single key", () => {
    expect(describeTokens(["enter"])).toBe("Enter");
  });

  it("shows nothing for an empty list", () => {
    expect(describeTokens([])).toBe("");
  });
});
