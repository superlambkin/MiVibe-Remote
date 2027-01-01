import { describe, expect, it } from "vitest";
import schemaJson from "../../../source/standalone/glass_schema.json";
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
    expect(ja["buttons.record"]).toBe("キーを記録");
  });

  it("uses japanese for the settings and the status", () => {
    expect(ja["settings.autostart"]).toBe("Windows 起動時に自動実行");
    expect(ja["status.running"]).toBe("稼働中");
    expect(ja["theme.dark"]).toBe("ダーク");
    expect(ja["theme.light"]).toBe("ライト");
  });

  it("holds no chinese wording", () => {
    // The chinese words that a copy of the dictionary used to keep.
    const chinese = ["按键", "增益", "桥接", "帮助", "映射"];
    for (const [key, value] of Object.entries(ja)) {
      for (const word of chinese) {
        expect(value.includes(word), `${key}: ${value}`).toBe(false);
      }
    }
  });

  it("only shares the text with chinese where both languages say it alike", () => {
    const keys = Object.keys(ja) as (keyof typeof ja)[];
    const shared = keys.filter((key) => ja[key] === zh[key]);
    expect(shared.sort()).toEqual(
      [
        "app.title",
        "buttons.save",
        "chat.costLabel",
        "chat.modeLive",
        "chat.modeText",
        "chat.modeVision",
        "chat.modeWake",
        "doctor.asr",
        "doctor.detail.config.summary",
        "glass.kindBle",
        "glass.kindFullres",
        "glass.kindOcr",
        "glass.rangeHint",
        "glass.save",
        "glass.tabAgent",
        "glass.tabLive",
        "glass.tabWifi",
        "preset.active",
        "settings.voiceTargetAsr",
      ].sort()
    );
  });

  it("has the words of the filters of the pictures", () => {
    expect(ja["glass.filterKind"]).toBeTruthy();
    expect(ja["glass.filterAll"]).toBeTruthy();
    expect(ja["glass.filterDateFrom"]).toBeTruthy();
    expect(ja["glass.filterDateTo"]).toBeTruthy();
    expect(ja["glass.filterOrder"]).toBeTruthy();
    expect(ja["glass.orderNewest"]).toBeTruthy();
    expect(ja["glass.orderOldest"]).toBeTruthy();
    expect(ja["glass.selectMode"]).toBeTruthy();
    expect(ja["glass.deleteSelected"]).toBeTruthy();
    expect(ja["glass.deleteConfirm"]).toBeTruthy();
    expect(ja["glass.shownCount"]).toBeTruthy();
    expect(ja["glass.close"]).toBeTruthy();
    expect(ja["glass.kindBle"]).toBeTruthy();
    expect(ja["glass.kindFullres"]).toBeTruthy();
    expect(ja["glass.kindOcr"]).toBeTruthy();
    expect(ja["glass.kindLive"]).toBeTruthy();
    expect(ja["glass.kindPhoto"]).toBeTruthy();
  });


  it("has the words of the settings of the glasses", () => {
    expect(ja["glass.tabGlasses"]).toBeTruthy();
    expect(ja["glass.tabWifi"]).toBeTruthy();
    expect(ja["glass.tabHotkeys"]).toBeTruthy();
    expect(ja["glass.tabAudio"]).toBeTruthy();
    expect(ja["glass.tabAgent"]).toBeTruthy();
    expect(ja["glass.tabImage"]).toBeTruthy();
    expect(ja["glass.readonlyUnused"]).toBeTruthy();
    expect(ja["glass.readonlyQa"]).toBeTruthy();
    expect(ja["glass.show"]).toBeTruthy();
    expect(ja["glass.hide"]).toBeTruthy();
    expect(ja["glass.rangeHint"]).toBeTruthy();
  });


  it("has the words of the save button", () => {
    expect(ja["common.discard"]).toBeTruthy();
  });

  it("has the words of the voice channel", () => {
    expect(ja["settings.voiceChannel"]).toBeTruthy();
    expect(ja["settings.voiceChannelRemote"]).toBeTruthy();
    expect(ja["settings.voiceChannelDevice"]).toBeTruthy();
    expect(ja["settings.voiceDevice"]).toBeTruthy();
    expect(ja["settings.voiceDeviceHint"]).toBeTruthy();
    expect(ja["settings.voiceDeviceCableWarning"]).toBeTruthy();
  });

  it("has the words of writing a picture somewhere else", () => {
    expect(ja["glass.savePicture"]).toBeTruthy();
    expect(ja["glass.savePictureNothing"]).toBeTruthy();
    expect(ja["glass.pictureSaved"]).toBeTruthy();
    expect(ja["glass.savePicture"]).not.toBe(zh["glass.savePicture"]);
    expect(ja["glass.savePicture"]).not.toBe(en["glass.savePicture"]);
  });

  it("has the words of testing the agent", () => {
    expect(ja["glass.agentTest"]).toBeTruthy();
    expect(ja["glass.agentTesting"]).toBeTruthy();
    expect(ja["glass.agentTestOk"]).toBeTruthy();
    expect(ja["glass.agentTestFailed"]).toBeTruthy();
    expect(ja["glass.agentTest"]).not.toBe(zh["glass.agentTest"]);
    expect(ja["glass.agentTest"]).not.toBe(en["glass.agentTest"]);
  });
});

describe("the tabs of the settings of the glasses", () => {
  it("have a name in every language for every group of the schema", () => {
    // The tabs are made from the groups of the schema, so a group
    // without a name shows the key itself on the screen.
    const schema = schemaJson as { groups?: string[] };
    const groups = schema.groups ?? [];

    expect(groups.length).toBeGreaterThan(0);
    for (const group of groups) {
      const key = `glass.tab${group[0].toUpperCase()}${group.slice(1)}`;
      for (const [language, dictionary] of [
        ["ja", ja],
        ["zh", zh],
        ["en", en],
      ] as const) {
        expect(dictionary[key as keyof typeof ja], `${language} ${key}`).toBeTruthy();
      }
    }
  });
});
