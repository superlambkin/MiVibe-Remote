import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { GlassSection } from "../sections/GlassSection";
import { I18nProvider } from "../i18n";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      glassConfig: vi.fn(async () => ({ config: { glasses: {}, wifi: {}, hotkeys: {} } })),
      glassSchema: vi.fn(async () => ({ groups: [], fields: {}, source: "local" })),
      glassCaptures: vi.fn(async () => ({
        captures: [],
        total: 0,
        shown: 0,
        kinds: {},
        captures_dir: "",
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
        glasses: {
          interface: "WLAN",
          ssid: "MaayaKentoLab_5G",
          ip: "192.168.0.186",
          ap_host: "http://192.168.1.254",
          connected: false,
          bluetooth_connected: true,
        },
        glasses_connected: false,
      })),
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

describe("the state of the glasses", () => {
  it("says that the glasses answer over Bluetooth", async () => {
    renderGlasses();

    // The glasses answer over Bluetooth, so that has to be said, even
    // when the Wi-Fi of the glasses is not joined.
    await waitFor(() => {
      expect(screen.getByText("Bluetooth")).toBeTruthy();
    });
    expect(screen.getByText("接続中")).toBeTruthy();
  });

  it("says that the Wi-Fi of the glasses is not joined", async () => {
    renderGlasses();

    await waitFor(() => {
      expect(screen.getByText("Wi-Fi")).toBeTruthy();
    });
    // The Wi-Fi is not joined, so it says so.
    expect(screen.getAllByText("接続していません").length).toBeGreaterThan(0);
  });
});
