import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../i18n";
import { ChatSection } from "../sections/ChatSection";
import { api } from "../api/client";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      ...actual.api,
      glassChatHistory: vi.fn(),
      glassLiveStatus: vi.fn(),
      glassLiveUsage: vi.fn(),
      glassLiveWakeup: vi.fn(),
      glassLiveTest: vi.fn(),
      tryGlass: vi.fn(),
    },
  };
});

describe("Unified ChatSection (Wakeup, Live, Vision)", () => {
  it("renders mixed modes, fallback warning, budget meter, wakeup toggle, and wifi capture", async () => {
    vi.mocked(api.glassChatHistory).mockResolvedValue({
      messages: [
        { role: "user", text: "こんにちは" },
        { role: "assistant", text: "USB-C です", image: "ble_1.jpg", mode: "vision", trigger: "wakeword" },
      ],
    });
    vi.mocked(api.glassLiveStatus).mockResolvedValue({
      ok: true,
      enabled: true,
      ws_url: "ws://127.0.0.1:8766/live",
      ws_running: false,
      status: "idle",
      wakeup_enabled: false,
      mic_name: "Realtek Mic",
      mic_fallback: true,
    });
    vi.mocked(api.glassLiveUsage).mockResolvedValue({
      ok: true,
      session_usd: 0,
      daily_usd: 0.5,
      daily_budget_usd: 0.5,
      blocked: true,
      turns: 4,
      images: 1,
    });
    vi.mocked(api.glassLiveWakeup).mockResolvedValue({
      ok: true,
      enabled: true,
      ws_url: "ws://127.0.0.1:8766/live",
      ws_running: false,
      status: "wakeup",
      wakeup_enabled: true,
    });
    vi.mocked(api.tryGlass).mockResolvedValue({
      ok: true,
      name: "fullres_1.jpg",
      answer: "",
      error: "",
    });
    vi.mocked(api.glassLiveTest).mockResolvedValue({
      ok: true,
      model: "gemini-live-1",
      latency_ms: 245,
      error: "",
      code: "ok",
    });

    const notify = vi.fn();
    render(
      <I18nProvider initialLanguage="ja">
        <ChatSection notify={notify} />
      </I18nProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("こんにちは")).toBeTruthy();
      expect(screen.getByText("WAKE")).toBeTruthy();
      expect(screen.getByText("TEXT")).toBeTruthy();
      expect(screen.getByText(/PC マイクで代替中/)).toBeTruthy();
      expect(screen.getByText(/日次予算上限/)).toBeTruthy();
    });

    // Toggle Hi, MiuMiu wakeup
    fireEvent.click(screen.getByRole("button", { name: "Wakeup 待機 OFF" }));
    await waitFor(() => {
      expect(api.glassLiveWakeup).toHaveBeenCalledWith(true);
      expect(screen.getByRole("button", { name: "Hi, MiuMiu 待機 ON" })).toBeTruthy();
    });

    // Switch to Wi-Fi hd capture and take photo
    fireEvent.change(screen.getByLabelText("vision-mode"), { target: { value: "wifi" } });
    fireEvent.click(screen.getByRole("button", { name: "グラスの写真を送って" }));
    await waitFor(() => {
      expect(api.tryGlass).toHaveBeenCalledWith("wifi");
    });

    // Test Gemini API key button
    fireEvent.click(screen.getByRole("button", { name: "API キーをテスト" }));
    await waitFor(() => {
      expect(api.glassLiveTest).toHaveBeenCalledTimes(1);
      expect(screen.getByText(/Gemini API 接続 OK.*245ms/)).toBeTruthy();
    });
  });
});
