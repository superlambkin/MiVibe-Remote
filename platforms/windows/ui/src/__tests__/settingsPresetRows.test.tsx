import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { SettingsSection } from "../sections/SettingsSection";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      presets: async () => ({
        presets: ["codex", "obsidian"],
        active: "codex",
        custom: [],
        names: { codex: "Codex", obsidian: "Obsidian" },
      }),
      voiceDevices: async () => ({ devices: [] }),
    },
  };
});

describe("the presets of the general settings", () => {
  it("puts the two preset lists in rows of their own", async () => {
    render(
      <I18nProvider>
        <SettingsSection
          config={{ active_preset: "codex" }}
          dirty={false}
          autostart={{ enabled: false, command: "" }}
          onConfigChange={() => {}}
          notify={() => {}}
        />
      </I18nProvider>
    );

    await waitFor(() => {
      expect(screen.getAllByRole("combobox").length).toBeGreaterThan(1);
    });

    // The list of the presets and the list of the startup profile show
    // the same things.  Side by side they look like the same thing
    // twice, so no row shows two of them.
    for (const row of Array.from(document.querySelectorAll(".row"))) {
      expect(row.querySelectorAll("select").length).toBeLessThanOrEqual(1);
    }

    // And the two have names that tell them apart.
    expect(screen.getByText("現在のプリセット")).toBeTruthy();
    expect(screen.getByText("起動時のプロファイル")).toBeTruthy();
  });
});
