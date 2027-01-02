import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { SettingsSection } from "../sections/SettingsSection";

const presets = vi.fn(async (): Promise<{
  presets: string[];
  active: string;
  custom: { id: string; name: string; presets: never[] }[];
  names: Record<string, string>;
}> => ({
  presets: ["codex", "obsidian"],
  active: "codex",
  custom: [{ id: "myprofile", name: "My profile", presets: [] }],
  names: { myprofile: "My profile" },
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

function renderSettings() {
  return render(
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
}

describe("the profiles of the settings", () => {
  it("offers the profiles of the user as well", async () => {
    renderSettings();

    await waitFor(() => expect(presets).toHaveBeenCalled());
    const options = screen.getAllByRole("option", { name: "My profile" });
    expect(options.length).toBeGreaterThan(0);
  });

  it("offers the profile of the last time", async () => {
    renderSettings();

    await waitFor(() => expect(presets).toHaveBeenCalled());
    expect(
      screen.getAllByRole("option", { name: "前回使ったプロファイル" }).length
    ).toBeGreaterThan(0);
  });

  it("offers the profiles of the factory as well", async () => {
    renderSettings();

    await waitFor(() => expect(presets).toHaveBeenCalled());
    expect(screen.getAllByRole("option", { name: "codex" }).length).toBeGreaterThan(
      0
    );
  });

  it("lets the user configure startup AI glasses BLE and Wi-Fi auto-connect", async () => {
    const onConfigChange = vi.fn();
    render(
      <I18nProvider>
        <SettingsSection
          config={{ active_preset: "codex" }}
          dirty={false}
          autostart={{ enabled: false, command: "" }}
          onConfigChange={onConfigChange}
          notify={() => {}}
        />
      </I18nProvider>
    );

    await waitFor(() => expect(presets).toHaveBeenCalled());
    const bleToggle = screen.getByRole("switch", {
      name: /起動時に BLE 接続を自動確認する/,
    });
    expect(bleToggle.getAttribute("aria-checked")).toBe("true");
    fireEvent.click(bleToggle);
    expect(onConfigChange).toHaveBeenCalledWith(
      expect.objectContaining({ glasses_startup_ble_check: false })
    );

    fireEvent.click(screen.getByTestId("startup-wifi-mode-off"));
    expect(onConfigChange).toHaveBeenCalledWith(
      expect.objectContaining({ glasses_startup_wifi_mode: "off" })
    );

    fireEvent.click(screen.getByTestId("startup-wifi-mode-auto"));
    expect(onConfigChange).toHaveBeenCalledWith(
      expect.objectContaining({ glasses_startup_wifi_mode: "auto" })
    );
  });
});
