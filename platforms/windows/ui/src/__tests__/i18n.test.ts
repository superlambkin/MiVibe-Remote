import { describe, expect, it } from "vitest";
import { en, ja, zh } from "../i18n/messages";

describe("the message dictionaries", () => {
  it("carry the same keys in every language", () => {
    expect(Object.keys(ja).sort()).toEqual(Object.keys(zh).sort());
    expect(Object.keys(ja).sort()).toEqual(Object.keys(en).sort());
  });

  it("have no empty text", () => {
    for (const [key, value] of Object.entries(ja)) {
      expect(value.length, key).toBeGreaterThan(0);
    }
  });
});

describe("the japanese dictionary", () => {
  it("uses japanese for the navigation", () => {
    expect(ja["nav.buttons"]).toBe("キー割り当て");
    expect(ja["nav.settings"]).toBe("設定");
    expect(ja["nav.doctor"]).toBe("環境チェック");
    expect(ja["nav.monitor"]).toBe("キー入力テスト");
    expect(ja["nav.status"]).toBe("状態");
  });

  it("uses japanese for the buttons", () => {
    expect(ja["buttons.hotkey"]).toBe("ショートカット");
    expect(ja["buttons.test"]).toBe("テスト実行");
    expect(ja["buttons.restartBridge"]).toBe("ブリッジを再起動");
    expect(ja["buttons.record"]).toBe("按键を記録");
  });

  it("uses japanese for the settings and the status", () => {
    expect(ja["settings.autostart"]).toBe("Windows 起動時に自動実行");
    expect(ja["status.running"]).toBe("稼働中");
    expect(ja["theme.dark"]).toBe("ダーク");
    expect(ja["theme.light"]).toBe("ライト");
  });

  it("only shares the text with chinese where both languages say it alike", () => {
    const keys = Object.keys(ja) as (keyof typeof ja)[];
    const shared = keys.filter((key) => ja[key] === zh[key]);
    expect(shared.sort()).toEqual(
      [
        "app.title",
        "buttons.save",
        "doctor.asr",
        "doctor.detail.config.summary",
        "preset.active",
      ].sort()
    );
  });
});
