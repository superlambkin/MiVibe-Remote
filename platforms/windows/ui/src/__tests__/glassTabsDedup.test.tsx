import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { GlassSection } from "../sections/GlassSection";
import { I18nProvider } from "../i18n";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      ...actual.api,
      glassConfig: vi.fn(async () => ({
        config: { wifi: { keep_connected: true } },
        captures_dir: "",
        available: true,
      })),
      glassSchema: vi.fn(async () => ({
        groups: ["wifi", "wifi", "glasses"],
        fields: {
          wifi: [
            {
              key: "keep_connected",
              label_ja: "接続を維持",
              label_zh: "保持连接",
              label_en: "Keep connected",
              kind: "bool",
              help_ja: "取得後に Wi-Fi を切らない",
              help_zh: "取得后不断开 Wi-Fi",
              help_en: "Keep Wi-Fi connected",
              choices: [],
              choices_from: "",
              minimum: null,
              maximum: null,
              step: null,
              unit: "",
              secret: false,
              readonly: false,
            },
            {
              key: "keep_connected",
              label_ja: "接続を維持",
              label_zh: "保持连接",
              label_en: "Keep connected",
              kind: "bool",
              help_ja: "取得後に Wi-Fi を切らない",
              help_zh: "取得后不断开 Wi-Fi",
              help_en: "Keep Wi-Fi connected",
              choices: [],
              choices_from: "",
              minimum: null,
              maximum: null,
              step: null,
              unit: "",
              secret: false,
              readonly: false,
            },
          ],
          glasses: [],
        },
        source: "bridge",
      })),
      queryGlassCaptures: vi.fn(async () => ({
        captures: [],
        total: 0,
        shown: 0,
        kinds: {},
        captures_dir: "",
      })),
      wifiStatus: vi.fn(async () => ({
        cards: [],
        glasses: { connected: false, bluetooth_connected: false },
      })),
      glassInterfaces: vi.fn(async () => ({ interfaces: [] })),
    },
  };
});

describe("GlassSection deduplication", () => {
  it("renders unique tabs and single label per boolean toggle", async () => {
    render(
      <I18nProvider>
        <GlassSection notify={() => {}} />
      </I18nProvider>
    );

    const tabs = await screen.findAllByRole("tab");
    expect(tabs).toHaveLength(2);
    expect(tabs[0].textContent).toContain("1");
    expect(await screen.findAllByText("接続を維持")).toHaveLength(1);
  });
});
