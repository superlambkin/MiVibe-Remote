import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GlassSection } from "../sections/GlassSection";
import { I18nProvider } from "../i18n";
import { api } from "../api/client";

const schema = {
  groups: ["hotkeys"],
  fields: {
    hotkeys: [
      {
        key: "capture_ble_photo",
        label_ja: "BLE 撮影",
        label_zh: "BLE 拍照",
        label_en: "BLE capture",
        kind: "text",
        help_ja: "",
        help_zh: "",
        help_en: "",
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
  },
  source: "local",
};

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      glassSchema: vi.fn(async () => schema),
      glassConfig: vi.fn(async () => ({
        config: { hotkeys: { capture_ble_photo: "ctrl+alt+g" } },
      })),
      saveGlassConfig: vi.fn(async (payload: unknown) => ({
        config: payload,
      })),
      glassCaptures: vi.fn(async () => ({ captures: [], directory: "" })),
    },
  };
});

function renderGlasses() {
  return render(
    <I18nProvider>
      <GlassSection notify={() => {}} />
    </I18nProvider>,
  );
}

describe("the hotkey of the glasses", () => {
  it("can be cleared, so the glasses do not use it", async () => {
    renderGlasses();

    const clear = await screen.findByText("無効にする");
    fireEvent.click(clear);

    await waitFor(() => {
      expect(api.saveGlassConfig).toHaveBeenCalledWith({
        hotkeys: { capture_ble_photo: "" },
      });
    });
  });
});
