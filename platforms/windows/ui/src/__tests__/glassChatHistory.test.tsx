import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { ChatSection } from "../sections/ChatSection";

const glassChatHistory = vi.fn(async () => ({
  messages: [
    { role: "user", text: "昨日の話です", at: "2027-01-01 09:00:00" },
    { role: "assistant", text: "昨日の答えです", at: "2027-01-01 09:00:01" },
  ],
}));
const clearGlassChatHistory = vi.fn(async () => ({ cleared: true }));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      glassChatHistory: (...args: unknown[]) =>
        glassChatHistory(...(args as [])),
      clearGlassChatHistory: (...args: unknown[]) =>
        clearGlassChatHistory(...(args as [])),
    },
  };
});

function renderChat() {
  return render(
    <I18nProvider>
      <ChatSection notify={() => {}} />
    </I18nProvider>,
  );
}

describe("the talk of the glasses is kept", () => {
  it("shows the talk of yesterday when the screen opens", async () => {
    renderChat();

    await waitFor(() => {
      expect(screen.getByText("昨日の話です")).toBeTruthy();
    });
    expect(screen.getByText("昨日の答えです")).toBeTruthy();
  });

  it("can throw the talk away", async () => {
    renderChat();

    await waitFor(() => {
      expect(screen.getByText("昨日の話です")).toBeTruthy();
    });
    fireEvent.click(screen.getByText("履歴を消す"));

    await waitFor(() => {
      expect(clearGlassChatHistory).toHaveBeenCalled();
    });
    await waitFor(() => {
      expect(screen.queryByText("昨日の話です")).toBeNull();
    });
  });

  it("renders captured images as clickable full-res links", async () => {
    glassChatHistory.mockResolvedValueOnce({
      messages: [
        { role: "user", text: "", image: "ble_20270102_125012.jpg", mode: "vision", at: "2027-01-02 12:50:12" } as never,
      ],
    });
    renderChat();

    const img = await screen.findByAltText("ble_20270102_125012.jpg");
    expect(img.getAttribute("src")).toBe("/api/glass/captures/ble_20270102_125012.jpg");
    expect(img.closest("a")?.getAttribute("href")).toBe("/api/glass/captures/ble_20270102_125012.jpg?full=1");
  });
});
