import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { api } from "../api/client";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      ...actual.api,
      state: vi.fn(),
      refreshGlasses: vi.fn(),
      wifiStatus: vi.fn(),
      connectGlassesWifi: vi.fn(),
      disconnectGlassesWifi: vi.fn(),
      glassLiveStatus: vi.fn(),
      glassLiveStart: vi.fn(),
      glassLiveStop: vi.fn(),
    },
  };
});

function makeState(wifiConnected: boolean) {
  return {
    status: { bridge_alive: true, audio_alive: true },
    config: {
      version: "0.7.28",
      active_preset: "obsidian",
      glasses_startup_wifi_mode: "off",
      glasses_startup_ble_check: false,
    },
    bindings: {},
    preset_names: { obsidian: "Obsidian" },
    autostart: { enabled: false, command: "" },
    glasses_bluetooth: true,
    glasses_wifi: { connected: wifiConnected, ssid: wifiConnected ? "DH-wI-7587" : "" },
    battery: { remote: 85, glasses: 72 },
  };
}

describe("Header telemetry strip interactive actions", () => {
  it("refreshes glasses BLE & battery when battery or BLE capsule is clicked", async () => {
    vi.mocked(api.state).mockResolvedValue(makeState(false) as never);
    vi.mocked(api.glassLiveStatus).mockResolvedValue({ status: "idle", ws_running: true } as never);
    vi.mocked(api.refreshGlasses).mockClear().mockResolvedValue({
      battery: 70,
      bluetooth: true,
      wifi: { connected: false },
    });

    render(<App />);
    const batBtn = await screen.findByTestId("strip-glasses-battery");
    const bleBtn = screen.getByTestId("strip-glasses-ble");

    fireEvent.click(batBtn);
    await waitFor(() => expect(api.refreshGlasses).toHaveBeenCalledTimes(1));

    fireEvent.click(bleBtn);
    await waitFor(() => expect(api.refreshGlasses).toHaveBeenCalledTimes(2));
  });

  it("connects Wi-Fi when disconnected and disconnects when connected", async () => {
    vi.mocked(api.state).mockResolvedValue(makeState(false) as never);
    vi.mocked(api.glassLiveStatus).mockResolvedValue({ status: "idle", ws_running: true } as never);
    vi.mocked(api.connectGlassesWifi).mockClear().mockResolvedValue({
      ok: true,
      ssid: "DH-wI-7587",
      interface: "WLAN",
      host: "http://192.168.1.254",
      error: "",
    });
    vi.mocked(api.disconnectGlassesWifi).mockClear().mockResolvedValue({
      ok: true,
      ssid: "",
      interface: "WLAN",
      host: "",
      error: "",
    });

    const { unmount } = render(<App />);
    const wifiBtn = await screen.findByTestId("strip-glasses-wifi");
    fireEvent.click(wifiBtn);
    await waitFor(() => expect(api.connectGlassesWifi).toHaveBeenCalledTimes(1));
    unmount();

    vi.mocked(api.state).mockResolvedValue(makeState(true) as never);
    render(<App />);
    const wifiBtn2 = await screen.findByTestId("strip-glasses-wifi");
    await waitFor(() => expect(wifiBtn2.textContent).toContain("接続中"));
    fireEvent.click(wifiBtn2);
    await waitFor(() => expect(api.disconnectGlassesWifi).toHaveBeenCalledTimes(1));
  });

  it("starts Live call when idle and stops when active", async () => {
    vi.mocked(api.state).mockResolvedValue(makeState(true) as never);
    vi.mocked(api.glassLiveStatus).mockResolvedValue({ status: "idle", ws_running: true } as never);
    vi.mocked(api.glassLiveStart).mockClear().mockResolvedValue({
      ok: true,
      started: true,
      status: "starting",
    });
    vi.mocked(api.glassLiveStop).mockClear().mockResolvedValue({
      ok: true,
      stopped: true,
      status: "idle",
    });

    const { unmount } = render(<App />);
    const liveBtn = await screen.findByTestId("strip-live-call");
    fireEvent.click(liveBtn);
    await waitFor(() => expect(api.glassLiveStart).toHaveBeenCalledWith("manual"));
    unmount();

    vi.mocked(api.glassLiveStatus).mockResolvedValue({ status: "live", ws_running: true } as never);
    render(<App />);
    const liveBtn2 = await screen.findByTestId("strip-live-call");
    await waitFor(() => expect(liveBtn2.textContent).toContain("通話中"));
    fireEvent.click(liveBtn2);
    await waitFor(() => expect(api.glassLiveStop).toHaveBeenCalledTimes(1));
  });
});
