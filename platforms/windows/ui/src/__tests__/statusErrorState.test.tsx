import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../i18n";
import { StatusSection } from "../sections/StatusSection";
import { api } from "../api/client";
import { copyText } from "../components/clipboard";

vi.mock("../components/clipboard", () => ({ copyText: vi.fn() }));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      ...actual.api,
      state: vi.fn(),
      glassLiveStatus: vi.fn(),
      glassLiveUsage: vi.fn(),
    },
  };
});


describe("the state of the glasses when an error comes", () => {
  it("is shown under the error, so it can be copied", async () => {
    vi.mocked(api.state).mockResolvedValue({
      ok: true,
      status: { bridge_alive: true, audio_alive: true },
      battery: { remote: 85, glasses: 52 },
      glasses_bluetooth: false,
      glasses_wifi: { connected: false, interface: "WLAN" },
      logs: [],
    } as never);
    vi.mocked(api.glassLiveStatus).mockResolvedValue({
      ok: true,
      enabled: true,
      ws_url: "ws://127.0.0.1:8766/live",
      ws_running: true,
      status: "live",
      wakeup_enabled: false,
      last_error: {
        code: "ble_busy",
        message: "ble_busy",
        at: "09:45:25",
        state: {
          battery: 52,
          bluetooth: false,
          wifi_connected: false,
          ble_held: false,
        },
      },
    } as never);
    vi.mocked(api.glassLiveUsage).mockResolvedValue({
      ok: true,
      session_usd: 0,
      daily_usd: 0,
      daily_budget_usd: 1,
      blocked: false,
      turns: 0,
      images: 0,
    } as never);

    const appState = {
      ok: true,
      status: { bridge_alive: true, audio_alive: true },
      battery: { remote: 85, glasses: 52 },
      glasses_bluetooth: false,
      glasses_wifi: { connected: false, interface: "WLAN" },
      logs: [],
    } as never;

    render(
      <I18nProvider initialLanguage="ja">
        <StatusSection state={appState} notify={vi.fn()} />
      </I18nProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/ble_busy/)).toBeTruthy();
    });

    // The state of that moment is shown.
    const stateLine = screen.getByText(/エラー時の状態:/);
    expect(stateLine.textContent).toContain("52%");
    expect(stateLine.textContent).toContain("Bluetooth");

    // And it can be copied, so it can be put into a report.
    const copyButton = screen.getByRole("button", { name: /状態.*コピー|copy/i });
    fireEvent.click(copyButton);
    await waitFor(() => {
      expect(vi.mocked(copyText)).toHaveBeenCalled();
    });
    const copied = String(vi.mocked(copyText).mock.calls[0]?.[0] ?? "");
    expect(copied).toContain("ble_busy");
    expect(copied).toContain("52");
  });
});
