import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { SettingsSection } from "../sections/SettingsSection";

// The list of the presets already holds the custom ones, and the custom
// ones are given again.  So the same profile was shown twice.
const presets = vi.fn(async (): Promise<{
  presets: string[];
  active: string;
  custom: { id: string; name: string }[];
  names: Record<string, string>;
}> => ({
  presets: ["codex", "obsidian", "custom_1c59caf9f06a"],
  active: "codex",
  custom: [{ id: "custom_1c59caf9f06a", name: "Music" }],
  names: { custom_1c59caf9f06a: "Music" },
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      presets: () => presets(),
      voiceDevices: async () => ({ devices: [] }),
    },
  };
});

describe("the presets of the general settings", () => {
  it("shows a profile once, even when the list holds it twice", async () => {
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
      expect(screen.getAllByText("Music").length).toBeGreaterThan(0);
    });

    // Every list of the presets holds the profile once, not twice.
    for (const select of screen.getAllByRole("combobox")) {
      const options = Array.from(select.querySelectorAll("option"));
      const music = options.filter((option) => option.textContent === "Music");
      expect(music.length, select.getAttribute("aria-label") ?? "select").toBe(1);
    }
  });
});
