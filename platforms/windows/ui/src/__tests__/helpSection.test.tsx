import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { HelpSection } from "../sections/HelpSection";
import { I18nProvider } from "../i18n";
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

describe("the help of the program", () => {
  it("tells what every screen is for", () => {
    renderHelp();

    expect(screen.getByText("使い方")).toBeTruthy();
    expect(screen.getByText("キー割り当て")).toBeTruthy();
    expect(screen.getByText("プリセット設定")).toBeTruthy();
    expect(screen.getByText("AI グラス")).toBeTruthy();
    expect(screen.getByText("環境チェック")).toBeTruthy();
    expect(screen.getByText("キー入力テスト")).toBeTruthy();
    expect(screen.getByText("状態")).toBeTruthy();
  });

  it("tells that the tray keeps the program alive", () => {
    renderHelp();

    expect(screen.getByText("トレイから使う")).toBeTruthy();
  });

  it("tells that the power key fills the screen", () => {
    renderHelp();

    expect(screen.getByText("Power キーでアプリを出す")).toBeTruthy();
    expect(screen.getByText(/最大化してすぐ作業できる/)).toBeTruthy();
  });
});

describe("the history of the versions", () => {
  it("tells the version that is being made", () => {
    expect(RELEASE_HISTORY[0].version).toBe("0.4.0");
  });

  it("tells what the new version added", () => {
    const added = RELEASE_HISTORY[0].added.join(" ");

    expect(added).toContain("最大化");
    expect(added).toContain("アイコン");
  });

  it("tells what the new version fixed", () => {
    const fixed = RELEASE_HISTORY[0].fixed.join(" ");

    expect(fixed).toContain("アイコン");
  });

  it("tells the versions in the order they came out", () => {
    const versions = RELEASE_HISTORY.map((note) => note.version);

    expect(versions).toEqual(["0.4.0", "0.3.0", "0.2.1", "0.2.0"]);
  });

  it("tells something for every version", () => {
    for (const note of RELEASE_HISTORY) {
      expect(note.added.length, note.version).toBeGreaterThan(0);
      expect(note.improved.length, note.version).toBeGreaterThan(0);
      expect(note.fixed.length, note.version).toBeGreaterThan(0);
    }
  });
});
