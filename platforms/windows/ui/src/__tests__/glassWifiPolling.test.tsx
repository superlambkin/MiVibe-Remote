import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";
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
          ap_host: "",
          connected: false,
          bluetooth_connected: false,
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
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("is asked again, because the glasses can answer later", async () => {
    renderGlasses();

    await waitFor(() => {
      expect(api.wifiStatus).toHaveBeenCalled();
    });
    const first = (api.wifiStatus as ReturnType<typeof vi.fn>).mock.calls.length;

    // 10 秒経つと、状態は聞き直される。
    await act(async () => {
      await vi.advanceTimersByTimeAsync(11000);
    });

    expect(
      (api.wifiStatus as ReturnType<typeof vi.fn>).mock.calls.length
    ).toBeGreaterThan(first);
  });

  it("says that the glasses answer when they answer later", async () => {
    (api.wifiStatus as ReturnType<typeof vi.fn>).mockResolvedValue({
      cards: [],
      glasses: {
        interface: "WLAN",
        ssid: "",
        ip: "",
        ap_host: "",
        connected: false,
        bluetooth_connected: true,
      },
      glasses_connected: false,
    });

    renderGlasses();

    await waitFor(() => {
      expect(screen.getAllByText("接続中").length).toBeGreaterThan(0);
    });
  });
});
