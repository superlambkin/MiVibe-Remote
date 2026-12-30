import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GlassSection } from "../sections/GlassSection";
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
          ssid: "",
          ip: "",
          ap_host: "http://192.168.1.254",
          connected: false,
          bluetooth_connected: true,
        },
        glasses_connected: false,
      })),
      connectGlassesWifi: vi.fn(async () => ({
        ok: true,
        ssid: "DH-wI-7587",
        interface: "WLAN",
        host: "",
        error: "",
      })),
      disconnectGlassesWifi: vi.fn(async () => ({
        ok: true,
        ssid: "",
        interface: "WLAN",
        host: "",
        error: "",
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

describe("the Wi-Fi of the glasses", () => {
  it("can be connected when the glasses answer over Bluetooth", async () => {
    renderGlasses();

    const button = await screen.findByText("Wi-Fi に接続");
    fireEvent.click(button);

    await waitFor(() => {
      expect(api.connectGlassesWifi).toHaveBeenCalled();
    });
  });

  it("is not there when the glasses do not answer over Bluetooth", async () => {
    (api.wifiStatus as ReturnType<typeof vi.fn>).mockResolvedValue({
      cards: [],
      glasses: {
        interface: "WLAN",
        ssid: "",
        ip: "",
        ap_host: "",
        connected: false,
        bluetooth_connected: false,
      },
      glasses_connected: false,
    });

    renderGlasses();

    await waitFor(() => {
      expect(screen.queryByText("Wi-Fi に接続")).toBeNull();
    });
  });

  it("can be left when the glasses are connected", async () => {
    (api.wifiStatus as ReturnType<typeof vi.fn>).mockResolvedValue({
      cards: [],
      glasses: {
        interface: "WLAN",
        ssid: "DH-wI-7587",
        ip: "192.168.1.100",
        ap_host: "http://192.168.1.254",
        connected: true,
        bluetooth_connected: true,
      },
      glasses_connected: true,
    });

    renderGlasses();

    const button = await screen.findByText("Wi-Fi を切断");
    fireEvent.click(button);

    await waitFor(() => {
      expect(api.disconnectGlassesWifi).toHaveBeenCalled();
    });
  });
});
