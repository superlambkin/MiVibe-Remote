import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { api } from "../api/client";
import { GlassesWifiPrompt } from "../components/GlassesWifiPrompt";
import { I18nProvider } from "../i18n";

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
      glassLiveStatus: vi.fn(),
      glassLiveStart: vi.fn(),
    },
  };
});

const baseState = (glassesBluetooth: boolean) => ({
  status: { remote: true, bridge: true, audio: false },
  config: { version: "0.7.10", active_preset: "obsidian" },
  bindings: {},
  presets: {},
  preset_names: { obsidian: "Obsidian" },
  autostart: { enabled: false, command: "" },
  glasses_bluetooth: glassesBluetooth,
  battery: { remote: 80, glasses: glassesBluetooth ? 90 : null },
});

describe("Auto AI glasses Wi-Fi + Live prompt on first Bluetooth connect", () => {
  it("opens dialog on connect and starts both Wi-Fi and Live on click", async () => {
    vi.mocked(api.state).mockResolvedValue(baseState(true) as never);
    vi.mocked(api.refreshGlasses).mockResolvedValue({ ok: true } as never);
    vi.mocked(api.wifiStatus).mockResolvedValue({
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
    } as never);
    vi.mocked(api.glassLiveStatus).mockResolvedValue({ status: "idle" } as never);
    vi.mocked(api.connectGlassesWifi).mockResolvedValue({
      ok: true,
      ssid: "DH-wI-7587",
      interface: "WLAN",
      host: "http://192.168.1.254",
      error: "",
    });
    vi.mocked(api.glassLiveStart).mockResolvedValue({ ok: true, started: true, status: "starting" });

    render(<App />);

    await waitFor(() => {
      expect(api.refreshGlasses).toHaveBeenCalledTimes(1);
      expect(screen.getByRole("dialog")).toBeTruthy();
      expect(screen.getByText(/HS600-0A9F/)).toBeTruthy();
      expect(screen.getByTestId("glasses-prompt-countdown").textContent).toContain("5");
    });

    fireEvent.click(screen.getByRole("button", { name: "今すぐ接続・開始" }));
    await waitFor(() => {
      expect(api.connectGlassesWifi).toHaveBeenCalledTimes(1);
      expect(api.glassLiveStart).toHaveBeenCalledWith("auto_connect");
      expect(screen.queryByRole("dialog")).toBeNull();
    });
  });

  it("does not pop up when both Wi-Fi and Live are already active", async () => {
    vi.mocked(api.state).mockResolvedValue(baseState(true) as never);
    vi.mocked(api.refreshGlasses).mockResolvedValue({ ok: true } as never);
    vi.mocked(api.wifiStatus).mockResolvedValue({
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
    } as never);
    vi.mocked(api.glassLiveStatus).mockResolvedValue({ status: "live" } as never);

    render(<App />);

    await waitFor(() => {
      expect(api.glassLiveStatus).toHaveBeenCalled();
    });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("auto-confirms after 5 seconds and cancels when Later is clicked", () => {
    vi.useFakeTimers();
    try {
      const onConnect = vi.fn();
      const onLater = vi.fn();
      const { unmount } = render(
        <I18nProvider>
          <GlassesWifiPrompt
            busy={false}
            countdownSec={5}
            onConnect={onConnect}
            onLater={onLater}
          />
        </I18nProvider>
      );
      expect(screen.getByTestId("glasses-prompt-countdown").textContent).toContain("5");
      for (let i = 0; i < 5; i += 1) {
        act(() => {
          vi.advanceTimersByTime(1000);
        });
      }
      expect(onConnect).toHaveBeenCalledTimes(1);
      unmount();

      const onConnect2 = vi.fn();
      const onLater2 = vi.fn();
      render(
        <I18nProvider>
          <GlassesWifiPrompt
            busy={false}
            countdownSec={5}
            onConnect={onConnect2}
            onLater={onLater2}
          />
        </I18nProvider>
      );
      fireEvent.click(screen.getByRole("button", { name: "あとで" }));
      act(() => {
        vi.advanceTimersByTime(6000);
      });
      expect(onLater2).toHaveBeenCalledTimes(1);
      expect(onConnect2).not.toHaveBeenCalled();
    } finally {
      vi.useRealTimers();
    }
  });

  it("skips prompt and auto-connect when glasses_startup_wifi_mode is off", async () => {
    vi.mocked(api.state).mockResolvedValue({
      ...baseState(true),
      config: {
        version: "0.7.27",
        active_preset: "obsidian",
        glasses_startup_ble_check: false,
        glasses_startup_wifi_mode: "off",
      },
    } as never);
    vi.mocked(api.refreshGlasses).mockClear();
    vi.mocked(api.connectGlassesWifi).mockClear();
    vi.mocked(api.glassLiveStart).mockClear();

    render(<App />);
    await waitFor(() => {
      expect(api.state).toHaveBeenCalled();
    });
    await act(async () => {
      await Promise.resolve();
    });
    expect(api.refreshGlasses).not.toHaveBeenCalled();
    expect(api.connectGlassesWifi).not.toHaveBeenCalled();
    expect(api.glassLiveStart).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("auto-connects Wi-Fi and Live without dialog when glasses_startup_wifi_mode is auto", async () => {
    vi.mocked(api.state).mockResolvedValue({
      ...baseState(true),
      config: {
        version: "0.7.27",
        active_preset: "obsidian",
        glasses_startup_ble_check: true,
        glasses_startup_wifi_mode: "auto",
      },
    } as never);
    vi.mocked(api.refreshGlasses).mockClear().mockResolvedValue({ ok: true } as never);
    vi.mocked(api.wifiStatus).mockResolvedValue({
      cards: [],
      glasses: { connected: false, bluetooth_connected: true },
      glasses_connected: false,
    } as never);
    vi.mocked(api.glassLiveStatus).mockResolvedValue({ status: "idle" } as never);
    vi.mocked(api.connectGlassesWifi).mockClear().mockResolvedValue({
      ok: true,
      ssid: "DH-wI-7587",
      interface: "WLAN",
      host: "http://192.168.1.254",
      error: "",
    });
    vi.mocked(api.glassLiveStart).mockClear().mockResolvedValue({
      ok: true,
      started: true,
      status: "starting",
    });

    render(<App />);

    await waitFor(() => {
      expect(api.refreshGlasses).toHaveBeenCalledTimes(1);
      expect(api.connectGlassesWifi).toHaveBeenCalledTimes(1);
      expect(api.glassLiveStart).toHaveBeenCalledWith("auto_connect");
    });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
