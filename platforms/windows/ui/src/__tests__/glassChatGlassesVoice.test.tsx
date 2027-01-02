import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { ChatSection } from "../sections/ChatSection";

const glassVoice = vi.fn(async (..._args: unknown[]) => ({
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

  it("speaks the answer when the voice toggle is on", async () => {
    // The voice path must pass the speak flag on, like the text path does.
    window.localStorage.removeItem("mivibe.chat.speak");
    renderChat();

    fireEvent.click(screen.getByText("グラスの声で聞く"));

    await waitFor(() => {
      expect(glassVoice).toHaveBeenCalled();
    });
    expect(glassVoice.mock.calls[0]?.[2]).toBe(true);
  });

  it("says in plain words that the glasses are asleep", async () => {
    // The raw error is a timeout of the Bluetooth.  The user needs to
    // know that the glasses are asleep, not that a timeout happened.
    glassVoice.mockResolvedValueOnce({
      ok: false,
      text: "",
      answer: "",
      packet_count: 0,
      duration_s: 0,
      error:
        "TimeoutError: BLE connect timed out for C3:01:05:00:0A:9F (glasses may be OFF or charging)",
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
    expect(notices[0]).toContain("眠");
    expect(notices[0]).not.toContain("TimeoutError");
  });

  it("says that it is listening while it waits", async () => {
    // Taking the voice takes more than twenty seconds, so the screen
    // has to say that it is waiting.
    const holder: { release?: () => void } = {};
    glassVoice.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          holder.release = () =>
            resolve({
              ok: true,
              text: "こんにちは",
              answer: "",
              packet_count: 1,
              duration_s: 1,
              error: "",
            });
        }),
    );
    renderChat();

    fireEvent.click(screen.getByText("グラスの声で聞く"));

    await waitFor(() => {
      expect(screen.getByText(/聞いています|待っています/)).toBeTruthy();
    });
    holder.release?.();
  });
});
