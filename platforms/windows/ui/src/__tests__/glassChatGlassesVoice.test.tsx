import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { ChatSection } from "../sections/ChatSection";

const glassVoice = vi.fn(async () => ({
  ok: true,
  text: "今日は何があるの",
  answer: "映画があります",
  packet_count: 42,
  duration_s: 3.2,
  error: "",
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      glassVoice: (...args: unknown[]) => glassVoice(...(args as [])),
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

describe("the voice of the glasses", () => {
  it("takes the voice of the glasses and talks about it", async () => {
    renderChat();

    fireEvent.click(screen.getByText("グラスの声で聞く"));

    await waitFor(() => {
      expect(glassVoice).toHaveBeenCalled();
    });
    // The words that were heard are shown, and so is the answer.
    expect(screen.getByText("今日は何があるの")).toBeTruthy();
    expect(screen.getByText("映画があります")).toBeTruthy();
  });

  it("says so when the glasses stay quiet", async () => {
    glassVoice.mockResolvedValueOnce({
      ok: false,
      text: "",
      answer: "",
      packet_count: 0,
      duration_s: 0,
      error: "the glasses did not answer",
    });
    const notices: string[] = [];
    render(
      <I18nProvider>
        <ChatSection notify={(message: string) => notices.push(message)} />
      </I18nProvider>,
    );

    fireEvent.click(screen.getByText("グラスの声で聞く"));

    await waitFor(() => {
      expect(notices.length).toBeGreaterThan(0);
    });
    expect(notices[0]).toMatch(/声|glasses/i);
  });
});
