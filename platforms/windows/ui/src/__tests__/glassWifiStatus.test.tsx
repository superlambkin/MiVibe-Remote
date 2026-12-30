import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { GlassSection } from "../sections/GlassSection";
import { I18nProvider } from "../i18n";
import { api } from "../api/client";

const cards = [
  {
    name: "WLAN",
    connected: true,
    ssid: "MaayaKentoLab_5G",
    band: "5 GHz",
    channel: 124,
    signal: 72,
    wireless: true,
  },
  {
    name: "WLAN 2",
    connected: false,
    ssid: "",
    band: "",
    channel: 0,
    signal: 0,
    wireless: true,
  },
];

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
        cards,
        glasses: {
          interface: "WLAN",
          ssid: "DH-wI-7587",
          ip: "192.168.1.100",
          ap_host: "http://192.168.1.254",
          connected: true,
        },
        glasses_connected: true,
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

describe("the state of the Wi-Fi", () => {
  it("shows the state of the glasses", async () => {
    renderGlasses();

    await screen.findByText("DH-wI-7587");
    expect(screen.getByText("192.168.1.100")).toBeTruthy();
  });

  it("shows the cards of this machine", async () => {
    renderGlasses();

    await screen.findByText("MaayaKentoLab_5G");
    expect(screen.getByText("WLAN")).toBeTruthy();
    expect(screen.getByText("WLAN 2")).toBeTruthy();
  });

  it("says when the glasses are not connected", async () => {
    (api.wifiStatus as ReturnType<typeof vi.fn>).mockResolvedValue({
      cards,
      glasses: {
        interface: "WLAN",
        ssid: "MaayaKentoLab_5G",
        ip: "192.168.0.186",
        ap_host: "http://192.168.1.254",
        connected: false,
      },
      glasses_connected: false,
    });

    renderGlasses();

    await waitFor(() => {
      expect(screen.getAllByText("接続していません").length).toBeGreaterThan(0);
    });
  });
});
