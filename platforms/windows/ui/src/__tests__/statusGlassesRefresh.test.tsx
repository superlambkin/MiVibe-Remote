import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { StatusSection } from "../sections/StatusSection";
import type { AppState } from "../api/client";

const refreshGlasses = vi.fn(async () => ({
  battery: 42,
  bluetooth: true,
  wifi: { connected: true, ssid: "MaayaKentoLab_5G", interface: "WLAN" },
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      refreshGlasses: (...args: unknown[]) => refreshGlasses(...(args as [])),
    },
  };
});

function theState() {
  return {
    status: { bridge_alive: true, audio_alive: false },
    battery: { remote: 81, glasses: 42 },
    glasses_bluetooth: true,
    glasses_wifi: {
      connected: true,
      ssid: "MaayaKentoLab_5G",
      interface: "WLAN",
      bluetooth_connected: true,
    },
    config: {},
    logs: [],
  } as unknown as AppState;
}

function renderStatus() {
  return render(
    <I18nProvider>
      <StatusSection state={theState()} notify={() => {}} />
    </I18nProvider>,
  );
}

describe("the state of the glasses in the status", () => {
  it("shows the network of the glasses", () => {
    renderStatus();

    expect(screen.getByText("AI グラスの Wi-Fi")).toBeTruthy();
    // The network the glasses are on is shown.
    expect(screen.getByText(/MaayaKentoLab_5G/)).toBeTruthy();
  });

  it("is refreshed when the user clicks it", async () => {
    renderStatus();

    const glasses = screen.getByText("AI グラスの Bluetooth").closest(".stat");
    expect(glasses).toBeTruthy();
    fireEvent.click(glasses as HTMLElement);

    await waitFor(() => {
      expect(refreshGlasses).toHaveBeenCalled();
    });
  });
});
