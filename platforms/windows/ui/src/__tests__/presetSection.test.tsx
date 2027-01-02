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
      activatePreset: vi.fn(async (preset: string) => ({
        preset,
        presets: ["obsidian", "music", "ie"],
        launched: "",
      })),
      deleteAllPresets: vi.fn(async () => ({
        presets: [],
        custom: [],
        count: 0,
      })),
      restoreDefaultPresets: vi.fn(async () => ({
        presets: ["obsidian", "music", "ie"],
        active: "obsidian",
        count: 3,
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

  it("renders the overview cards and switches active preset directly", async () => {
    renderPresets();

    const obsidianCard = await screen.findByTestId("preset-card-obsidian");
    expect(obsidianCard).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "このプリセットを使う" }));
    await waitFor(() => {
      expect(api.activatePreset).toHaveBeenCalledWith("obsidian");
    });
  });

  it("deletes all presets after confirmation", async () => {
    renderPresets();

    const deleteAllButton = await screen.findByRole("button", { name: "全削除" });
    fireEvent.click(deleteAllButton);

    const dialogButtons = await screen.findAllByRole("button", { name: "全削除" });
    fireEvent.click(dialogButtons[dialogButtons.length - 1]);

    await waitFor(() => {
      expect(api.deleteAllPresets).toHaveBeenCalled();
    });
  });

  it("shows restore defaults button when preset list is empty", async () => {
    vi.mocked(api.presets).mockResolvedValueOnce({
      presets: [],
      active: "",
      custom: [],
      names: {},
    });
    renderPresets();

    const restoreBtn = await screen.findByRole("button", { name: "初期プリセットを復元" });
    fireEvent.click(restoreBtn);

    await waitFor(() => {
      expect(api.restoreDefaultPresets).toHaveBeenCalled();
    });
  });
});
