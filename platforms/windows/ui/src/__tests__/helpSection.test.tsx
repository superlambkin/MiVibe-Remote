import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { HelpSection } from "../sections/HelpSection";
import { I18nProvider } from "../i18n";
import { en, ja, zh } from "../i18n/messages";
import { RELEASE_HISTORY } from "../releaseHistory";

function renderHelp() {
  return render(
    <I18nProvider>
      <HelpSection
        config={{ version: "0.4.0" }}
        onConfigChange={() => {}}
        notify={() => {}}
      />
    </I18nProvider>,
  );
}

/** The screens that the guide tells about. */
type MessageKey = keyof typeof ja;

const GUIDE_SCREENS: { title: MessageKey; text: MessageKey }[] = [
  { title: "help.guide.buttons", text: "help.guide.buttonsText" },
  { title: "help.guide.presets", text: "help.guide.presetsText" },
  { title: "help.guide.glass", text: "help.guide.glassText" },
  { title: "help.guide.settings", text: "help.guide.settingsText" },
  { title: "help.guide.doctor", text: "help.guide.doctorText" },
  { title: "help.guide.monitor", text: "help.guide.monitorText" },
  { title: "help.guide.status", text: "help.guide.statusText" },
  { title: "help.guide.tray", text: "help.guide.trayText" },
  { title: "help.guide.power", text: "help.guide.powerText" },
];

describe("the help of the program", () => {
  it("tells what every screen is for", () => {
    renderHelp();

    expect(screen.getByText("使い方")).toBeTruthy();
    for (const guide of GUIDE_SCREENS) {
      expect(screen.getByText(ja[guide.title])).toBeTruthy();
    }
  });

  it("explains every screen", () => {
    renderHelp();

    for (const guide of GUIDE_SCREENS) {
      const text = ja[guide.text];
      expect(text.length, guide.text).toBeGreaterThan(20);
      expect(screen.getByText(text)).toBeTruthy();
    }
  });

  it("tells that the tray keeps the program alive", () => {
    renderHelp();

    expect(screen.getByText("トレイから使う")).toBeTruthy();
    expect(ja["help.guide.trayText"]).toContain("トレイ");
  });

  it("tells that the power key fills the screen", () => {
    renderHelp();

    expect(screen.getByText("Power キーでアプリを出す")).toBeTruthy();
    expect(ja["help.guide.powerText"]).toContain("最大化");
  });

  it("quotes the names of the buttons that really exist", () => {
    // The guide tells the user what to press, so the names it quotes
    // have to be the names of the buttons of the window.
    expect(ja["help.guide.buttonsText"]).toContain(ja["buttons.target"]);
    expect(ja["help.guide.presetsText"]).toContain(ja["preset.clearKeys"]);
    expect(zh["help.guide.presetsText"]).toContain(zh["preset.clearKeys"]);
    expect(en["help.guide.presetsText"]).toContain(en["preset.clearKeys"]);
  });

  it("uses the name of the screen of the navigation", () => {
    // The guide names the screens, so the names are the ones of the
    // navigation.
    expect(ja["help.guide.buttons"]).toBe(ja["nav.buttons"]);
    expect(ja["help.guide.presets"]).toBe(ja["nav.presets"]);
    expect(ja["help.guide.glass"]).toBe(ja["nav.glass"]);
    expect(ja["help.guide.settings"]).toBe(ja["nav.settings"]);
    expect(ja["help.guide.doctor"]).toBe(ja["nav.doctor"]);
    expect(ja["help.guide.monitor"]).toBe(ja["nav.monitor"]);
    expect(ja["help.guide.status"]).toBe(ja["nav.status"]);
    expect(zh["help.guide.doctor"]).toBe(zh["nav.doctor"]);
    expect(en["help.guide.doctor"]).toBe(en["nav.doctor"]);
  });
});

describe("the history of the versions", () => {
  it("tells the version that is being made", () => {
    expect(RELEASE_HISTORY[0].version).toBe("0.7.24");
  });

  it("tells what the version with the icons added", () => {
    const note = RELEASE_HISTORY.find((item) => item.version === "0.5.0");
    const added = (note?.added ?? []).join(" ");

    expect(added).toContain("アイコン");
    expect(added).toContain("ホットキー");
  });

  it("tells what the version with the icons fixed", () => {
    const note = RELEASE_HISTORY.find((item) => item.version === "0.5.0");
    const fixed = (note?.fixed ?? []).join(" ");

    expect(fixed).toContain("アイコン");
  });

  it("tells what the newest version fixed", () => {
    const fixed = RELEASE_HISTORY[0].fixed.join(" ");

    expect(fixed).toContain("AI グラス");
  });

  it("tells what the newest version added", () => {
    const added = RELEASE_HISTORY[0].added.join(" ");

    expect(added).toContain("AI グラス");
  });

  it("tells the versions in the order they came out", () => {
    const versions = RELEASE_HISTORY.map((note) => note.version);

    expect(versions).toEqual(["0.7.24", "0.7.0", "0.6.9", "0.6.8", "0.6.7", "0.6.6", "0.6.5", "0.6.4", "0.6.3", "0.6.2", "0.6.1", "0.6.0", "0.5.9", "0.5.8", "0.5.7", "0.5.6", "0.5.5", "0.5.4", "0.5.3", "0.5.2", "0.5.1", "0.5.0", "0.4.0", "0.3.0", "0.2.1", "0.2.0"]);
  });

  it("tells something for every version", () => {
    for (const note of RELEASE_HISTORY) {
      expect(note.added.length, note.version).toBeGreaterThan(0);
      expect(note.improved.length, note.version).toBeGreaterThan(0);
      expect(note.fixed.length, note.version).toBeGreaterThan(0);
    }
  });

  it("tells the versions in the same words", () => {
    // Every version says what it added, improved and fixed, in the same
    // way, so the list reads as one.  The words of the list do not
    // carry a mark of their own, so the list of the new version reads
    // like the older ones.
    for (const note of RELEASE_HISTORY) {
      for (const item of note.added) {
        expect(item, note.version).not.toMatch(/[。！？]$/);
      }
    }
  });
});
