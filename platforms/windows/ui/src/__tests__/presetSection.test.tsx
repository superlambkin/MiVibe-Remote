import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { PresetSection } from "../sections/PresetSection";
import { I18nProvider } from "../i18n";
import { api } from "../api/client";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      presets: vi.fn(async () => ({
        presets: ["codex", "obsidian"],
        active: "codex",
        custom: [],
        names: {},
      })),
      switchTarget: vi.fn(async () => ({
        target: "obsidian",
        launch: false,
        preset: "codex",
        presets: [],
      })),
      presetProcesses: vi.fn(async () => ({
        processes: [],
        follow: false,
      })),
      savePresetsAsDefaults: vi.fn(async () => ({
        presets: ["codex", "obsidian"],
        count: 2,
      })),
    },
  };
});

function renderPresets() {
  return render(
    <I18nProvider>
      <PresetSection
        active="codex"
        onChanged={() => {}}
        notify={() => {}}
      />
    </I18nProvider>,
  );
}

describe("the profiles of the user", () => {
  it("can be kept as the defaults of every profile", async () => {
    renderPresets();

    const button = await screen.findByText(
      "現在のプリセットをデフォルトとして保存",
    );
    fireEvent.click(button);

    await waitFor(() => {
      expect(api.savePresetsAsDefaults).toHaveBeenCalled();
    });
  });
});
