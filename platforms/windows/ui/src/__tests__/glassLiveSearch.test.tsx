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
      glassConfig: vi.fn(),
      saveGlassConfig: vi.fn(),
      tryGlass: vi.fn(),
    },
  };
});

describe("the searches of the Live call in the chat", () => {
  it("lets the web search and the Obsidian search be switched on and off", async () => {
    vi.mocked(api.glassChatHistory).mockResolvedValue({ messages: [] });
    vi.mocked(api.glassLiveStatus).mockResolvedValue({
      ok: true,
      enabled: true,
      ws_url: "ws://127.0.0.1:8766/live",
      ws_running: false,
      status: "idle",
      wakeup_enabled: false,
    });
    vi.mocked(api.glassLiveUsage).mockResolvedValue({
      ok: true,
      session_usd: 0,
      daily_usd: 0,
      daily_budget_usd: 1,
      blocked: false,
      turns: 0,
      images: 0,
    });
    vi.mocked(api.glassConfig).mockResolvedValue({
      ok: true,
      available: true,
      config: {
        live: {
          enable_web_search: false,
          enable_claudian_tools: true,
        },
      },
    } as never);
    vi.mocked(api.saveGlassConfig).mockResolvedValue({ ok: true } as never);

    const notify = vi.fn();
    render(
      <I18nProvider initialLanguage="ja">
        <ChatSection notify={notify} />
      </I18nProvider>
    );

    const web = await screen.findByLabelText("live-web-search");
    const vault = await screen.findByLabelText("live-claudian-tools");

    // The state of the settings is shown.
    expect((web as HTMLInputElement).checked).toBe(false);
    expect((vault as HTMLInputElement).checked).toBe(true);

    // The web search is switched on.
    fireEvent.click(web);
    await waitFor(() => {
      expect(api.saveGlassConfig).toHaveBeenCalledWith({
        live: { enable_web_search: true },
      });
    });

    // The Obsidian search is switched off.
    fireEvent.click(vault);
    await waitFor(() => {
      expect(api.saveGlassConfig).toHaveBeenCalledWith({
        live: { enable_claudian_tools: false },
      });
    });
  });
});
